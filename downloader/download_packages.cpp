#include <iostream>
#include <filesystem>
#include <fstream>
#include <vector>
#include <cstdlib>
#include <set>
#include <map>
#include <string>
#include <nlohmann/json.hpp>

namespace fs = std::filesystem;
using json = nlohmann::json;

// Enum для типов пакетов
enum class PackageType
{
    NPM,
    PIP,
    UNKNOWN
};

// Функция для определения типа пакета по расширению файла
PackageType detect_package_type(const std::string &filename)
{
    if (filename == "npm_packages.txt" || filename == "legal_npm.txt" || filename == "malicious_npm.txt")
        return PackageType::NPM;
    if (filename == "pip_packages.txt" || filename == "legal_pip.txt" || filename == "malicious_pip.txt")
        return PackageType::PIP;
    return PackageType::UNKNOWN;
}

// Функция для сбора файлов определённых типов
void collect_files(const fs::path &dir, std::vector<std::string> &files)
{
    const std::set<std::string> extensions = {
        ".js", ".ts", ".tsx", ".jsx", ".json",
        ".py", ".md", ".txt", ".cjs", ".mjs",
        ".c", ".cpp", ".h", ".hpp", ".sh", ".yml", ".yaml"};

    try
    {
        for (const auto &entry : fs::recursive_directory_iterator(dir))
        {
            if (fs::is_regular_file(entry.path()))
            {
                std::string ext = entry.path().extension().string();
                if (extensions.find(ext) != extensions.end())
                {
                    std::string relative = entry.path().generic_string();
                    files.push_back(relative);
                }
            }
        }
    }
    catch (const std::exception &e)
    {
        std::cerr << "Ошибка при сканировании папки: " << e.what() << "\n";
    }
}

// Читает пакеты из файла
std::set<std::string> read_packages(const std::string &filename)
{
    std::set<std::string> packages;
    std::ifstream file(filename);

    if (!file.is_open())
    {
        return packages;
    }

    std::string word;
    // Оператор >> сам пропустит все пробелы, табы и переносы строк
    // и будет выдавать по одному слову за раз
    while (file >> word)
    {
        packages.insert(word);
    }

    file.close();
    return packages;
}

// Скачивание NPM пакета
bool download_npm_package(const std::string &packageName, const fs::path &baseDir)
{
    std::string command = "cd " + baseDir.string() + " && npm pack " + packageName + " 2>nul";
    int result = std::system(command.c_str());
    return result == 0;
}

// Скачивание PIP пакета
bool download_pip_package(const std::string &packageName, const fs::path &baseDir)
{
    std::string command = "cd " + baseDir.string() + " && pip download " + packageName + " --no-deps 2>nul";
    int result = std::system(command.c_str());
    return result == 0;
}

bool download_datadog_dataset(const fs::path &targetDir)
{
    if (fs::exists(targetDir / "samples"))
        return true;

    std::string cmd =
        "git clone https://github.com/DataDog/malicious-software-packages-dataset.git " + targetDir.string();

    return std::system(cmd.c_str()) == 0;
}

// Распаковка архива - исправленная версия
bool extract_archive(const fs::path &baseDir,
                     const std::string &packageName,
                     const std::string &archiveFile,
                     fs::path archivePath = "",
                     const std::string &zipPassword = "")
{
    fs::path packageDir = baseDir / packageName;
    if (archivePath.empty())
        archivePath = baseDir / archiveFile;

    fs::create_directories(packageDir);

    // Для .whl файлов используем встроенную распаковку Windows
    if (archiveFile.find(".whl") != std::string::npos)
    {
        // PowerShell команда для распаковки ZIP (а .whl это просто ZIP)
        std::string psCmd = "powershell -Command \"Expand-Archive -Path '" + archivePath.string() + "' -DestinationPath '" + packageDir.string() + "' -Force\"";
        int result = std::system(psCmd.c_str());

        if (result == 0 && !fs::is_empty(packageDir))
        {
            return true;
        }
    }

    // Для остальных архивов используем Python
    std::string pythonFile = "extract_temp.py";
    std::ofstream pyFile(pythonFile);

    pyFile << "import zipfile, tarfile, sys, os\n";
    pyFile << "archive = r'" << archivePath.string() << "'\n";
    pyFile << "extract_to = r'" << packageDir.string() << "'\n";

    if (zipPassword.empty())
        pyFile << "password = None\n";
    else
        pyFile << "password = b'" << zipPassword << "'\n";

    pyFile << "try:\n";
    pyFile << "    if archive.endswith(('.whl', '.zip')):\n";
    pyFile << "        with zipfile.ZipFile(archive) as z:\n";
    pyFile << "            if password:\n";
    pyFile << "                z.extractall(extract_to, pwd=password)\n";
    pyFile << "            else:\n";
    pyFile << "                z.extractall(extract_to)\n";
    pyFile << "    elif archive.endswith(('.tar.gz', '.tgz')):\n";
    pyFile << "        tarfile.open(archive, 'r:gz').extractall(extract_to)\n";
    pyFile << "    elif archive.endswith('.tar.bz2'):\n";
    pyFile << "        tarfile.open(archive, 'r:bz2').extractall(extract_to)\n";
    pyFile << "    elif archive.endswith('.tar'):\n";
    pyFile << "        tarfile.open(archive, 'r').extractall(extract_to)\n";
    pyFile << "    else:\n";
    pyFile << "        sys.exit(1)\n";
    pyFile << "except Exception as e:\n";
    pyFile << "    sys.exit(1)\n";

    pyFile.close();

    int result = std::system(("python " + pythonFile).c_str());

    try
    {
        fs::remove(pythonFile);
    }
    catch (...)
    {
    }

    if (!fs::is_empty(packageDir))
        return true;

    return result == 0;
}

// Поиск архива определённого типа
std::string find_archive(const fs::path &baseDir, const std::vector<std::string> &extensions)
{
    try
    {
        for (const auto &entry : fs::directory_iterator(baseDir))
        {
            if (fs::is_regular_file(entry.path()))
            {
                std::string filename = entry.path().filename().string();
                for (const auto &ext : extensions)
                {
                    if (filename.find(ext) != std::string::npos)
                    {
                        return filename;
                    }
                }
            }
        }
    }
    catch (const std::exception &)
    {
    }
    return "";
}

// Обработка NPM пакета
void process_npm_package(const std::string &packageName, const std::string &label,
                         const fs::path &baseDir, json &finalReport,
                         int &success_count, int &error_count)
{
    fs::path packageDir = baseDir / packageName;

    // Проверяем существование
    if (fs::exists(packageDir) && !fs::is_empty(packageDir))
    {
        std::cout << "Пропущен (уже существует): " << packageName << "\n";

        std::vector<std::string> files;
        collect_files(packageDir, files);

        if (!files.empty())
        {
            json j;
            j["package"] = packageName;
            j["type"] = "npm";
            j["files"] = files;
            j["label"] = label;
            j["file_count"] = files.size();
            finalReport.push_back(j);
            success_count++;
        }
        return;
    }

    try
    {
        // Скачиваем
        if (!download_npm_package(packageName, baseDir))
        {
            std::cerr << "Ошибка скачивания NPM: " << packageName << "\n";
            error_count++;
            return;
        }

        // Ищем .tgz файл
        std::vector<std::string> npm_extensions = {".tgz", ".tar.gz"};
        std::string archiveFile = find_archive(baseDir, npm_extensions);

        if (archiveFile.empty())
        {
            std::cerr << "Архив не найден для: " << packageName << "\n";
            error_count++;
            return;
        }

        // Распаковываем
        if (!extract_archive(baseDir, packageName, ".tgz"))
        {
            std::cerr << "Ошибка распаковки для: " << packageName << "\n";
            error_count++;
            fs::remove(baseDir / archiveFile);
            return;
        }

        // Ищем папку package
        std::string folderName;
        try
        {
            for (const auto &entry : fs::directory_iterator(baseDir))
            {
                if (entry.is_directory())
                {
                    std::string name = entry.path().filename().string();
                    if (name == "package" || name.find("package") != std::string::npos)
                    {
                        folderName = name;
                        break;
                    }
                }
            }
        }
        catch (const std::exception &)
        {
        }

        if (folderName.empty())
        {
            std::cerr << "Папка не найдена для: " << packageName << "\n";
            error_count++;
            fs::remove(baseDir / archiveFile);
            return;
        }

        // Переименовываем
        fs::path extractedDir = baseDir / folderName;
        fs::rename(extractedDir, packageDir);
        fs::remove(baseDir / archiveFile);

        // Собираем файлы
        std::vector<std::string> files;
        collect_files(packageDir, files);

        json j;
        j["package"] = packageName;
        j["type"] = "npm";
        j["files"] = files;
        j["label"] = label;
        j["file_count"] = files.size();
        finalReport.push_back(j);

        std::cout << "Скачан NPM: " << packageName << " (" << files.size() << " файлов)\n";
        success_count++;
    }
    catch (const std::exception &e)
    {
        std::cerr << "Исключение NPM " << packageName << ": " << e.what() << "\n";
        error_count++;
    }
}

// Обработка PIP пакета
void process_pip_package(const std::string &packageName, const std::string &label,
                         const fs::path &baseDir, json &finalReport,
                         int &success_count, int &error_count)
{
    fs::path packageDir = baseDir / packageName;

    // Проверяем существование
    if (fs::exists(packageDir) && !fs::is_empty(packageDir))
    {
        std::cout << "Пропущен (уже существует): " << packageName << "\n";

        std::vector<std::string> files;
        collect_files(packageDir, files);

        if (!files.empty())
        {
            json j;
            j["package"] = packageName;
            j["type"] = "pip";
            j["files"] = files;
            j["label"] = label;
            j["file_count"] = files.size();
            finalReport.push_back(j);
            success_count++;
        }
        return;
    }

    try
    {
        // Скачиваем
        if (!download_pip_package(packageName, baseDir))
        {
            std::cerr << "Ошибка скачивания PIP: " << packageName << "\n";
            error_count++;
            return;
        }

        // Ищем архив
        std::vector<std::string> pip_extensions = {".whl", ".tar.gz", ".zip", ".tar.bz2"};
        std::string archiveFile = find_archive(baseDir, pip_extensions);

        if (archiveFile.empty())
        {
            std::cerr << "Архив не найден для: " << packageName << "\n";
            error_count++;
            return;
        }

        // Распаковываем
        if (!extract_archive(baseDir, packageName, archiveFile))
        {
            std::cerr << "Ошибка распаковки для: " << packageName << "\n";
            error_count++;
            try
            {
                fs::remove(baseDir / archiveFile);
            }
            catch (const std::exception &)
            {
            }
            return;
        }

        // Удаляем архив
        try
        {
            fs::remove(baseDir / archiveFile);
        }
        catch (const std::exception &)
        {
        }

        // DEBUG: выводим содержимое папки
        std::cout << "DEBUG " << packageName << " содержит:\n";
        try
        {
            for (const auto &entry : fs::recursive_directory_iterator(packageDir))
            {
                if (fs::is_regular_file(entry))
                {
                    std::cout << "  " << entry.path().filename().string() << "\n";
                }
            }
        }
        catch (const std::exception &e)
        {
            std::cout << "  Ошибка чтения: " << e.what() << "\n";
        }

        // Собираем файлы
        std::vector<std::string> files;
        collect_files(packageDir, files);

        json j;
        j["package"] = packageName;
        j["type"] = "pip";
        j["files"] = files;
        j["label"] = label;
        j["file_count"] = files.size();
        finalReport.push_back(j);

        std::cout << "Скачан PIP: " << packageName << " (" << files.size() << " файлов)\n";
        success_count++;
    }
    catch (const std::exception &e)
    {
        std::cerr << "Исключение PIP " << packageName << ": " << e.what() << "\n";
        error_count++;
    }
}

void process_datadog_pypi_dataset(const fs::path &datasetRoot,
                                  const fs::path &baseDir,
                                  json &newPackages,
                                  int &success_count,
                                  int &error_count)
{
    for (const auto &entry : fs::recursive_directory_iterator(datasetRoot))
    {
        if (!entry.is_regular_file())
            continue;

        if (entry.path().extension() != ".zip")
            continue;

        // имя пакета = samples/pypi/malicious_intent/<pkg>/<ver>/<zip>
        std::string packageName =
            entry.path().parent_path().parent_path().filename().string();

        fs::path outDir = baseDir / packageName;

        // если уже есть — пропускаем
        if (fs::exists(outDir) && !fs::is_empty(outDir))
            continue;

        if (!extract_archive(baseDir, packageName, entry.path().filename().string(), entry.path(), "infected"))
        {
            std::cerr << "Ошибка Datadog: " << packageName << "\n";
            error_count++;
            continue;
        }

        std::vector<std::string> files;
        collect_files(outDir, files);

        json j;
        j["package"] = packageName;
        j["type"] = "pip";
        j["source"] = "datadog";
        j["label"] = "malicious";
        j["file_count"] = files.size();
        j["files"] = files;

        newPackages.push_back(j);
        success_count++;

        std::cout << "Datadog → pythonProject: "
                  << packageName << " (" << files.size() << " файлов)\n";
    }
}

// Скачивание топ PyPI пакетов
void download_top_pypi_packages(const fs::path &baseDir, json &finalReport, int &success_count, int &error_count)
{
    std::cout << "\n🔽 Загрузка топ PyPI пакетов...\n";

    // URL к JSON с топ пакетами
    std::string jsonUrl = "https://hugovk.github.io/top-pypi-packages/top-pypi-packages.min.json";
    std::string jsonFile = "top_pypi.json";

    // Скачиваем JSON
    std::string downloadCmd = "powershell -Command \"Invoke-WebRequest -Uri '" + jsonUrl + "' -OutFile '" + jsonFile + "' -ErrorAction SilentlyContinue\"";
    if (std::system(downloadCmd.c_str()) != 0)
    {
        std::cerr << "❌ Ошибка скачивания JSON с PyPI\n";
        return;
    }

    if (!fs::exists(jsonFile) || fs::file_size(jsonFile) == 0)
    {
        std::cerr << "❌ JSON файл не скачался\n";
        return;
    }

    // Парсим JSON
    json topPackagesJson;
    try
    {
        std::ifstream inFile(jsonFile);
        inFile >> topPackagesJson;
        inFile.close();
    }
    catch (const std::exception &e)
    {
        std::cerr << "❌ Ошибка парсинга JSON: " << e.what() << "\n";
        return;
    }

    // Извлекаем названия пакетов из поля "project"
    std::set<std::string> topPackages;
    try
    {
        if (topPackagesJson.contains("rows") && topPackagesJson["rows"].is_array())
        {
            for (const auto &row : topPackagesJson["rows"])
            {
                if (row.contains("project") && row["project"].is_string())
                {
                    std::string pkgName = row["project"].get<std::string>();
                    topPackages.insert(pkgName);
                }
            }
        }
    }
    catch (const std::exception &e)
    {
        std::cerr << "❌ Ошибка обработки JSON: " << e.what() << "\n";
        return;
    }

    std::cout << "✓ Извлечено пакетов: " << topPackages.size() << "\n";

    if (topPackages.empty())
    {
        std::cerr << "❌ Не найдено пакетов в JSON\n";
        return;
    }

    // Скачиваем каждый пакет
    std::cout << "\nСкачивание топ PyPI пакетов:\n";
    int processed = 0;
    int skipped = 0;
    for (const auto &packageName : topPackages)
    {
        // Проверяем есть ли папка с пакетом
        if (fs::exists(baseDir / packageName))
        {
            skipped++;
            continue;
        }
        // Ограничиваем количество (например, первые 50)
        if (processed++ >= 500)
            break;

        // Обрабатываем как обычный PIP пакет
        process_pip_package(packageName, "legal", baseDir, finalReport, success_count, error_count);
    }

    // Удаляем временный JSON
    try
    {
        fs::remove(jsonFile);
    }
    catch (const std::exception &)
    {
    }
}

int main()
{
    // Установка UTF-8 для Windows
    system("chcp 65001 > nul");

    std::cout << "Скачивание пакетов (NPM и PIP)...\n\n";

    fs::path baseDir = "./pythonProject";
    fs::path reportFile = "./malware.json";

    if (!fs::exists(baseDir))
        fs::create_directories(baseDir);

    // Читаем NPM пакеты
    auto legal_npm = read_packages("legal_npm.txt");
    auto malicious_npm = read_packages("malicious_npm.txt");

    // Читаем PIP пакеты
    auto legal_pip = read_packages("legal_pip.txt");
    auto malicious_pip = read_packages("malicious_pip.txt");

    std::cout << "Статистика входа:\n";
    std::cout << "   NPM Legal: " << legal_npm.size() << "\n";
    std::cout << "   NPM Malicious: " << malicious_npm.size() << "\n";
    std::cout << "   PIP Legal: " << legal_pip.size() << "\n";
    std::cout << "   PIP Malicious: " << malicious_pip.size() << "\n\n";

    json newPackages = json::array();

    int success_count = 0;
    int error_count = 0;

    // -------------------- NPM --------------------
    std::cout << "Скачивание NPM Legal пакетов...\n";
    for (const auto &pkg : legal_npm)
        process_npm_package(pkg, "legal", baseDir, newPackages, success_count, error_count);

    std::cout << "\nСкачивание NPM Malicious пакетов...\n";
    for (const auto &pkg : malicious_npm)
        process_npm_package(pkg, "malicious", baseDir, newPackages, success_count, error_count);

    // -------------------- PIP --------------------
    std::cout << "\nСкачивание PIP Legal пакетов...\n";
    for (const auto &pkg : legal_pip)
        process_pip_package(pkg, "legal", baseDir, newPackages, success_count, error_count);

    std::cout << "\nСкачивание PIP Malicious пакетов...\n";
    for (const auto &pkg : malicious_pip)
        process_pip_package(pkg, "malicious", baseDir, newPackages, success_count, error_count);

    // =========================================================
    // >>> Топ PyPI пакеты (legal)
    // =========================================================
    std::cout << "\n"
              << std::string(60, '=') << "\n";
    download_top_pypi_packages(baseDir, newPackages, success_count, error_count);
    std::cout << std::string(60, '=') << "\n";

    // =========================================================
    // >>> Datadog PyPI malicious dataset
    // =========================================================
    // fs::path datadogTmp = "./_datadog_tmp";

    // std::cout << "\nЗагрузка Datadog PyPI malware dataset...\n";

    // if (download_datadog_dataset(datadogTmp))
    // {
    //     fs::path maliciousPypi =
    //         datadogTmp / "samples" / "pypi" / "malicious_intent";

    //     if (fs::exists(maliciousPypi))
    //     {
    //         std::cout << "Datadog → pythonProject\n";

    //         process_datadog_pypi_dataset(
    //             maliciousPypi,
    //             baseDir, // <-- ВСЕ пакеты рядом в pythonProject
    //             newPackages,
    //             success_count,
    //             error_count);
    //     }
    //     else
    //     {
    //         std::cerr << "Datadog dataset не найден: "
    //                   << maliciousPypi.string() << "\n";
    //     }
    // }
    // else
    // {
    //     std::cerr << "Ошибка загрузки Datadog dataset\n";
    //     error_count++;
    // }

    // =========================================================
    // Сохранение malware.json
    // =========================================================
    if (!newPackages.empty())
    {
        json finalReport;

        if (fs::exists(reportFile) && fs::file_size(reportFile) > 0)
        {
            try
            {
                std::ifstream inFile(reportFile);
                inFile >> finalReport;
                inFile.close();
                std::cout << "\nЗагружен существующий report.json ("
                          << finalReport.size() << " пакетов)\n";
            }
            catch (...)
            {
                std::cerr << "Ошибка загрузки report.json, создаём новый\n";
                finalReport = json::array();
            }
        }
        else
        {
            finalReport = json::array();
        }

        for (const auto &pkg : newPackages)
            finalReport.push_back(pkg);

        std::ofstream outFile(reportFile);
        outFile << finalReport.dump(4);
        outFile.close();

        std::cout << "\n"
                  << std::string(60, '=') << "\n"
                  << "Скачивание завершено!\n"
                  << "   Новых пакетов добавлено: " << newPackages.size() << "\n"
                  << "   Ошибок: " << error_count << "\n"
                  << "   Всего в report.json: " << finalReport.size() << "\n"
                  << "Файл report.json обновлён.\n"
                  << std::string(60, '=') << "\n";
    }
    else
    {
        std::cout << "\n"
                  << std::string(60, '=') << "\n"
                  << "Скачивание завершено!\n"
                  << "   Новых пакетов: 0\n"
                  << "   Ошибок: " << error_count << "\n"
                  << "   report.json не обновлён.\n"
                  << std::string(60, '=') << "\n";
    }

    return 0;
}
