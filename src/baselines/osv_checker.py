"""
Проверка пакета по базе известных уязвимостей OSV (osv.dev).

OSV (Open Source Vulnerabilities) — открытая база данных уязвимостей от Google.
Мы проверяем имя пакета через публичный API: если пакет фигурирует в базе
с критическими CVE — это сигнал о потенциальной вредоносности.

Примечание: OSV хранит уязвимости (CVE), не вредоносные пакеты как таковые.
Наличие CVE ≠ malicious, но это традиционный метод — сигнатурная проверка по базам.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Optional

try:
    import requests as _requests
    _HAS_REQUESTS = True
except ImportError:
    _HAS_REQUESTS = False

OSV_API_URL = "https://api.osv.dev/v1/query"


@dataclass
class OsvResult:
    package_name: str
    verdict: str               # "malicious" | "legal"
    vulnerability_count: int
    vulnerabilities: list[str]
    analysis_time_sec: float
    error: Optional[str] = None


def check(package_name: str, ecosystem: str = "PyPI") -> OsvResult:
    """
    Запрашивает OSV API для пакета и возвращает OsvResult.

    ecosystem: "PyPI" или "npm"
    Вердикт "malicious" если найдены уязвимости.
    """
    t0 = time.perf_counter()

    if not _HAS_REQUESTS:
        elapsed = time.perf_counter() - t0
        return OsvResult(
            package_name=package_name,
            verdict="legal",
            vulnerability_count=0,
            vulnerabilities=[],
            analysis_time_sec=round(elapsed, 3),
            error="requests не установлен",
        )

    payload = {
        "package": {
            "name": package_name,
            "ecosystem": ecosystem,
        }
    }

    try:
        resp = _requests.post(OSV_API_URL, json=payload, timeout=10)
        elapsed = time.perf_counter() - t0

        if resp.status_code != 200:
            return OsvResult(
                package_name=package_name,
                verdict="legal",
                vulnerability_count=0,
                vulnerabilities=[],
                analysis_time_sec=round(elapsed, 3),
                error=f"HTTP {resp.status_code}",
            )

        data = resp.json()
        vulns = data.get("vulns", [])
        vuln_ids = [v.get("id", "UNKNOWN") for v in vulns]

        verdict = "malicious" if len(vulns) > 0 else "legal"

        return OsvResult(
            package_name=package_name,
            verdict=verdict,
            vulnerability_count=len(vulns),
            vulnerabilities=vuln_ids,
            analysis_time_sec=round(elapsed, 3),
        )

    except Exception as exc:
        elapsed = time.perf_counter() - t0
        return OsvResult(
            package_name=package_name,
            verdict="legal",
            vulnerability_count=0,
            vulnerabilities=[],
            analysis_time_sec=round(elapsed, 3),
            error=str(exc),
        )
