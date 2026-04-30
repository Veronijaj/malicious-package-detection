"""
Загрузка пакета с PyPI по имени.

Использует PyPI JSON API для получения URL последней версии,
затем скачивает wheel или sdist во временную директорию.
"""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

import requests

PYPI_JSON_URL = "https://pypi.org/pypi/{name}/json"


def download_from_pypi(package_name: str) -> tuple[Path, str]:
    """
    Скачивает последнюю версию пакета с PyPI.

    Возвращает (путь к временному файлу, версия).
    Вызывающий код отвечает за удаление временной директории.
    """
    resp = requests.get(PYPI_JSON_URL.format(name=package_name), timeout=15)
    if resp.status_code == 404:
        raise ValueError(
            f"Пакет '{package_name}' не найден на PyPI. "
            f"Возможно, он был удалён как вредоносный."
        )
    resp.raise_for_status()

    data = resp.json()
    version = data["info"]["version"]
    releases = data["releases"].get(version, [])

    # Предпочитаем wheel, иначе берём sdist
    file_info = None
    for r in releases:
        if r["packagetype"] == "bdist_wheel":
            file_info = r
            break
    if file_info is None:
        for r in releases:
            if r["packagetype"] == "sdist":
                file_info = r
                break
    if file_info is None:
        raise ValueError(f"Нет доступных файлов для '{package_name}' v{version}")

    url = file_info["url"]
    filename = file_info["filename"]

    tmp_dir = tempfile.mkdtemp(prefix="pypi_dl_")
    dest = Path(tmp_dir) / filename

    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            shutil.copyfileobj(r.raw, f)

    return dest, version
