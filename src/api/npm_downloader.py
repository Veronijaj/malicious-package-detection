"""
Загрузка npm-пакета по имени из публичного реестра.
https://registry.npmjs.org/{name} → метаданные с URL tarball'а последней версии.
"""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

import requests

NPM_REGISTRY_URL = "https://registry.npmjs.org/{name}"


def download_from_npm(package_name: str) -> tuple[Path, str]:
    """
    Скачивает последнюю версию npm-пакета.
    Возвращает (путь к .tgz, версия). Вызывающий удаляет tmp-директорию.
    """
    resp = requests.get(NPM_REGISTRY_URL.format(name=package_name), timeout=15)
    if resp.status_code == 404:
        raise ValueError(
            f"Пакет '{package_name}' не найден в npm. "
            f"Возможно, он был удалён как вредоносный."
        )
    resp.raise_for_status()

    data = resp.json()
    latest = data.get("dist-tags", {}).get("latest")
    if not latest:
        raise ValueError(f"Не удалось определить последнюю версию '{package_name}'")

    release = data["versions"].get(latest)
    if not release:
        raise ValueError(f"Нет данных для версии {latest}")

    tarball_url = release["dist"]["tarball"]
    filename = tarball_url.rsplit("/", 1)[-1]

    tmp_dir = tempfile.mkdtemp(prefix="npm_dl_")
    dest = Path(tmp_dir) / filename

    with requests.get(tarball_url, stream=True, timeout=60) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            shutil.copyfileobj(r.raw, f)

    return dest, latest
