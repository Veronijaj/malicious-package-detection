"""
Функции очистки и токенизации исходного кода пакетов.

Извлечены из оригинального скрипта препроцессинга. Не зависят от sklearn:
используются и при обучении моделей, и при анализе новых пакетов в inference.
"""
from __future__ import annotations

import base64
import re
from pathlib import Path

# Сопоставление расширения → язык (используется для фильтрации)
LANG_EXTENSIONS: dict[str, str] = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "javascript",
    ".tsx": "javascript",
    ".cjs": "javascript",
    ".mjs": "javascript",
    ".json": "json",
    ".md": "text",
    ".txt": "text",
}

# Все расширения, которые вообще собираем из пакета (включая менее частые)
SUPPORTED_EXTENSIONS: set[str] = set(LANG_EXTENSIONS.keys()) | {
    ".c", ".cpp", ".h", ".hpp", ".sh", ".yml", ".yaml",
}

# Служебные директории, которые пропускаем при анализе.
# Они есть в GitHub-репозиториях, но почти отсутствуют в PyPI-дистрибутивах,
# поэтому их включение смещает распределение признаков модели.
SKIP_DIR_NAMES: set[str] = {
    "tests", "test", "testing", "__tests__",
    "docs", "doc", "documentation",
    "examples", "example", "samples", "demo",
    "benchmarks", "benchmark",
    ".github", ".gitlab", ".circleci", ".travis",
    ".git", ".svn", ".hg",
    "node_modules", "venv", ".venv", "env",
    "build", "dist", "__pycache__", ".pytest_cache", ".tox", ".mypy_cache",
    "coverage", "htmlcov",
}


def detect_language(file_path: str) -> str | None:
    """Определяет язык по расширению. None — если язык не поддержан."""
    return LANG_EXTENSIONS.get(Path(file_path).suffix.lower())


def deobfuscate_eval_atob(text: str) -> str:
    """
    Декодирует популярную обфускацию eval(atob('...')) — base64-пейлоад,
    который при выполнении разворачивается в реальный код.
    Такой приём часто встречается в malicious JS-пакетах npm.
    """
    pattern = re.compile(r"eval\s*\(\s*atob\s*\(\s*[\'\"]([^\'\"]+)[\'\"]\s*\)\s*\)")

    def _replace(match: re.Match[str]) -> str:
        try:
            return base64.b64decode(match.group(1)).decode("utf-8", errors="ignore")
        except Exception:
            # Если декодировать не вышло — оставляем как было,
            # чтобы не ломать исходник
            return match.group(0)

    return pattern.sub(_replace, text)


def clean_code(text: str) -> str:
    """
    Нормализует исходный код перед токенизацией:
    - убирает комментарии (//, #, /* */);
    - разворачивает eval(atob(...));
    - схлопывает пробелы;
    - убирает пустые строки;
    - приводит к нижнему регистру.
    """
    # Комментарии
    text = re.sub(r"//.*", "", text)              # JS/C/C++ однострочные
    text = re.sub(r"#.*", "", text)               # Python, shell
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)  # многострочные

    # Деобфускация
    text = deobfuscate_eval_atob(text)

    # Пробелы
    text = text.replace("\t", " ").replace("\r", "")
    text = re.sub(r" {2,}", " ", text)
    text = re.sub(r"\s*([\(\)\{\}\[\],;])\s*", r"\1", text)

    # Пустые строки
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(lines).lower()


def extract_tokens(code: str) -> list[str]:
    """
    Вытаскивает слово-токены длиной > 1 символа.
    Строковые литералы сначала «пустятся», чтобы их содержимое не попадало
    в словарь признаков (иначе каждый URL/путь становится отдельным токеном).
    """
    code = re.sub(r'"[^"]*"', '""', code)
    code = re.sub(r"'[^']*'", "''", code)
    code = re.sub(r"`[^`]*`", "``", code)
    tokens = re.findall(r"\b\w+\b", code)
    return [t for t in tokens if len(t) > 1]


def extract_tokens_from_file(file_path: Path) -> list[str]:
    """Прочитать один файл и вернуть его токены. При ошибке — пустой список."""
    if detect_language(str(file_path)) is None:
        return []
    try:
        text = file_path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return []
    return extract_tokens(clean_code(text))


def _is_in_skipped_dir(file_path: Path, root: Path) -> bool:
    """Проверяет, находится ли файл внутри служебной директории (tests/, docs/, …)."""
    try:
        rel_parts = file_path.relative_to(root).parts[:-1]
    except ValueError:
        return False
    return any(part in SKIP_DIR_NAMES for part in rel_parts)


def extract_tokens_from_package(package_dir: str | Path) -> list[str]:
    """
    Обойти директорию пакета рекурсивно и собрать все токены из поддерживаемых
    файлов. Служебные директории (tests, docs, examples, .github и т.п.)
    пропускаются — они есть в GitHub-репозиториях, но почти отсутствуют
    в PyPI-дистрибутивах, на которых обучалась модель.
    """
    package_dir = Path(package_dir)
    tokens: list[str] = []
    for file_path in package_dir.rglob("*"):
        if not file_path.is_file():
            continue
        if file_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        if _is_in_skipped_dir(file_path, package_dir):
            continue
        tokens.extend(extract_tokens_from_file(file_path))
    return tokens