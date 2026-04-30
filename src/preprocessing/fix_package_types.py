"""
Исправление типов пакетов в package_index.json.

Проставляет type='npm' или type='pip' для записей, где он не указан,
на основе структуры файлов (npm-пакеты содержат ./name/package/ префикс).
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
INDEX_FILE = PROJECT_ROOT / "data" / "package_index.json"


def detect_type(entry: dict) -> str:
    """Определяет тип пакета по файлам."""
    files = entry.get("files", [])
    if not files:
        return "unknown"

    # npm-tarball распаковывается в папку package/ — характерный маркер
    npm_hits = sum(1 for f in files if "/package/" in f)
    if npm_hits / len(files) > 0.5:
        return "npm"

    # Много .py файлов → pip
    py_hits = sum(1 for f in files if f.endswith(".py"))
    if py_hits / len(files) > 0.3:
        return "pip"

    # Много .js/.ts → npm
    js_hits = sum(1 for f in files if f.endswith((".js", ".ts", ".jsx", ".tsx", ".mjs", ".cjs")))
    if js_hits / len(files) > 0.3:
        return "npm"

    return "unknown"


def main() -> None:
    with open(INDEX_FILE, "r", encoding="utf-8") as f:
        index = json.load(f)

    print(f"Записей в индексе: {len(index)}")

    before = Counter((e.get("type", "?"), e.get("label", "?")) for e in index)
    print("\nДо исправления:")
    for (t, l), c in sorted(before.items()):
        print(f"  {t}/{l}: {c}")

    fixed = 0
    for entry in index:
        if not entry.get("type"):
            detected = detect_type(entry)
            if detected != "unknown":
                entry["type"] = detected
                fixed += 1

    after = Counter((e.get("type", "?"), e.get("label", "?")) for e in index)
    print(f"\nИсправлено: {fixed}")
    print("\nПосле исправления:")
    for (t, l), c in sorted(after.items()):
        print(f"  {t}/{l}: {c}")

    with open(INDEX_FILE, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=2)
    print(f"\nСохранено: {INDEX_FILE}")


if __name__ == "__main__":
    main()
