import os
import json
from pathlib import Path

PACKAGES_DIR = "./pythonProject"
OUTPUT_FILE = "./malware.json"

# Расширения файлов для поиска
EXTENSIONS = {
    '.js', '.ts', '.tsx', '.jsx', '.json',
    '.py', '.md', '.txt', '.cjs', '.mjs',
    '.c', '.cpp', '.h', '.hpp', '.sh', '.yml', '.yaml'
}

def collect_files(directory):
    """Собирает все файлы нужных расширений в папке"""
    files = []
    try:
        for root, dirs, filenames in os.walk(directory):
            for filename in filenames:
                ext = Path(filename).suffix
                if ext in EXTENSIONS:
                    filepath = os.path.join(root, filename)
                    files.append(filepath)
    except Exception as e:
        print(f"Ошибка при сканировании {directory}: {e}")
    return files

def main():
    print("Сканирование пакетов в pythonProject...")
    
    # Загружаем существующий отчёт (если есть)
    report = []
    if os.path.exists(OUTPUT_FILE) and os.path.getsize(OUTPUT_FILE) > 0:
        try:
            with open(OUTPUT_FILE, 'r', encoding='utf-8') as f:
                report = json.load(f)
            print(f"Загружено {len(report)} пакетов из {OUTPUT_FILE}")
        except Exception as e:
            print(f"Ошибка загрузки {OUTPUT_FILE}: {e}")
            report = []
    else:
        print(f"Файл {OUTPUT_FILE} не найден, создаём новый")
    
    # Получаем список уже добавленных пакетов
    existing_packages = {item.get('package') for item in report if 'package' in item}
    print(f"Уже в отчёте: {len(existing_packages)} пакетов")
    
    # Сканируем все папки в pythonProject
    print(f"\nСканирование папок в {PACKAGES_DIR}...")
    
    added = 0
    skipped = 0
    
    try:
        for entry in os.listdir(PACKAGES_DIR):
            package_path = os.path.join(PACKAGES_DIR, entry)
            
            # Пропускаем если не папка
            if not os.path.isdir(package_path):
                continue
            
            # Пропускаем если уже в отчёте
            if entry in existing_packages:
                skipped += 1
                continue
            
            # Собираем файлы в папке
            files = collect_files(package_path)
            
            if not files:
                print(f"⊘ {entry}: нет подходящих файлов")
                continue
            
            # Добавляем в отчёт
            package_entry = {
                "package": entry,
                "type": "pip",  # Вы сказали, что всё legal и PIP
                "files": files,
                "label": "legal",
                "file_count": len(files)
            }
            report.append(package_entry)
            added += 1
            print(f"✓ {entry}: {len(files)} файлов")
    
    except Exception as e:
        print(f"Ошибка сканирования {PACKAGES_DIR}: {e}")
    
    # Сохраняем обновленный отчёт
    print(f"\nСохранение в {OUTPUT_FILE}...")
    try:
        with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=4, ensure_ascii=False)
        print(f"\n{'='*60}")
        print(f"✓ Успешно добавлено: {added}")
        print(f"⊘ Пропущено (уже в отчёте): {skipped}")
        print(f"📁 Всего в {OUTPUT_FILE}: {len(report)}")
        print(f"{'='*60}")
    except Exception as e:
        print(f"❌ Ошибка сохранения: {e}")

if __name__ == "__main__":
    main()