"""
Загрузчик пакетов для анализа.

Принимает путь к пакету в любом формате:
  - директория (уже распакованный пакет)
  - .zip / .whl / .tar.gz / .tgz (архивы, будут распакованы во временную папку)

Возвращает Path к директории с содержимым пакета.
Временные директории удаляются автоматически при выходе из контекстного менеджера.
"""
from __future__ import annotations

import shutil
import tarfile
import tempfile
import zipfile
from pathlib import Path
from contextlib import contextmanager
from typing import Generator


SUPPORTED_ARCHIVES = {".zip", ".whl", ".gz", ".tgz", ".tar", ".conda", ".bz2"}


def _is_archive(path: Path) -> bool:
    suffix = path.suffix.lower()
    if suffix in {".zip", ".whl", ".tgz", ".conda"}:
        return True
    name = path.name.lower()
    if name.endswith(".tar.gz") or name.endswith(".tar.bz2"):
        return True
    return False


def _extract_archive(archive_path: Path, dest_dir: Path) -> Path:
    name = archive_path.name.lower()
    suffix = archive_path.suffix.lower()

    if name.endswith(".tar.gz") or suffix == ".tgz":
        with tarfile.open(archive_path, "r:gz") as tf:
            tf.extractall(dest_dir)
    elif name.endswith(".tar.bz2"):
        # conda old format
        with tarfile.open(archive_path, "r:bz2") as tf:
            tf.extractall(dest_dir)
    elif suffix == ".conda":
        # conda new format — это ZIP с вложенными tar-файлами (info-*.tar.zst, pkg-*.tar.zst)
        with zipfile.ZipFile(archive_path, "r") as zf:
            zf.extractall(dest_dir)
        # разворачиваем вложенные pkg-*.tar.zst (если zstandard установлен)
        for inner in list(dest_dir.glob("pkg-*.tar.zst")):
            _try_extract_zst(inner, dest_dir)
    elif suffix in {".zip", ".whl"}:
        with zipfile.ZipFile(archive_path, "r") as zf:
            zf.extractall(dest_dir)
    else:
        raise ValueError(f"Неподдерживаемый формат архива: {archive_path.suffix}")

    # Если внутри один каталог — возвращаем его, иначе — корень распакованного
    children = list(dest_dir.iterdir())
    if len(children) == 1 and children[0].is_dir():
        return children[0]
    return dest_dir


def _try_extract_zst(zst_path: Path, dest_dir: Path) -> None:
    """Пытается распаковать .tar.zst. Если zstandard не установлен — пропускает."""
    try:
        import zstandard  # type: ignore
    except ImportError:
        return
    tar_path = zst_path.with_suffix("")
    with open(zst_path, "rb") as f_in, open(tar_path, "wb") as f_out:
        zstandard.ZstdDecompressor().copy_stream(f_in, f_out)
    with tarfile.open(tar_path, "r") as tf:
        tf.extractall(dest_dir)
    tar_path.unlink(missing_ok=True)
    zst_path.unlink(missing_ok=True)


@contextmanager
def load_package(source: str | Path) -> Generator[Path, None, None]:
    """
    Контекстный менеджер: возвращает Path к директории пакета.

    Пример:
        with load_package("path/to/requests-2.31.0.tar.gz") as pkg_dir:
            files = list(pkg_dir.rglob("*.py"))
    """
    source = Path(source)

    if not source.exists():
        raise FileNotFoundError(f"Путь не существует: {source}")

    if source.is_dir():
        yield source
        return

    if _is_archive(source):
        tmp = tempfile.mkdtemp(prefix="pkg_analysis_")
        try:
            extracted = _extract_archive(source, Path(tmp))
            yield extracted
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        return

    raise ValueError(
        f"Неподдерживаемый тип источника: {source}. "
        "Ожидается директория, .zip, .whl или .tar.gz"
    )


def get_package_name(source: str | Path) -> str:
    """Извлекает имя пакета из пути (имя папки или имя архива без расширений)."""
    source = Path(source)
    name = source.name
    for suffix in (".tar.gz", ".tar.bz2", ".whl", ".zip", ".tgz", ".conda"):
        if name.endswith(suffix):
            name = name[: -len(suffix)]
            break
    else:
        name = source.stem
    return name
