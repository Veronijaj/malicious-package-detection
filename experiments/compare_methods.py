"""
Экспериментальное сравнение SML-метода (Random Forest) с традиционными методами.

Методы:
  1. Random Forest (наш метод)
  2. Bandit (статический анализатор Python)
  3. Эвристический сканер (паттерн-матчинг)
  4. OSV (база уязвимостей, опционально — требует интернет)

Запуск:
  python experiments/compare_methods.py
  python experiments/compare_methods.py --limit 200
  python experiments/compare_methods.py --limit 200 --no-osv
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.analysis.analyzer import MaliciousPackageAnalyzer
from src.baselines.bandit_scanner import scan as bandit_scan
from src.baselines.heuristic_scanner import scan as heuristic_scan
from src.baselines.osv_checker import check as osv_check


RESULTS_DIR = PROJECT_ROOT / "experiments" / "results"
DATA_DIR = PROJECT_ROOT / "data"
PACKAGES_DIR = DATA_DIR / "packages"


def load_ground_truth(limit: int) -> list[dict]:
    """Загружает ground-truth метки из package_index.json."""
    index_path = DATA_DIR / "package_index.json"
    with open(index_path, "r", encoding="utf-8") as f:
        index = json.load(f)

    # Фильтруем только те, у которых есть директория
    labeled = []
    for entry in index:
        pkg_name = entry.get("package")
        label = entry.get("label")
        if not pkg_name or label not in ("legal", "malicious"):
            continue
        pkg_dir = PACKAGES_DIR / pkg_name
        if pkg_dir.exists():
            labeled.append({"package": pkg_name, "label": label, "path": pkg_dir})

    # Стратифицированная выборка: limit/2 legal + limit/2 malicious
    legal = [x for x in labeled if x["label"] == "legal"]
    malicious = [x for x in labeled if x["label"] == "malicious"]

    half = limit // 2
    sample = legal[:half] + malicious[:half]
    return sample


def compute_metrics(y_true: list[int], y_pred: list[int]) -> dict:
    """Вычисляет Precision, Recall, F1, FPR, FNR."""
    tp = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 1)
    fp = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 1)
    fn = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 0)
    tn = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 0)

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall    = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1        = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
    fpr       = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    fnr       = fn / (fn + tp) if (fn + tp) > 0 else 0.0

    return {
        "TP": tp, "FP": fp, "FN": fn, "TN": tn,
        "Precision": round(precision, 4),
        "Recall":    round(recall, 4),
        "F1-score":  round(f1, 4),
        "FPR":       round(fpr, 4),
        "FNR":       round(fnr, 4),
    }


def run_experiment(limit: int = 200, use_osv: bool = False) -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    print(f"{'='*70}")
    print(f" Эксперимент: сравнение методов анализа пакетов")
    print(f" Выборка: {limit} пакетов | OSV: {'вкл' if use_osv else 'выкл'}")
    print(f"{'='*70}\n")

    # ── 1. Загрузка выборки ───────────────────────────────────────────────
    print("[1] Загрузка выборки...")
    sample = load_ground_truth(limit)
    print(f"    Загружено: {len(sample)} пакетов "
          f"({sum(1 for x in sample if x['label']=='legal')} legal / "
          f"{sum(1 for x in sample if x['label']=='malicious')} malicious)\n")

    y_true = [1 if x["label"] == "malicious" else 0 for x in sample]

    # ── 2. Random Forest ──────────────────────────────────────────────────
    print("[2] Random Forest (наш метод)...")
    analyzer = MaliciousPackageAnalyzer()
    rf_preds, rf_times, rf_proba = [], [], []

    for i, item in enumerate(sample, 1):
        result = analyzer.analyze(item["path"])
        rf_preds.append(1 if result.verdict == "malicious" else 0)
        rf_times.append(result.analysis_time_sec)
        rf_proba.append(result.probability_malicious)
        if i % 50 == 0 or i == len(sample):
            print(f"    {i}/{len(sample)}")

    rf_metrics = compute_metrics(y_true, rf_preds)
    rf_metrics["avg_time_sec"] = round(np.mean(rf_times), 4)

    # ROC-AUC для RF (есть вероятности)
    try:
        from sklearn.metrics import roc_auc_score
        rf_metrics["ROC-AUC"] = round(roc_auc_score(y_true, rf_proba), 4)
    except Exception:
        rf_metrics["ROC-AUC"] = None

    print(f"    F1={rf_metrics['F1-score']:.4f}  "
          f"ROC-AUC={rf_metrics.get('ROC-AUC', 'N/A')}  "
          f"avg_time={rf_metrics['avg_time_sec']:.3f}s\n")

    # ── 3. Bandit ─────────────────────────────────────────────────────────
    print("[3] Bandit (статический анализатор)...")
    bandit_preds, bandit_times = [], []

    for i, item in enumerate(sample, 1):
        result = bandit_scan(item["path"])
        bandit_preds.append(1 if result.verdict == "malicious" else 0)
        bandit_times.append(result.analysis_time_sec)
        if i % 50 == 0 or i == len(sample):
            print(f"    {i}/{len(sample)}")

    bandit_metrics = compute_metrics(y_true, bandit_preds)
    bandit_metrics["avg_time_sec"] = round(np.mean(bandit_times), 4)
    bandit_metrics["ROC-AUC"] = None

    print(f"    F1={bandit_metrics['F1-score']:.4f}  "
          f"avg_time={bandit_metrics['avg_time_sec']:.3f}s\n")

    # ── 4. Эвристика ──────────────────────────────────────────────────────
    print("[4] Эвристический сканер...")
    heur_preds, heur_times = [], []

    for i, item in enumerate(sample, 1):
        result = heuristic_scan(item["path"])
        heur_preds.append(1 if result.verdict == "malicious" else 0)
        heur_times.append(result.analysis_time_sec)
        if i % 50 == 0 or i == len(sample):
            print(f"    {i}/{len(sample)}")

    heur_metrics = compute_metrics(y_true, heur_preds)
    heur_metrics["avg_time_sec"] = round(np.mean(heur_times), 4)
    heur_metrics["ROC-AUC"] = None

    print(f"    F1={heur_metrics['F1-score']:.4f}  "
          f"avg_time={heur_metrics['avg_time_sec']:.3f}s\n")

    # ── 5. OSV (опционально) ──────────────────────────────────────────────
    osv_metrics: dict | None = None
    if use_osv:
        print("[5] OSV (база уязвимостей)...")
        osv_preds, osv_times = [], []
        for i, item in enumerate(sample, 1):
            result = osv_check(item["package"])
            osv_preds.append(1 if result.verdict == "malicious" else 0)
            osv_times.append(result.analysis_time_sec)
            if i % 25 == 0 or i == len(sample):
                print(f"    {i}/{len(sample)}")
        osv_metrics = compute_metrics(y_true, osv_preds)
        osv_metrics["avg_time_sec"] = round(np.mean(osv_times), 4)
        osv_metrics["ROC-AUC"] = None
        print(f"    F1={osv_metrics['F1-score']:.4f}  "
              f"avg_time={osv_metrics['avg_time_sec']:.3f}s\n")

    # ── 6. Сводная таблица ────────────────────────────────────────────────
    methods = {
        "Random Forest (SML)": rf_metrics,
        "Bandit":              bandit_metrics,
        "Heuristic":           heur_metrics,
    }
    if osv_metrics:
        methods["OSV"] = osv_metrics

    print("\n" + "="*70)
    print(" СВОДНАЯ ТАБЛИЦА РЕЗУЛЬТАТОВ")
    print("="*70)
    cols = ["Precision", "Recall", "F1-score", "FPR", "FNR", "ROC-AUC", "avg_time_sec"]
    header = f"{'Метод':<25}" + "".join(f"{c:>14}" for c in cols)
    print(header)
    print("-"*70)
    for method_name, m in methods.items():
        row = f"{method_name:<25}"
        for c in cols:
            val = m.get(c)
            row += f"{str(val) if val is not None else 'N/A':>14}"
        print(row)
    print("="*70)

    # ── 7. Сохранение результатов ─────────────────────────────────────────
    ts = int(time.time())

    # CSV со сводкой
    summary_path = RESULTS_DIR / f"comparison_summary_{ts}.csv"
    rows = []
    for method_name, m in methods.items():
        rows.append({"Method": method_name, **m})
    pd.DataFrame(rows).to_csv(summary_path, index=False)
    print(f"\n  Сводка: {summary_path}")

    # CSV с детальными предсказаниями
    detail_rows = []
    for i, item in enumerate(sample):
        row = {
            "package": item["package"],
            "true_label": item["label"],
            "rf_pred":     "malicious" if rf_preds[i] else "legal",
            "bandit_pred": "malicious" if bandit_preds[i] else "legal",
            "heur_pred":   "malicious" if heur_preds[i] else "legal",
            "rf_proba_malicious": round(rf_proba[i], 4),
        }
        if osv_metrics:
            row["osv_pred"] = "malicious" if osv_preds[i] else "legal"
        detail_rows.append(row)

    detail_path = RESULTS_DIR / f"comparison_detail_{ts}.csv"
    pd.DataFrame(detail_rows).to_csv(detail_path, index=False)
    print(f"  Детали: {detail_path}")

    # JSON с полными метриками
    json_path = RESULTS_DIR / f"comparison_metrics_{ts}.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(
            {"experiment": {"limit": limit, "timestamp": ts}, "methods": methods},
            f, indent=2, ensure_ascii=False,
        )
    print(f"  Метрики JSON: {json_path}\n")

    # ── 8. График ─────────────────────────────────────────────────────────
    _save_comparison_plot(methods, ts)


def _save_comparison_plot(methods: dict, ts: int) -> None:
    try:
        import matplotlib.pyplot as plt
        import matplotlib
        matplotlib.use("Agg")
    except ImportError:
        print("  (matplotlib не установлен, график пропущен)")
        return

    metrics_to_plot = ["Precision", "Recall", "F1-score"]
    method_names = list(methods.keys())
    x = np.arange(len(metrics_to_plot))
    width = 0.8 / len(method_names)

    fig, ax = plt.subplots(figsize=(10, 6))
    for i, (name, m) in enumerate(methods.items()):
        vals = [m.get(k, 0) or 0 for k in metrics_to_plot]
        offset = (i - len(method_names) / 2 + 0.5) * width
        bars = ax.bar(x + offset, vals, width, label=name)
        for bar, val in zip(bars, vals):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + 0.005,
                f"{val:.3f}",
                ha="center", va="bottom", fontsize=8,
            )

    ax.set_xlabel("Метрика")
    ax.set_ylabel("Значение")
    ax.set_title("Сравнение методов анализа вредоносных пакетов")
    ax.set_xticks(x)
    ax.set_xticklabels(metrics_to_plot)
    ax.set_ylim(0, 1.15)
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.5)

    plt.tight_layout()
    plot_path = RESULTS_DIR / f"comparison_plot_{ts}.png"
    plt.savefig(plot_path, dpi=150)
    plt.close()
    print(f"  График: {plot_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Сравнение методов анализа пакетов")
    parser.add_argument("--limit", type=int, default=200,
                        help="Количество пакетов в эксперименте (default: 200)")
    parser.add_argument("--no-osv", action="store_true",
                        help="Отключить проверку OSV (требует интернет)")
    args = parser.parse_args()

    run_experiment(limit=args.limit, use_osv=not args.no_osv)
