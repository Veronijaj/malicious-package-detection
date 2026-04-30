"""
REST API системы анализа вредоносных пакетов.

Эндпоинты анализа:
  POST /analyze/upload          — загрузить архив (.zip/.whl/.tar.gz)
  POST /analyze/pypi/{name}     — скачать пакет с PyPI и проанализировать
  POST /analyze/path            — указать путь к директории на сервере
  GET  /results                 — список результатов из БД
  GET  /results/{job_id}        — результат по ID

Эндпоинты базы паттернов:
  GET  /patterns                — список известных вредоносных паттернов
  POST /patterns                — добавить паттерн вручную

Служебные:
  GET  /stats                   — статистика БД
  GET  /health                  — проверка работоспособности
  GET  /                        — веб-интерфейс

Запуск:
  uvicorn src.api.main:app --reload --port 8000
"""
from __future__ import annotations

import shutil
import tempfile
import uuid
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

import sys
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from src.analysis.analyzer import MaliciousPackageAnalyzer, AnalysisResult
from src.api.schemas import AnalysisResponse, HealthResponse
from src.api.pypi_downloader import download_from_pypi
from src.api.npm_downloader import download_from_npm
from src.api.requirements_parser import parse_requirements
import src.database.db as db

app = FastAPI(
    title="Malicious Package Detector API",
    description="Анализ сторонних компонентов на вредоносность с помощью Random Forest",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_analyzer: Optional[MaliciousPackageAnalyzer] = None


@app.on_event("startup")
def startup() -> None:
    db.init_db()


def get_analyzer() -> MaliciousPackageAnalyzer:
    global _analyzer
    if _analyzer is None:
        _analyzer = MaliciousPackageAnalyzer()
    return _analyzer


def _save_to_db(result: AnalysisResult, job_id: str, source: str = "") -> None:
    db.save_result(
        job_id=job_id,
        package_name=result.package_name,
        verdict=result.verdict,
        confidence=result.confidence,
        prob_malicious=result.probability_malicious,
        prob_legal=result.probability_legal,
        features_extracted=result.features_extracted,
        analysis_time_sec=result.analysis_time_sec,
        error=result.error,
        source=source,
    )


def _result_to_response(result: AnalysisResult, job_id: str = "") -> AnalysisResponse:
    r = AnalysisResponse(**result.to_dict())
    if job_id:
        r.details["job_id"] = job_id
    return r


# ─────────────────────────── веб-интерфейс ────────────────────────────────

@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def web_ui():
    html_path = Path(__file__).parent / "static" / "index.html"
    return html_path.read_text(encoding="utf-8")


# ─────────────────────────── анализ ───────────────────────────────────────

@app.get("/health", response_model=HealthResponse, tags=["system"])
def health_check():
    """Проверка работоспособности сервиса."""
    try:
        get_analyzer()
        loaded = True
    except Exception:
        loaded = False
    return HealthResponse(status="ok" if loaded else "degraded", model_loaded=loaded)


@app.get("/stats", tags=["system"])
def get_stats():
    """Статистика: сколько анализов проведено, сколько паттернов в базе."""
    results_stats = db.count_results()
    patterns_count = len(db.list_patterns(limit=10_000))
    return {**results_stats, "known_patterns": patterns_count}


@app.post("/analyze/upload", response_model=AnalysisResponse, tags=["analysis"])
async def analyze_uploaded_package(file: UploadFile = File(...)):
    """Загрузить архив пакета (.zip, .whl, .tar.gz) и получить результат анализа."""
    filename = file.filename or "package"
    suffix = Path(filename).suffix.lower()
    if suffix not in {".zip", ".whl", ".gz", ".tgz"} and not filename.endswith(".tar.gz"):
        raise HTTPException(status_code=400,
                            detail="Разрешены форматы: .zip, .whl, .tar.gz")

    tmp_dir = tempfile.mkdtemp(prefix="upload_")
    tmp_path = Path(tmp_dir) / filename
    try:
        with open(tmp_path, "wb") as f:
            shutil.copyfileobj(file.file, f)
        result = get_analyzer().analyze(tmp_path)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    job_id = str(uuid.uuid4())
    _save_to_db(result, job_id, source="upload")
    return _result_to_response(result, job_id)


@app.post("/analyze/pypi/{package_name}", response_model=AnalysisResponse, tags=["analysis"])
def analyze_pypi_package(package_name: str):
    """Скачать пакет с PyPI по имени и проанализировать."""
    # Сначала проверяем по базе паттернов — быстрый ответ без скачивания
    if db.is_known_malicious(package_name):
        result = AnalysisResult(
            package_name=package_name,
            verdict="malicious",
            confidence=1.0,
            probability_malicious=1.0,
            probability_legal=0.0,
            analysis_time_sec=0.0,
            features_extracted=0,
            details={"source": "known_malicious_db"},
        )
        job_id = str(uuid.uuid4())
        _save_to_db(result, job_id, source="pypi_db_hit")
        return _result_to_response(result, job_id)

    tmp_dir: Optional[Path] = None
    try:
        archive_path, version = download_from_pypi(package_name)
        tmp_dir = archive_path.parent
        result = get_analyzer().analyze(archive_path)
        result.details["pypi_version"] = version
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Ошибка загрузки с PyPI: {e}")
    finally:
        if tmp_dir and tmp_dir.exists():
            shutil.rmtree(tmp_dir, ignore_errors=True)

    job_id = str(uuid.uuid4())
    _save_to_db(result, job_id, source="pypi")
    return _result_to_response(result, job_id)


@app.post("/analyze/npm/{package_name}", response_model=AnalysisResponse, tags=["analysis"])
def analyze_npm_package(package_name: str):
    """Скачать npm-пакет и проанализировать."""
    if db.is_known_malicious(package_name):
        result = AnalysisResult(
            package_name=package_name, verdict="malicious",
            confidence=1.0, probability_malicious=1.0, probability_legal=0.0,
            analysis_time_sec=0.0, features_extracted=0,
            details={"source": "known_malicious_db", "ecosystem": "npm"},
        )
        job_id = str(uuid.uuid4())
        _save_to_db(result, job_id, source="npm_db_hit")
        return _result_to_response(result, job_id)

    tmp_dir: Optional[Path] = None
    try:
        archive_path, version = download_from_npm(package_name)
        tmp_dir = archive_path.parent
        result = get_analyzer().analyze(archive_path)
        result.package_name = package_name
        result.details["npm_version"] = version
        result.details["ecosystem"] = "npm"
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Ошибка загрузки с npm: {e}")
    finally:
        if tmp_dir and tmp_dir.exists():
            shutil.rmtree(tmp_dir, ignore_errors=True)

    job_id = str(uuid.uuid4())
    _save_to_db(result, job_id, source="npm")
    return _result_to_response(result, job_id)


@app.post("/analyze/path", response_model=AnalysisResponse, tags=["analysis"])
def analyze_package_by_path(
    package_path: str = Query(..., description="Путь к директории пакета на сервере")
):
    """Запустить анализ пакета по пути к директории на сервере."""
    path = Path(package_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Путь не найден: {package_path}")

    result = get_analyzer().analyze(path)
    job_id = str(uuid.uuid4())
    _save_to_db(result, job_id, source="path")
    return _result_to_response(result, job_id)


@app.get("/results/{job_id}", response_model=AnalysisResponse, tags=["analysis"])
def get_result(job_id: str):
    """Получить результат анализа по ID задачи."""
    row = db.get_result(job_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"Результат не найден: {job_id}")
    return AnalysisResponse(
        package_name=row["package_name"],
        verdict=row["verdict"],
        confidence=row["confidence"],
        probability_malicious=row["prob_malicious"],
        probability_legal=row["prob_legal"],
        analysis_time_sec=row["analysis_time_sec"],
        features_extracted=row["features_extracted"],
        error=row["error"],
        details={"job_id": job_id, "created_at": row["created_at"], "source": row["source"]},
    )


@app.get("/results", tags=["analysis"])
def list_results(
    limit: int = Query(50, ge=1, le=500),
    verdict: Optional[str] = Query(None, description="Фильтр: malicious | legal"),
):
    """Список результатов анализа из базы данных."""
    rows = db.list_results(limit=limit, verdict_filter=verdict)
    return {"total": db.count_results()["total"], "results": rows}


# ─────────────────────────── паттерны ─────────────────────────────────────

class PatternIn(BaseModel):
    pattern_type: str
    value: str
    description: str = ""
    severity: str = "high"
    source: str = ""


@app.post("/analyze/requirements", tags=["analysis"])
async def analyze_requirements_file(file: UploadFile = File(...)):
    """
    Загрузить requirements.txt и проанализировать все пакеты из него.
    Возвращает сводный отчёт: список результатов + статистику.
    """
    content = (await file.read()).decode("utf-8", errors="ignore")
    package_names = parse_requirements(content)

    if not package_names:
        raise HTTPException(status_code=400, detail="Не найдено пакетов в файле")
    if len(package_names) > 200:
        raise HTTPException(status_code=400,
                            detail=f"Слишком много пакетов ({len(package_names)}), максимум 200")

    results = []
    errors = []

    for name in package_names:
        # Быстрая проверка по базе паттернов
        if db.is_known_malicious(name):
            r = AnalysisResult(
                package_name=name, verdict="malicious",
                confidence=1.0, probability_malicious=1.0, probability_legal=0.0,
                analysis_time_sec=0.0, features_extracted=0,
                details={"source": "known_malicious_db"},
            )
            job_id = str(uuid.uuid4())
            _save_to_db(r, job_id, source="requirements_db_hit")
            results.append(_result_to_response(r, job_id).model_dump())
            continue

        tmp_dir = None
        try:
            archive_path, version = download_from_pypi(name)
            tmp_dir = archive_path.parent
            r = get_analyzer().analyze(archive_path)
            r.details["pypi_version"] = version
        except ValueError as e:
            # 404 или удалён с PyPI — само по себе сильный сигнал о вредоносности
            msg = str(e)
            if "не найден" in msg or "удалён" in msg:
                r = AnalysisResult(
                    package_name=name, verdict="malicious",
                    confidence=0.95, probability_malicious=0.95, probability_legal=0.05,
                    analysis_time_sec=0.0, features_extracted=0,
                    details={"source": "removed_from_pypi",
                             "reason": "Пакет удалён администрацией PyPI"},
                )
                job_id = str(uuid.uuid4())
                _save_to_db(r, job_id, source="requirements_removed")
                results.append(_result_to_response(r, job_id).model_dump())
            else:
                errors.append({"package": name, "error": msg})
            continue
        except Exception as e:
            errors.append({"package": name, "error": str(e)})
            continue
        finally:
            if tmp_dir and Path(tmp_dir).exists():
                shutil.rmtree(tmp_dir, ignore_errors=True)

        job_id = str(uuid.uuid4())
        _save_to_db(r, job_id, source="requirements")
        results.append(_result_to_response(r, job_id).model_dump())

    malicious = [r for r in results if r["verdict"] == "malicious"]
    return {
        "total_packages": len(package_names),
        "analyzed": len(results),
        "malicious_count": len(malicious),
        "legal_count": len(results) - len(malicious),
        "errors_count": len(errors),
        "malicious_packages": [r["package_name"] for r in malicious],
        "results": results,
        "errors": errors,
    }


@app.post("/analyze/github", response_model=AnalysisResponse, tags=["analysis"])
def analyze_github_repo(
    url: str = Query(..., description="URL репозитория GitHub, например: https://github.com/user/repo")
):
    """
    Скачать репозиторий с GitHub как zip-архив и проанализировать.
    Поддерживаются ссылки вида: https://github.com/user/repo
    или https://github.com/user/repo/tree/branch
    """
    import re as _re
    import requests as _req

    m = _re.match(r"https://github\.com/([^/]+)/([^/\s]+)(?:/tree/([^/\s]+))?", url.strip())
    if not m:
        raise HTTPException(status_code=400,
                            detail="Неверный формат URL. Ожидается: https://github.com/user/repo")

    owner, repo, branch = m.group(1), m.group(2).rstrip(".git"), m.group(3) or "main"
    zip_url = f"https://github.com/{owner}/{repo}/archive/refs/heads/{branch}.zip"

    tmp_dir = tempfile.mkdtemp(prefix="github_")
    zip_path = Path(tmp_dir) / f"{repo}.zip"
    try:
        resp = _req.get(zip_url, stream=True, timeout=60)
        if resp.status_code == 404:
            # Попробуем ветку master
            zip_url = f"https://github.com/{owner}/{repo}/archive/refs/heads/master.zip"
            resp = _req.get(zip_url, stream=True, timeout=60)
        if resp.status_code != 200:
            raise HTTPException(status_code=404,
                                detail=f"Репозиторий не найден: {owner}/{repo}")
        with open(zip_path, "wb") as f:
            shutil.copyfileobj(resp.raw, f)

        result = get_analyzer().analyze(zip_path)
        result.package_name = f"{owner}/{repo}"
        result.details["github_url"] = url
        result.details["branch"] = branch
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Ошибка загрузки репозитория: {e}")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    job_id = str(uuid.uuid4())
    _save_to_db(result, job_id, source="github")
    return _result_to_response(result, job_id)


@app.get("/patterns", tags=["patterns"])
def list_patterns(
    pattern_type: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=1000),
):
    """Список известных вредоносных паттернов из базы."""
    return db.list_patterns(pattern_type=pattern_type, limit=limit)


@app.post("/patterns", tags=["patterns"], status_code=201)
def add_pattern(body: PatternIn):
    """Добавить новый вредоносный паттерн в базу вручную."""
    allowed_types = {"package_name", "file_hash", "code_pattern", "domain"}
    if body.pattern_type not in allowed_types:
        raise HTTPException(status_code=400,
                            detail=f"pattern_type должен быть одним из: {allowed_types}")
    rowid = db.add_pattern(
        pattern_type=body.pattern_type,
        value=body.value,
        description=body.description,
        severity=body.severity,
        source=body.source,
    )
    return {"id": rowid, "status": "created"}
