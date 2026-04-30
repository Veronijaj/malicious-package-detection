"""
Извлечение имён вредоносных пакетов из публичной базы OSSF Malicious Packages.

Источник:
  https://github.com/ossf/malicious-packages

База OSSF (Open Source Security Foundation) — официальный курируемый список
вредоносных пакетов в формате OSV (Open Source Vulnerabilities).

Скрипт скачивает zip-архив репозитория и читает JSON-файлы
ПРЯМО ИЗ ZIP (без распаковки на диск) — это обходит Windows MAX_PATH limit,
из-за которого распаковка падает на пакетах с очень длинными именами.

Запуск:
  python src/preprocessing/fetch_from_ossf.py
  python src/preprocessing/fetch_from_ossf.py --limit 500
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

import requests

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DOWNLOADER_DIR = PROJECT_ROOT / "downloader"

OSSF_ZIP_URL = "https://github.com/ossf/malicious-packages/archive/refs/heads/main.zip"

ECOSYSTEM_MAP = {
    "npm":  DOWNLOADER_DIR / "malicious_npm.txt",
    "PyPI": DOWNLOADER_DIR / "malicious_pip.txt",
    "pypi": DOWNLOADER_DIR / "malicious_pip.txt",
}


def download_zip(url: str, dest: Path) -> None:
    print(f"Скачивание {url} ...")
    with requests.get(url, stream=True, timeout=180) as r:
        r.raise_for_status()
        total = int(r.headers.get("content-length", 0))
        done = 0
        with open(dest, "wb") as f:
            for chunk in r.iter_content(chunk_size=64 * 1024):
                if chunk:
                    f.write(chunk)
                    done += len(chunk)
                    if total:
                        pct = done * 100 / total
                        print(f"  {done / 1024 / 1024:6.1f} MB / {total / 1024 / 1024:6.1f} MB "
                              f"({pct:5.1f}%)", end="\r")
        print()
    print(f"Скачано: {dest.stat().st_size / 1024 / 1024:.1f} MB")


def collect_from_zip(zip_path: Path) -> dict[str, set[str]]:
    """
    Читает JSON-файлы прямо из zip без распаковки на диск.
    Извлекает package.name для экосистем npm и PyPI из OSV-записей.
    """
    collected: dict[str, set[str]] = {"npm": set(), "PyPI": set()}
    errors = 0
    processed = 0

    with zipfile.ZipFile(zip_path, "r") as zf:
        # Только .json-файлы (остальные не интересуют)
        json_names = [n for n in zf.namelist() if n.endswith(".json")]
        print(f"JSON-файлов в архиве: {len(json_names)}")

        for name in json_names:
            processed += 1
            try:
                with zf.open(name) as f:
                    data = json.load(f)
            except Exception:
                errors += 1
                continue

            for aff in data.get("affected", []):
                pkg = aff.get("package", {}) or {}
                eco = pkg.get("ecosystem", "")
                pkg_name = pkg.get("name", "")
                if not pkg_name:
                    continue
                # Слишком длинные имена пропускаем — это мусор или DoS-пакеты
                if len(pkg_name) > 100:
                    continue
                if eco in ("npm", "PyPI", "pypi"):
                    canonical = "PyPI" if eco.lower() == "pypi" else eco
                    collected[canonical].add(pkg_name)

            if processed % 5000 == 0:
                print(f"  обработано: {processed}/{len(json_names)}  "
                      f"(npm={len(collected['npm'])}, PyPI={len(collected['PyPI'])})")

    print(f"\nИтого найдено:")
    print(f"  npm:  {len(collected['npm'])}")
    print(f"  PyPI: {len(collected['PyPI'])}")
    if errors:
        print(f"  (ошибок чтения JSON: {errors})")
    return collected


def merge_into_list(path: Path, new_names: set[str]) -> tuple[int, int, int]:
    """
    Добавляет новые имена в файл (дедуплицированно). Возвращает (было, добавлено, стало).
    Также фильтрует имена, содержащие невалидные символы.
    """
    existing: list[str] = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                existing.append(line)

    before = len(existing)
    existing_set = set(existing)

    # Фильтрация: только валидные имена пакетов
    filtered = set()
    for n in new_names:
        if not n or n in existing_set:
            continue
        # Пропускаем явно невалидные имена (управляющие символы, пробелы и т.п.)
        if any(c.isspace() or ord(c) < 32 for c in n):
            continue
        filtered.add(n)

    added = sorted(filtered)
    merged = existing + added
    path.write_text("\n".join(merged) + "\n", encoding="utf-8")
    return before, len(added), len(merged)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0,
                        help="Максимум имён на экосистему (0 = без лимита)")
    parser.add_argument("--keep-cache", action="store_true",
                        help="Не удалять скачанный архив после обработки")
    args = parser.parse_args()

    tmp = Path(tempfile.mkdtemp(prefix="ossf_"))
    zip_path = tmp / "ossf.zip"
    try:
        download_zip(OSSF_ZIP_URL, zip_path)
        collected = collect_from_zip(zip_path)
    finally:
        if not args.keep_cache:
            shutil.rmtree(tmp, ignore_errors=True)

    if args.limit > 0:
        for eco in list(collected.keys()):
            names = sorted(collected[eco])
            collected[eco] = set(names[:args.limit])
        print(f"\nПосле --limit {args.limit}:")
        for eco, names in collected.items():
            print(f"  {eco}: {len(names)}")

    print("\nОбновление списков:")
    for eco, names in collected.items():
        path = ECOSYSTEM_MAP.get(eco)
        if not path:
            continue
        before, added, total = merge_into_list(path, names)
        print(f"  {path.name}: было {before} → добавлено {added} → стало {total}")

    print("\nГотово. Следующий шаг:")
    print("  python src/preprocessing/expand_dataset.py")


if __name__ == "__main__":
    main()
