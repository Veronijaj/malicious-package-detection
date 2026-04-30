"""
Расширение датасета: скачивание пакетов с PyPI и npm registry.

Читает списки имён из:
  downloader/legal_pip.txt      (один пакет на строку)
  downloader/malicious_pip.txt
  downloader/legal_npm.txt
  downloader/malicious_npm.txt

Скачивает каждый пакет, распаковывает в data/packages/<name>/
и добавляет запись в data/package_index.json.

Запуск:
  python src/preprocessing/expand_dataset.py
  python src/preprocessing/expand_dataset.py --only-pip
  python src/preprocessing/expand_dataset.py --only-npm
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

import requests

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

DOWNLOADER_DIR = PROJECT_ROOT / "downloader"
PACKAGES_DIR = PROJECT_ROOT / "data" / "packages"
INDEX_FILE = PROJECT_ROOT / "data" / "package_index.json"

LIST_FILES = {
    ("pip", "legal"):     DOWNLOADER_DIR / "legal_pip.txt",
    ("pip", "malicious"): DOWNLOADER_DIR / "malicious_pip.txt",
    ("npm", "legal"):     DOWNLOADER_DIR / "legal_npm.txt",
    ("npm", "malicious"): DOWNLOADER_DIR / "malicious_npm.txt",
}

PYPI_JSON = "https://pypi.org/pypi/{name}/json"
NPM_JSON  = "https://registry.npmjs.org/{name}"

SUPPORTED_EXTS = {
    ".js", ".ts", ".tsx", ".jsx", ".json", ".py", ".md", ".txt",
    ".cjs", ".mjs", ".c", ".cpp", ".h", ".hpp", ".sh", ".yml", ".yaml",
}


# ───────────────────────── скачивание ─────────────────────────

def _read_list(path: Path) -> list[str]:
    if not path.exists():
        return []
    names = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            names.append(line)
    return names


def _load_index() -> list[dict]:
    if INDEX_FILE.exists():
        return json.loads(INDEX_FILE.read_text(encoding="utf-8"))
    return []


def _save_index(index: list[dict]) -> None:
    INDEX_FILE.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")


def _download_pypi(name: str) -> Path | None:
    try:
        data = requests.get(PYPI_JSON.format(name=name), timeout=15).json()
        version = data["info"]["version"]
        releases = data["releases"].get(version, [])
        file_info = next((r for r in releases if r["packagetype"] == "sdist"), None)
        if file_info is None:
            file_info = next((r for r in releases if r["packagetype"] == "bdist_wheel"), None)
        if file_info is None:
            return None
        tmp = Path(tempfile.mkdtemp(prefix="dl_"))
        dest = tmp / file_info["filename"]
        with requests.get(file_info["url"], stream=True, timeout=60) as r:
            r.raise_for_status()
            with open(dest, "wb") as f:
                shutil.copyfileobj(r.raw, f)
        return dest
    except Exception as e:
        print(f"    ⚠ ошибка PyPI {name}: {e}")
        return None


def _download_npm(name: str) -> Path | None:
    try:
        data = requests.get(NPM_JSON.format(name=name), timeout=15).json()
        latest = data["dist-tags"]["latest"]
        release = data["versions"][latest]
        url = release["dist"]["tarball"]
        tmp = Path(tempfile.mkdtemp(prefix="dl_"))
        dest = tmp / url.rsplit("/", 1)[-1]
        with requests.get(url, stream=True, timeout=60) as r:
            r.raise_for_status()
            with open(dest, "wb") as f:
                shutil.copyfileobj(r.raw, f)
        return dest
    except Exception as e:
        print(f"    ⚠ ошибка npm {name}: {e}")
        return None


# ───────────────────────── распаковка ─────────────────────────

def _extract(archive: Path, out_dir: Path) -> bool:
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        name = archive.name.lower()
        if name.endswith((".tar.gz", ".tgz")):
            with tarfile.open(archive, "r:gz") as tf:
                tf.extractall(out_dir)
        elif name.endswith(".tar.bz2"):
            with tarfile.open(archive, "r:bz2") as tf:
                tf.extractall(out_dir)
        elif archive.suffix.lower() in {".zip", ".whl"}:
            with zipfile.ZipFile(archive, "r") as zf:
                zf.extractall(out_dir)
        else:
            return False
    except Exception as e:
        print(f"    ⚠ распаковка не удалась: {e}")
        return False

    # Если всё распаковалось в единственную папку — поднимаем её содержимое вверх.
    # Используем copytree+rmtree вместо move: безопасно при коллизии имён.
    try:
        entries = list(out_dir.iterdir())
        if len(entries) == 1 and entries[0].is_dir():
            inner = entries[0]
            for item in inner.iterdir():
                target = out_dir / item.name
                if target.exists():
                    # Коллизия — пропускаем этот элемент, оставляем как есть
                    continue
                if item.is_dir():
                    shutil.copytree(str(item), str(target), dirs_exist_ok=True)
                else:
                    shutil.copy2(str(item), str(target))
            shutil.rmtree(inner, ignore_errors=True)
    except Exception as e:
        print(f"    ⚠ flatten skipped: {e}")
    return True


def _collect_files(package_dir: Path, pkg_name: str) -> list[str]:
    files = []
    for fp in package_dir.rglob("*"):
        if fp.is_file() and fp.suffix.lower() in SUPPORTED_EXTS:
            files.append(f"./{pkg_name}/{fp.relative_to(package_dir).as_posix()}")
    return files


# ───────────────────────── основной цикл ─────────────────────────

def process_list(pkg_type: str, label: str, names: list[str], index: list[dict]) -> int:
    existing = {e["package"] for e in index}
    added = 0

    for i, name in enumerate(names, 1):
        if name in existing:
            continue

        print(f"  [{i}/{len(names)}] {pkg_type}/{label}: {name}")
        archive = _download_pypi(name) if pkg_type == "pip" else _download_npm(name)
        if archive is None:
            continue

        pkg_dir = PACKAGES_DIR / name
        if pkg_dir.exists():
            shutil.rmtree(pkg_dir, ignore_errors=True)

        ok = _extract(archive, pkg_dir)
        shutil.rmtree(archive.parent, ignore_errors=True)
        if not ok:
            continue

        files = _collect_files(pkg_dir, name)
        if not files:
            print(f"    ⊘ нет подходящих файлов — пропуск")
            shutil.rmtree(pkg_dir, ignore_errors=True)
            continue

        index.append({
            "package": name,
            "label": label,
            "type": pkg_type,
            "files": files,
            "file_count": len(files),
        })
        added += 1
        existing.add(name)

        # Сохраняем индекс каждые 20 пакетов (чтобы не потерять при сбое)
        if added % 20 == 0:
            _save_index(index)

    return added


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--only-pip", action="store_true")
    parser.add_argument("--only-npm", action="store_true")
    args = parser.parse_args()

    PACKAGES_DIR.mkdir(parents=True, exist_ok=True)
    index = _load_index()
    print(f"Текущий размер индекса: {len(index)}")

    total_added = 0
    for (pkg_type, label), list_path in LIST_FILES.items():
        if args.only_pip and pkg_type != "pip":
            continue
        if args.only_npm and pkg_type != "npm":
            continue

        names = _read_list(list_path)
        if not names:
            print(f"\n{pkg_type}/{label}: список пуст ({list_path.name})")
            continue

        print(f"\n{pkg_type}/{label}: {len(names)} пакетов из {list_path.name}")
        added = process_list(pkg_type, label, names, index)
        total_added += added
        print(f"  Добавлено: {added}")

    _save_index(index)
    print(f"\nГотово. Добавлено всего: {total_added}. Размер индекса: {len(index)}")


if __name__ == "__main__":
    main()
