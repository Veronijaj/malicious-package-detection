"""
SQLite база данных системы анализа вредоносных пакетов.

Таблицы:
  analysis_results   — результаты всех проведённых анализов
  malicious_patterns — база известных вредоносных шаблонов (имена, хеши, паттерны)

Файл БД: data/analysis.db
"""
from __future__ import annotations

import sqlite3
import hashlib
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Generator, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "analysis.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


@contextmanager
def transaction() -> Generator[sqlite3.Connection, None, None]:
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Создаёт таблицы если их нет. Безопасно вызывать при каждом старте."""
    with transaction() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS analysis_results (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id      TEXT    NOT NULL UNIQUE,
                package_name TEXT   NOT NULL,
                verdict     TEXT    NOT NULL,
                confidence  REAL    NOT NULL,
                prob_malicious REAL NOT NULL,
                prob_legal  REAL    NOT NULL,
                features_extracted INTEGER NOT NULL,
                analysis_time_sec  REAL    NOT NULL,
                error       TEXT,
                source      TEXT,
                created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS malicious_patterns (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                pattern_type TEXT   NOT NULL,
                value       TEXT    NOT NULL UNIQUE,
                description TEXT,
                severity    TEXT    NOT NULL DEFAULT 'high',
                source      TEXT,
                created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
            );

            CREATE INDEX IF NOT EXISTS idx_results_package
                ON analysis_results(package_name);
            CREATE INDEX IF NOT EXISTS idx_results_verdict
                ON analysis_results(verdict);
            CREATE INDEX IF NOT EXISTS idx_patterns_type
                ON malicious_patterns(pattern_type);
        """)


# ─────────────────────── analysis_results ────────────────────────────────

def save_result(
    job_id: str,
    package_name: str,
    verdict: str,
    confidence: float,
    prob_malicious: float,
    prob_legal: float,
    features_extracted: int,
    analysis_time_sec: float,
    error: Optional[str] = None,
    source: Optional[str] = None,
) -> None:
    with transaction() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO analysis_results
              (job_id, package_name, verdict, confidence, prob_malicious,
               prob_legal, features_extracted, analysis_time_sec, error, source)
            VALUES (?,?,?,?,?,?,?,?,?,?)
            """,
            (job_id, package_name, verdict, confidence, prob_malicious,
             prob_legal, features_extracted, analysis_time_sec, error, source),
        )


def get_result(job_id: str) -> Optional[dict]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM analysis_results WHERE job_id = ?", (job_id,)
        ).fetchone()
    return dict(row) if row else None


def list_results(limit: int = 50, verdict_filter: Optional[str] = None) -> list[dict]:
    sql = "SELECT * FROM analysis_results"
    params: list = []
    if verdict_filter:
        sql += " WHERE verdict = ?"
        params.append(verdict_filter)
    sql += " ORDER BY created_at DESC LIMIT ?"
    params.append(limit)
    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def count_results() -> dict:
    with get_connection() as conn:
        total = conn.execute("SELECT COUNT(*) FROM analysis_results").fetchone()[0]
        mal   = conn.execute(
            "SELECT COUNT(*) FROM analysis_results WHERE verdict='malicious'"
        ).fetchone()[0]
        legal = conn.execute(
            "SELECT COUNT(*) FROM analysis_results WHERE verdict='legal'"
        ).fetchone()[0]
    return {"total": total, "malicious": mal, "legal": legal}


# ─────────────────────── malicious_patterns ──────────────────────────────

def add_pattern(
    pattern_type: str,
    value: str,
    description: str = "",
    severity: str = "high",
    source: str = "",
) -> int:
    """
    Добавляет паттерн в базу.

    pattern_type: 'package_name' | 'file_hash' | 'code_pattern' | 'domain'
    value: само значение паттерна
    Возвращает id вставленной записи.
    """
    with transaction() as conn:
        cur = conn.execute(
            """
            INSERT OR IGNORE INTO malicious_patterns
              (pattern_type, value, description, severity, source)
            VALUES (?,?,?,?,?)
            """,
            (pattern_type, value, description, severity, source),
        )
        return cur.lastrowid


def is_known_malicious(package_name: str) -> bool:
    """Проверяет, есть ли имя пакета в базе известных вредоносных."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM malicious_patterns WHERE pattern_type='package_name' AND value=?",
            (package_name,),
        ).fetchone()
    return row is not None


def list_patterns(pattern_type: Optional[str] = None, limit: int = 200) -> list[dict]:
    sql = "SELECT * FROM malicious_patterns"
    params: list = []
    if pattern_type:
        sql += " WHERE pattern_type = ?"
        params.append(pattern_type)
    sql += " ORDER BY created_at DESC LIMIT ?"
    params.append(limit)
    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def seed_known_malicious(names: list[str], source: str = "dataset") -> int:
    """Заполняет таблицу известными вредоносными пакетами из датасета."""
    added = 0
    for name in names:
        rowid = add_pattern(
            pattern_type="package_name",
            value=name,
            description="Известный вредоносный пакет из обучающего датасета",
            severity="high",
            source=source,
        )
        if rowid:
            added += 1
    return added
