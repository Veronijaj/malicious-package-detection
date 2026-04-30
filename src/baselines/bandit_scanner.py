"""
Обёртка над Bandit — статическим анализатором безопасности Python-кода.

Bandit проверяет Python-файлы по набору правил (SQL-инъекции, небезопасные функции,
хардкод паролей и т.д.) и назначает severity HIGH/MEDIUM/LOW каждой находке.
Мы преобразуем результат в бинарный вердикт: если (HIGH + MEDIUM)-находок > threshold → malicious.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path
from dataclasses import dataclass
from typing import Optional


@dataclass
class BanditResult:
    package_name: str
    verdict: str               # "malicious" | "legal"
    high_issues: int
    medium_issues: int
    low_issues: int
    total_issues: int
    analysis_time_sec: float
    error: Optional[str] = None


def scan(package_dir: str | Path, high_threshold: int = 3) -> BanditResult:
    """
    Запускает Bandit на директории пакета.

    high_threshold: минимальное количество (HIGH + MEDIUM)-severity проблем для вердикта "malicious".
    """
    package_dir = Path(package_dir)
    pkg_name = package_dir.name
    t0 = time.perf_counter()

    # Собираем Python-файлы
    py_files = list(package_dir.rglob("*.py"))
    if not py_files:
        elapsed = time.perf_counter() - t0
        return BanditResult(
            package_name=pkg_name,
            verdict="legal",
            high_issues=0,
            medium_issues=0,
            low_issues=0,
            total_issues=0,
            analysis_time_sec=round(elapsed, 3),
        )

    cmd = [
        sys.executable, "-m", "bandit",
        "-r", str(package_dir),
        "-f", "json",
        "-q",
        "--exit-zero",
    ]

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=60,
        )
        elapsed = time.perf_counter() - t0
        data = json.loads(proc.stdout or "{}")
    except subprocess.TimeoutExpired:
        elapsed = time.perf_counter() - t0
        return BanditResult(
            package_name=pkg_name,
            verdict="legal",
            high_issues=0,
            medium_issues=0,
            low_issues=0,
            total_issues=0,
            analysis_time_sec=round(elapsed, 3),
            error="timeout",
        )
    except Exception as exc:
        elapsed = time.perf_counter() - t0
        return BanditResult(
            package_name=pkg_name,
            verdict="legal",
            high_issues=0,
            medium_issues=0,
            low_issues=0,
            total_issues=0,
            analysis_time_sec=round(elapsed, 3),
            error=str(exc),
        )

    results = data.get("results", [])
    high = sum(1 for r in results if r.get("issue_severity") == "HIGH")
    medium = sum(1 for r in results if r.get("issue_severity") == "MEDIUM")
    low = sum(1 for r in results if r.get("issue_severity") == "LOW")

    verdict = "malicious" if (high + medium) >= high_threshold else "legal"

    return BanditResult(
        package_name=pkg_name,
        verdict=verdict,
        high_issues=high,
        medium_issues=medium,
        low_issues=low,
        total_issues=len(results),
        analysis_time_sec=round(elapsed, 3),
    )
