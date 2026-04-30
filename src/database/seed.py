"""
Инициализация и заполнение базы данных.

Запуск:
  python src/database/seed.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from src.database.db import init_db, seed_known_malicious, count_results, list_patterns


def read_names_from_file(path: Path) -> list[str]:
    """Читает имена пакетов из текстового файла (по одному на строку, # комментарии)."""
    if not path.exists():
        return []
    names = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            names.append(line)
    return names


def main() -> None:
    print("Инициализация базы данных...")
    init_db()
    print(f"  БД создана: {PROJECT_ROOT / 'data' / 'analysis.db'}")

    # 1. Из обучающего датасета (malicious_pattern → ground truth)
    index_path = PROJECT_ROOT / "data" / "package_index.json"
    with open(index_path, "r", encoding="utf-8") as f:
        index = json.load(f)

    malicious_names = [
        e["package"] for e in index
        if e.get("label") == "malicious" and e.get("package")
    ]
    print(f"\n[1/2] Из обучающего датасета: {len(malicious_names)} имён")
    added_train = seed_known_malicious(malicious_names, source="training_dataset")
    print(f"      Добавлено: {added_train}")

    # 2. Из публичных списков (OSSF + ручные) — ВСЕ известные malicious имена,
    # даже те, которых у нас нет в package_index (удалены с реестров).
    downloader_dir = PROJECT_ROOT / "downloader"
    ossf_pip = read_names_from_file(downloader_dir / "malicious_pip.txt")
    ossf_npm = read_names_from_file(downloader_dir / "malicious_npm.txt")

    print(f"\n[2/2] Из публичных списков (OSSF + ручные):")
    print(f"      malicious_pip.txt: {len(ossf_pip)} имён")
    print(f"      malicious_npm.txt: {len(ossf_npm)} имён")
    added_ossf = seed_known_malicious(ossf_pip + ossf_npm, source="ossf_public_lists")
    print(f"      Добавлено новых: {added_ossf}")

    patterns = list_patterns("package_name", limit=5)
    print(f"\nПримеры записей в malicious_patterns:")
    for p in patterns:
        print(f"  [{p['severity']}] {p['value']}  ({p['source']})")

    stats = count_results()
    total_patterns = len(list_patterns("package_name", limit=1_000_000))
    print(f"\nСтатистика:")
    print(f"  Всего malicious-паттернов в БД: {total_patterns}")
    print(f"  Результатов анализа в БД:       {stats}")
    print("\nГотово.")


if __name__ == "__main__":
    main()
