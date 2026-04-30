"""
Полный пайплайн обучения модели классификации вредоносных пакетов.

Что делает:
  1. Читает data/package_index.json — список пакетов с метками legal/malicious.
  2. Извлекает признаки (TF-IDF) через FeatureExtractor.
  3. Обучает Random Forest с гиперпараметрами, подобранными на этапе 3.
  4. Оценивает метрики на отложенной тестовой выборке.
  5. Сохраняет ВСЕ артефакты в models/:
        - tfidf_vectorizer.pkl  (был потерян в старом пайплайне — теперь есть)
        - scaler.pkl
        - random_forest.pkl
        - label_encoder.pkl
        - model_info.json       (параметры + итоговые метрики)
     И кэш-данные в data/:
        - features.npy          (матрица признаков, чтобы не пересчитывать)
        - labels.csv

Запуск из корня проекта:
    python src/training/train_pipeline.py
"""
from __future__ import annotations

import json
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    f1_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder

# --- Делаем корень проекта импортируемым ---
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from src.preprocessing.feature_extractor import FeatureExtractor  # noqa: E402

# --- Пути ---
DATA_DIR = PROJECT_ROOT / "data"
PACKAGES_DIR = DATA_DIR / "packages"
INDEX_FILE = DATA_DIR / "package_index.json"
MODELS_DIR = PROJECT_ROOT / "models"

# --- Лучшие гиперпараметры (этап 3, F1=0.98 на старом пайплайне) ---
RF_BEST_PARAMS: dict = {
    "n_estimators": 300,
    "max_depth": 20,
    "min_samples_split": 2,
    "min_samples_leaf": 1,
    "max_features": "sqrt",
    "class_weight": "balanced",
    "random_state": 42,
    "n_jobs": -1,
}


def load_package_index() -> list[dict]:
    """Загружает индекс пакетов."""
    if not INDEX_FILE.exists():
        raise FileNotFoundError(f"Не найден индекс пакетов: {INDEX_FILE}")
    with open(INDEX_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def prepare_training_data(index: list[dict]) -> tuple[list[Path], list[str]]:
    """
    Сопоставляет записи индекса с реальными директориями в data/packages/.
    Пакеты, для которых директория не найдена, пропускаются с предупреждением.
    """
    package_paths: list[Path] = []
    labels: list[str] = []
    missing = 0

    for entry in index:
        pkg_name = entry.get("package")
        label = entry.get("label", "unknown")

        if not pkg_name or label == "unknown":
            continue

        pkg_path = PACKAGES_DIR / pkg_name
        if not pkg_path.exists() or not pkg_path.is_dir():
            missing += 1
            continue

        package_paths.append(pkg_path)
        labels.append(label)

    if missing:
        print(f"   ⚠️  Пропущено {missing} пакетов: директория не найдена")

    return package_paths, labels


def main() -> None:
    print("=" * 72)
    print(" Обучение модели классификации вредоносных пакетов")
    print("=" * 72)

    # ---------- 1. Индекс пакетов ----------
    print("\n[1/6] Загрузка индекса пакетов...")
    index = load_package_index()
    print(f"      Записей в индексе: {len(index)}")

    print("\n[2/6] Поиск директорий пакетов...")
    package_paths, labels = prepare_training_data(index)
    print(f"      Найдено директорий: {len(package_paths)}")

    label_counts = pd.Series(labels).value_counts()
    print(f"      Распределение меток:")
    for lbl, cnt in label_counts.items():
        print(f"         {lbl}: {cnt}")

    if len(package_paths) < 20:
        print("\n❌ Слишком мало пакетов для обучения (нужно минимум 20).")
        print("   Проверьте data/packages/ и data/package_index.json")
        sys.exit(1)

    # ---------- 2. Извлечение признаков ----------
    print("\n[3/6] Извлечение признаков TF-IDF...")
    t0 = time.time()
    fe = FeatureExtractor(
        max_features=1024,
        ngram_range=(1, 2),
        min_df=2,
        max_df=0.95,
        verbose=True,
    )
    X = fe.fit_transform(package_paths)
    t_feat = time.time() - t0
    print(f"      Матрица признаков: {X.shape}")
    print(f"      Время: {t_feat:.1f} сек")

    # ---------- 3. Кодирование меток ----------
    le = LabelEncoder()
    y = le.fit_transform(labels)
    print(f"      Классы: {list(le.classes_)}")

    # ---------- 4. Train/test split ----------
    print("\n[4/6] Разделение train/test (80/20)...")
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    print(f"      Train: {X_train.shape[0]}, Test: {X_test.shape[0]}")

    # ---------- 5. Обучение Random Forest ----------
    print("\n[5/6] Обучение Random Forest...")
    print(f"      Гиперпараметры:")
    for k, v in RF_BEST_PARAMS.items():
        print(f"         {k}: {v}")

    t0 = time.time()
    model = RandomForestClassifier(**RF_BEST_PARAMS)
    model.fit(X_train, y_train)
    t_train = time.time() - t0
    print(f"      Обучено за {t_train:.1f} сек")

    # ---------- 6. Оценка модели ----------
    print("\n[6/6] Оценка на тестовой выборке...")
    y_pred = model.predict(X_test)
    y_proba = model.predict_proba(X_test)

    accuracy = float(np.mean(y_pred == y_test))
    f1_weighted = float(f1_score(y_test, y_pred, average="weighted"))
    roc_auc: float | None = None
    if len(le.classes_) == 2:
        roc_auc = float(roc_auc_score(y_test, y_proba[:, 1]))

    cm = confusion_matrix(y_test, y_pred)

    print(f"      Accuracy:      {accuracy:.4f}")
    print(f"      F1 (weighted): {f1_weighted:.4f}")
    if roc_auc is not None:
        print(f"      ROC-AUC:       {roc_auc:.4f}")
    print()
    print(classification_report(y_test, y_pred, target_names=le.classes_))
    print(f"      Confusion matrix:\n{cm}")

    # ---------- Сохранение ----------
    print("\nСохранение артефактов...")
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    fe.save(MODELS_DIR)
    print(f"  ✓ models/{FeatureExtractor.VECTORIZER_FILENAME}")
    print(f"  ✓ models/{FeatureExtractor.SCALER_FILENAME}")

    with open(MODELS_DIR / "random_forest.pkl", "wb") as f:
        pickle.dump(model, f)
    print("  ✓ models/random_forest.pkl")

    with open(MODELS_DIR / "label_encoder.pkl", "wb") as f:
        pickle.dump(le, f)
    print("  ✓ models/label_encoder.pkl")

    np.save(DATA_DIR / "features.npy", X)
    pd.DataFrame({"label": labels}).to_csv(DATA_DIR / "labels.csv", index=False)
    print("  ✓ data/features.npy")
    print("  ✓ data/labels.csv")

    info = {
        "model": "RandomForestClassifier",
        "hyperparameters": RF_BEST_PARAMS,
        "data": {
            "total_packages": len(package_paths),
            "train_size": int(X_train.shape[0]),
            "test_size": int(X_test.shape[0]),
            "n_features": int(X.shape[1]),
            "classes": list(le.classes_),
            "class_distribution": {str(k): int(v) for k, v in label_counts.items()},
        },
        "metrics": {
            "accuracy": accuracy,
            "f1_weighted": f1_weighted,
            "roc_auc": roc_auc,
            "confusion_matrix": cm.tolist(),
        },
        "timing_seconds": {
            "feature_extraction": round(t_feat, 2),
            "training": round(t_train, 2),
        },
    }
    with open(MODELS_DIR / "model_info.json", "w", encoding="utf-8") as f:
        json.dump(info, f, indent=2, ensure_ascii=False)
    print("  ✓ models/model_info.json")

    print("\n" + "=" * 72)
    print(" ✓ Готово. Модели сохранены в models/")
    print("=" * 72)


if __name__ == "__main__":
    main()