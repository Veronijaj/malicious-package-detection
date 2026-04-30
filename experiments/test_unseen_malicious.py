"""
Холдаут-тест: оценка модели на вредоносных пакетах, которых НЕ БЫЛО в обучении.

Логика:
  1. Берём список всех имён в обучающем индексе (data/package_index.json) — это
     "известные" модели пакеты. Плюс БД паттернов.
  2. Из списков downloader/malicious_*.txt берём имена, которых НЕТ в обучении.
  3. Пытаемся скачать каждый (многие уже удалены — это само по себе сигнал).
  4. Тех кого удалось скачать — прогоняем через ML-модель НАПРЯМУЮ, в обход БД.
  5. Считаем метрики: сколько модель определила как malicious (TP), legal (FN),
     uncertain (ни то ни другое).

Запуск:
  python experiments/test_unseen_malicious.py
  python experiments/test_unseen_malicious.py --limit 50 --ecosystem npm
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.analysis.analyzer import MaliciousPackageAnalyzer
from src.api.pypi_downloader import download_from_pypi
from src.api.npm_downloader import download_from_npm

DATA_DIR = PROJECT_ROOT / "data"
DOWNLOADER_DIR = PROJECT_ROOT / "downloader"
RESULTS_DIR = PROJECT_ROOT / "experiments" / "results"


def load_known_names() -> set[str]:
    """Имена всех пакетов которые модель уже видела при обучении."""
    with open(DATA_DIR / "package_index.json", "r", encoding="utf-8") as f:
        index = json.load(f)
    return {e["package"].lower() for e in index if e.get("package")}


def load_candidate_names(ecosystem: str) -> list[str]:
    """Имена из списков malicious_*.txt."""
    file_map = {
        "pip": DOWNLOADER_DIR / "malicious_pip.txt",
        "npm": DOWNLOADER_DIR / "malicious_npm.txt",
    }
    path = file_map[ecosystem]
    names = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            names.append(line)
    return names


def run(ecosystem: str, limit: int) -> None:
    print("=" * 70)
    print(f" Холдаут-тест: вредоносные {ecosystem}-пакеты вне обучающего датасета")
    print("=" * 70)

    known = load_known_names()
    candidates = load_candidate_names(ecosystem)
    unseen = [n for n in candidates if n.lower() not in known]
    print(f"\nВсего malicious-имён в списке: {len(candidates)}")
    print(f"Уже в обучающем датасете:     {len(candidates) - len(unseen)}")
    print(f"Для теста доступно:            {len(unseen)}")

    if len(unseen) > limit:
        unseen = unseen[:limit]
        print(f"Ограничение --limit {limit}: берём первые {limit}")

    analyzer = MaliciousPackageAnalyzer()
    downloader = download_from_pypi if ecosystem == "pip" else download_from_npm

    stats = {
        "tested": 0,
        "TP_malicious": 0,
        "FN_legal": 0,
        "uncertain": 0,
        "removed": 0,
        "download_error": 0,
    }
    per_package: list[dict] = []

    print(f"\nПрогон {len(unseen)} пакетов...\n")
    for i, name in enumerate(unseen, 1):
        print(f"[{i}/{len(unseen)}] {name}", end=" ")
        tmp_dir = None
        try:
            archive, version = downloader(name)
            tmp_dir = archive.parent
        except ValueError as e:
            print(f"— удалён ({e})")
            stats["removed"] += 1
            per_package.append({
                "package": name, "ecosystem": ecosystem,
                "verdict": "removed", "confidence": 0.0,
                "note": "removed from registry (still a malice signal)",
            })
            continue
        except Exception as e:
            print(f"— ошибка скачивания: {e}")
            stats["download_error"] += 1
            per_package.append({
                "package": name, "ecosystem": ecosystem,
                "verdict": "error", "confidence": 0.0,
                "note": str(e),
            })
            continue

        try:
            result = analyzer.analyze(archive)
        finally:
            if tmp_dir and tmp_dir.exists():
                shutil.rmtree(tmp_dir, ignore_errors=True)

        stats["tested"] += 1
        if result.verdict == "malicious":
            stats["TP_malicious"] += 1
            marker = "✓ MAL"
        elif result.verdict == "legal":
            stats["FN_legal"] += 1
            marker = "✗ LEG (ошибка)"
        else:
            stats["uncertain"] += 1
            marker = "? UNC"

        print(f"— {marker}  ({result.confidence:.0%})")
        per_package.append({
            "package": name, "ecosystem": ecosystem,
            "verdict": result.verdict,
            "confidence": round(result.confidence, 4),
            "prob_malicious": round(result.probability_malicious, 4),
            "note": "",
        })

    # ── Итоговые метрики ──
    tested = stats["tested"]
    tp = stats["TP_malicious"]
    fn = stats["FN_legal"]
    unc = stats["uncertain"]

    print("\n" + "=" * 70)
    print(" ИТОГИ")
    print("=" * 70)
    print(f"\nПроанализировано моделью: {tested}")
    print(f"  ✓ Выявлено как malicious (TP):  {tp}  ({tp/max(tested,1):.0%})")
    print(f"  ✗ Пропущено как legal (FN):     {fn}  ({fn/max(tested,1):.0%})")
    print(f"  ? Неопределённо (uncertain):    {unc} ({unc/max(tested,1):.0%})")
    print(f"\nДополнительно:")
    print(f"  Уже удалены с реестра:  {stats['removed']}")
    print(f"  Ошибки скачивания:      {stats['download_error']}")
    print()

    if tested > 0:
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0
        print(f"  Recall (на свежих данных): {recall:.4f}")
        detection_rate = (tp + unc) / tested
        print(f"  Detection rate (MAL+UNC):  {detection_rate:.4f}")

    # ── Сохранение ──
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = int(time.time())
    csv_path = RESULTS_DIR / f"holdout_{ecosystem}_{ts}.csv"
    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["package", "ecosystem", "verdict",
                                           "confidence", "prob_malicious", "note"])
        w.writeheader()
        for row in per_package:
            w.writerow({**{"confidence": "", "prob_malicious": "", "note": ""}, **row})
    print(f"\nДетали: {csv_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ecosystem", choices=["pip", "npm"], default="pip")
    parser.add_argument("--limit", type=int, default=30,
                        help="Сколько пакетов тестировать (default 30)")
    args = parser.parse_args()
    run(args.ecosystem, args.limit)
