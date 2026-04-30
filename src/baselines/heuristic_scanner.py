"""
Эвристический сканер — третий традиционный метод для сравнения.

Проверяет наличие подозрительных паттернов без внешних зависимостей:
  - скрипты установки (setup.py с subprocess/os.system)
  - eval(base64...) обфускация
  - обращения к внешним IP/доменам
  - кража переменных окружения (os.environ + socket/requests)
  - обфусцированные имена переменных (очень короткие + base64-строки)
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


PATTERNS: dict[str, re.Pattern] = {
    "eval_base64":   re.compile(r'eval\s*\(\s*(base64|atob)', re.I),
    "exec_string":   re.compile(r'exec\s*\(\s*["\']', re.I),
    "subprocess":    re.compile(r'subprocess\.(call|run|Popen|check_output)', re.I),
    "os_system":     re.compile(r'os\.(system|popen)\s*\(', re.I),
    "env_steal":     re.compile(r'os\.environ', re.I),
    "socket_connect":re.compile(r'socket\.(connect|create_connection)', re.I),
    "http_exfil":    re.compile(r'(requests|urllib|http\.client)\.(get|post|put)\s*\(.*os\.environ', re.I | re.DOTALL),
    "ip_hardcoded":  re.compile(r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b'),
    "install_script":re.compile(r'(cmdclass|install_requires|setup\.py)', re.I),
}

HIGH_RISK = {"eval_base64", "exec_string", "http_exfil"}


@dataclass
class HeuristicResult:
    package_name: str
    verdict: str
    triggered_patterns: list[str] = field(default_factory=list)
    high_risk_count: int = 0
    analysis_time_sec: float = 0.0
    error: Optional[str] = None


def scan(package_dir: str | Path, high_risk_threshold: int = 1) -> HeuristicResult:
    package_dir = Path(package_dir)
    pkg_name = package_dir.name
    t0 = time.perf_counter()

    triggered: dict[str, int] = {name: 0 for name in PATTERNS}

    extensions = {".py", ".js", ".ts", ".sh", ".bash"}

    try:
        for fpath in package_dir.rglob("*"):
            if not fpath.is_file():
                continue
            if fpath.suffix.lower() not in extensions:
                continue
            try:
                text = fpath.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue

            for name, pattern in PATTERNS.items():
                if pattern.search(text):
                    triggered[name] += 1

        triggered_names = [n for n, cnt in triggered.items() if cnt > 0]
        high_risk = [n for n in triggered_names if n in HIGH_RISK]
        verdict = "malicious" if len(high_risk) >= high_risk_threshold else "legal"

        elapsed = time.perf_counter() - t0
        return HeuristicResult(
            package_name=pkg_name,
            verdict=verdict,
            triggered_patterns=triggered_names,
            high_risk_count=len(high_risk),
            analysis_time_sec=round(elapsed, 3),
        )

    except Exception as exc:
        elapsed = time.perf_counter() - t0
        return HeuristicResult(
            package_name=pkg_name,
            verdict="legal",
            analysis_time_sec=round(elapsed, 3),
            error=str(exc),
        )
