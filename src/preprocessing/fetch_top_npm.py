"""
Автоматическое заполнение legal_npm.txt топовыми популярными npm-пакетами.

Использует публичный search API npm registry. Чтобы получить разнообразие,
запускается несколько поисков по распространённым ключевым словам, результаты
сортируются по комбинации качество+популярность+поддержка.

Запуск:
  python src/preprocessing/fetch_top_npm.py
  python src/preprocessing/fetch_top_npm.py --target 2000
"""
from __future__ import annotations

import argparse
from pathlib import Path

import requests

PROJECT_ROOT = Path(__file__).resolve().parents[2]
LEGAL_NPM_FILE = PROJECT_ROOT / "downloader" / "legal_npm.txt"

# npm registry search endpoint, возвращает до 250 результатов за запрос
NPM_SEARCH_URL = "https://registry.npmjs.org/-/v1/search"

# Запросы для получения разнообразных популярных пакетов.
# По каждому берутся топ-250 по популярности — итого получается широкий охват.
QUERIES = [
    "keywords:react", "keywords:vue", "keywords:angular", "keywords:svelte",
    "keywords:framework", "keywords:library", "keywords:utils",
    "keywords:cli", "keywords:test", "keywords:testing", "keywords:build",
    "keywords:webpack", "keywords:vite", "keywords:rollup",
    "keywords:typescript", "keywords:javascript", "keywords:node",
    "keywords:server", "keywords:client", "keywords:middleware",
    "keywords:plugin", "keywords:parser", "keywords:logger",
    "keywords:validation", "keywords:cache", "keywords:queue",
    "keywords:graphql", "keywords:rest", "keywords:http", "keywords:websocket",
    "keywords:database", "keywords:orm", "keywords:sql", "keywords:mongodb",
    "keywords:crypto", "keywords:security", "keywords:auth", "keywords:jwt",
    "keywords:ui", "keywords:component", "keywords:css", "keywords:styled",
    "keywords:animation", "keywords:chart", "keywords:graph",
    "keywords:state", "keywords:redux", "keywords:store",
    "keywords:i18n", "keywords:date", "keywords:time",
    "keywords:math", "keywords:crypto", "keywords:hash",
    "keywords:format", "keywords:text", "keywords:string", "keywords:array",
    "keywords:object", "keywords:json", "keywords:xml", "keywords:yaml",
    "keywords:image", "keywords:video", "keywords:audio", "keywords:file",
    "keywords:stream", "keywords:buffer", "keywords:promise",
    "keywords:async", "keywords:events", "keywords:rxjs",
    "keywords:nextjs", "keywords:nuxt", "keywords:gatsby",
    "keywords:express", "keywords:fastify", "keywords:koa",
    "keywords:aws", "keywords:azure", "keywords:gcp", "keywords:cloud",
    "keywords:docker", "keywords:kubernetes",
    "keywords:lint", "keywords:eslint", "keywords:prettier",
    "keywords:email", "keywords:notification", "keywords:push",
    "keywords:markdown", "keywords:template", "keywords:engine",
    "keywords:pdf", "keywords:excel", "keywords:csv",
    "keywords:game", "keywords:canvas", "keywords:webgl",
]


def fetch_query(q: str, size: int = 250) -> list[str]:
    """Возвращает имена пакетов по одному поисковому запросу."""
    try:
        r = requests.get(
            NPM_SEARCH_URL,
            params={"text": q, "size": size, "popularity": 1.0, "quality": 1.0},
            timeout=20,
        )
        r.raise_for_status()
        data = r.json()
        return [obj["package"]["name"] for obj in data.get("objects", [])]
    except Exception as e:
        print(f"  ⚠ {q}: {e}")
        return []


def read_existing() -> set[str]:
    if not LEGAL_NPM_FILE.exists():
        return set()
    return {
        line.strip()
        for line in LEGAL_NPM_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }


def write_merged(existing: list[str], new_names: set[str]) -> int:
    existing_set = set(existing)
    added = sorted(n for n in new_names if n not in existing_set)
    merged = existing + added
    LEGAL_NPM_FILE.write_text("\n".join(merged) + "\n", encoding="utf-8")
    return len(added)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=int, default=2000,
                        help="Остановиться когда набрано столько уникальных имён")
    args = parser.parse_args()

    print(f"Получение топ-популярных npm-пакетов из registry.npmjs.org...")
    print(f"Целевое количество новых: {args.target}\n")

    existing = read_existing()
    print(f"Уже в списке: {len(existing)}")

    collected: set[str] = set()
    for i, q in enumerate(QUERIES, 1):
        if len(collected) >= args.target:
            break
        names = fetch_query(q)
        new = [n for n in names if n not in existing and n not in collected]
        collected.update(new)
        print(f"  [{i}/{len(QUERIES)}] {q}: +{len(new)} (всего новых: {len(collected)})")

    print(f"\nНовых уникальных пакетов: {len(collected)}")
    added = write_merged(list(existing), collected)
    total = len(existing) + added
    print(f"Добавлено в legal_npm.txt: {added}")
    print(f"Итого в legal_npm.txt: {total}")
    print(f"\nТеперь: python src/preprocessing/expand_dataset.py --only-npm")


if __name__ == "__main__":
    main()
