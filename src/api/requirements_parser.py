"""
Парсер файлов requirements.txt.

Поддерживает форматы:
  requests==2.31.0
  flask>=2.0,<3.0
  numpy~=1.24
  django  (без версии)
  package[extra]==1.0
  # комментарии — пропускаются
  -r other.txt — пропускаются
  -e git+https://... — пропускаются
"""
from __future__ import annotations

import re

_SKIP = re.compile(r"^\s*(#|-r |-e |--)")
_NAME = re.compile(r"^\s*([A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?)")


def parse_requirements(content: str) -> list[str]:
    """Возвращает список имён пакетов из содержимого requirements.txt."""
    names: list[str] = []
    for line in content.splitlines():
        line = line.strip()
        if not line or _SKIP.match(line):
            continue
        m = _NAME.match(line)
        if m:
            name = m.group(1).replace("_", "-").lower()
            names.append(name)
    return names
