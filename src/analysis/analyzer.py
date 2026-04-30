"""
Ядро системы анализа пакетов.

MaliciousPackageAnalyzer загружает обученные модели (Random Forest + FeatureExtractor)
и анализирует пакеты, возвращая структурированный результат AnalysisResult.
"""
from __future__ import annotations

import json
import pickle
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[2]

import sys
sys.path.insert(0, str(PROJECT_ROOT))

from src.preprocessing.feature_extractor import FeatureExtractor
from src.analysis.package_loader import load_package, get_package_name


MODELS_DIR = PROJECT_ROOT / "models"

# Минимальная уверенность для вынесения вердикта malicious/legal.
# При confidence ниже этого значения вердикт = "uncertain" —
# пользователю сообщается, что модель не может уверенно классифицировать пакет.
CONFIDENCE_THRESHOLD = 0.65


@dataclass
class AnalysisResult:
    package_name: str
    verdict: str                      # "malicious" | "legal"
    confidence: float                 # вероятность вердикта [0, 1]
    probability_malicious: float
    probability_legal: float
    analysis_time_sec: float
    features_extracted: int
    error: Optional[str] = None
    details: dict = field(default_factory=dict)

    @property
    def is_malicious(self) -> bool:
        return self.verdict == "malicious"

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=indent)


class MaliciousPackageAnalyzer:
    """
    Анализирует пакеты с помощью обученного Random Forest.

    Пример:
        analyzer = MaliciousPackageAnalyzer()
        result = analyzer.analyze("data/packages/some-pkg")
        print(result.verdict, result.confidence)
    """

    def __init__(self, models_dir: str | Path = MODELS_DIR) -> None:
        models_dir = Path(models_dir)
        self._fe = FeatureExtractor.load(models_dir)

        with open(models_dir / "random_forest.pkl", "rb") as f:
            self._model = pickle.load(f)

        with open(models_dir / "label_encoder.pkl", "rb") as f:
            self._le = pickle.load(f)

        self._classes: list[str] = list(self._le.classes_)

    def analyze(self, package_source: str | Path) -> AnalysisResult:
        """
        Анализирует пакет и возвращает AnalysisResult.

        package_source — директория пакета или путь к архиву (.zip/.whl/.tar.gz).
        """
        pkg_name = get_package_name(package_source)
        t0 = time.perf_counter()

        try:
            with load_package(package_source) as pkg_dir:
                x = self._fe.transform_package(pkg_dir)
        except Exception as exc:
            elapsed = time.perf_counter() - t0
            return AnalysisResult(
                package_name=pkg_name,
                verdict="unknown",
                confidence=0.0,
                probability_malicious=0.0,
                probability_legal=0.0,
                analysis_time_sec=round(elapsed, 3),
                features_extracted=0,
                error=str(exc),
            )

        proba = self._model.predict_proba(x)[0]
        pred_idx = int(np.argmax(proba))
        confidence = float(proba[pred_idx])
        verdict = self._classes[pred_idx]
        if confidence < CONFIDENCE_THRESHOLD:
            verdict = "uncertain"

        mal_idx = self._classes.index("malicious") if "malicious" in self._classes else -1
        leg_idx = self._classes.index("legal") if "legal" in self._classes else -1

        prob_mal = float(proba[mal_idx]) if mal_idx >= 0 else 0.0
        prob_leg = float(proba[leg_idx]) if leg_idx >= 0 else 0.0

        elapsed = time.perf_counter() - t0

        return AnalysisResult(
            package_name=pkg_name,
            verdict=verdict,
            confidence=confidence,
            probability_malicious=prob_mal,
            probability_legal=prob_leg,
            analysis_time_sec=round(elapsed, 3),
            features_extracted=int(x.shape[1]),
            details={
                "model": "RandomForestClassifier",
                "n_features": int(x.shape[1]),
                "classes": self._classes,
            },
        )

    def analyze_batch(
        self, package_sources: list[str | Path]
    ) -> list[AnalysisResult]:
        """Анализирует список пакетов последовательно."""
        return [self.analyze(src) for src in package_sources]
