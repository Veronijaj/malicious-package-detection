"""
Извлечение признаков из пакетов для модели классификации.

Объединяет в один класс TF-IDF-векторайзер и StandardScaler, которые должны
быть зафиксированы на этапе обучения и использованы без изменений при анализе
новых пакетов.

В оригинальном скрипте препроцессинга векторайзер не сохранялся, из-за чего
было невозможно обработать новый пакет для inference. Класс FeatureExtractor
решает это: fit → save → load → transform.
"""
from __future__ import annotations

import pickle
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import StandardScaler

# Совместимый импорт: работает и при запуске файла напрямую,
# и при импорте как модуля пакета (from src.preprocessing...).
try:
    from .text_cleaner import extract_tokens_from_package
except ImportError:
    from text_cleaner import extract_tokens_from_package  # type: ignore


class FeatureExtractor:
    """
    Превращает директории пакетов в матрицу признаков (n_packages × n_features),
    готовую к подаче в Random Forest.

    Пример при обучении:

        fe = FeatureExtractor(max_features=1024, verbose=True)
        X = fe.fit_transform(['data/packages/requests', 'data/packages/evil_pkg', ...])
        fe.save('models/')

    Пример при inference:

        fe = FeatureExtractor.load('models/')
        x = fe.transform_package('path/to/unknown/package')
    """

    VECTORIZER_FILENAME = "tfidf_vectorizer.pkl"
    SCALER_FILENAME = "scaler.pkl"

    def __init__(
        self,
        max_features: int = 1024,
        ngram_range: tuple[int, int] = (1, 2),
        min_df: int = 2,
        max_df: float = 0.95,
        verbose: bool = False,
    ) -> None:
        self.max_features = max_features
        self.ngram_range = ngram_range
        self.min_df = min_df
        self.max_df = max_df
        self.verbose = verbose

        self.vectorizer: TfidfVectorizer | None = None
        self.scaler: StandardScaler | None = None
        self._fitted: bool = False

    # ---------- внутренние утилиты ----------

    def _package_to_text(self, package_dir: str | Path) -> str:
        tokens = extract_tokens_from_package(package_dir)
        return " ".join(tokens)

    def _packages_to_texts(self, package_dirs: list[str | Path]) -> list[str]:
        total = len(package_dirs)
        texts: list[str] = []
        for i, p in enumerate(package_dirs, 1):
            texts.append(self._package_to_text(p))
            if self.verbose and (i % 50 == 0 or i == total):
                print(f"   Обработано пакетов: {i}/{total}")
        return texts

    def _build_vectorizer(self) -> TfidfVectorizer:
        return TfidfVectorizer(
            max_features=self.max_features,
            ngram_range=self.ngram_range,
            min_df=self.min_df,
            max_df=self.max_df,
        )

    # ---------- основной API ----------

    def fit_transform(self, package_dirs: list[str | Path]) -> np.ndarray:
        texts = self._packages_to_texts(package_dirs)

        self.vectorizer = self._build_vectorizer()
        X = self.vectorizer.fit_transform(texts).toarray()

        self.scaler = StandardScaler()
        X_scaled = self.scaler.fit_transform(X)

        self._fitted = True
        return X_scaled

    def transform(self, package_dirs: list[str | Path]) -> np.ndarray:
        if not self._fitted:
            raise RuntimeError(
                "FeatureExtractor не обучен. Вызовите fit_transform() или load()."
            )
        texts = self._packages_to_texts(package_dirs)
        X = self.vectorizer.transform(texts).toarray()
        return self.scaler.transform(X)

    def transform_package(self, package_dir: str | Path) -> np.ndarray:
        """Удобная обёртка для одного пакета. Возвращает массив формы (1, n_features)."""
        return self.transform([package_dir])

    # ---------- сериализация ----------

    def save(self, model_dir: str | Path) -> None:
        if not self._fitted:
            raise RuntimeError("Нельзя сохранить необученный FeatureExtractor.")
        model_dir = Path(model_dir)
        model_dir.mkdir(parents=True, exist_ok=True)

        with open(model_dir / self.VECTORIZER_FILENAME, "wb") as f:
            pickle.dump(self.vectorizer, f)
        with open(model_dir / self.SCALER_FILENAME, "wb") as f:
            pickle.dump(self.scaler, f)

    @classmethod
    def load(cls, model_dir: str | Path) -> "FeatureExtractor":
        model_dir = Path(model_dir)
        fe = cls()
        with open(model_dir / cls.VECTORIZER_FILENAME, "rb") as f:
            fe.vectorizer = pickle.load(f)
        with open(model_dir / cls.SCALER_FILENAME, "rb") as f:
            fe.scaler = pickle.load(f)
        fe._fitted = True
        return fe

    # ---------- свойства ----------

    @property
    def n_features(self) -> int:
        if not self._fitted:
            raise RuntimeError("FeatureExtractor ещё не обучен.")
        return len(self.vectorizer.get_feature_names_out())

    @property
    def is_fitted(self) -> bool:
        return self._fitted