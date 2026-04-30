# Архитектура системы анализа вредоносных сторонних компонентов

## Структурная схема

```mermaid
flowchart TD
    subgraph INPUT["Входные данные"]
        A1["Архив пакета\n(.zip / .whl / .tar.gz)"]
        A2["Директория пакета"]
        A3["API-запрос\n(HTTP)"]
    end

    subgraph MOD1["Модуль 1: Загрузка (Ingestion)"]
        B["PackageLoader\nsrc/analysis/package_loader.py"]
    end

    subgraph MOD2["Модуль 2: Извлечение признаков (Feature Extraction)"]
        C1["TextCleaner\nочистка кода, деобфускация"]
        C2["FeatureExtractor\nTF-IDF (1024 признака)\n+ StandardScaler"]
    end

    subgraph MOD3["Модуль 3: ML-движок (ML Engine)"]
        D1["Random Forest\n(300 деревьев, max_depth=20)"]
        D2["DBSCAN\n(кластеризация аномалий)"]
    end

    subgraph MOD4["Модуль 4: Базовые методы (Baseline Engine)"]
        E1["Bandit\nстатический анализатор Python"]
        E2["Эвристический сканер\nпаттерн-матчинг"]
        E3["OSV\nбаза CVE-уязвимостей"]
    end

    subgraph MOD5["Модуль 5: Интерфейс (Interface Layer)"]
        F1["REST API\nFastAPI — 4 эндпоинта"]
        F2["CLI\nкомандная строка"]
    end

    subgraph OUTPUT["Результат"]
        G["AnalysisResult\nвердикт + уверенность\n+ время анализа"]
    end

    subgraph EXP["Модуль 6: Эксперимент"]
        H["compare_methods.py\nсравнение метрик\nCSV + PNG"]
    end

    A1 & A2 & A3 --> B
    B --> C1 --> C2
    C2 --> D1 & D2
    D1 --> G
    G --> F1 & F2
    C2 --> MOD4
    MOD4 --> EXP
    D1 --> EXP
```

---

## Описание модулей

### Модуль 1 — Загрузка пакетов (Ingestion)
**Файл:** `src/analysis/package_loader.py`

Принимает пакет в любом формате: директория, `.zip`, `.whl`, `.tar.gz`.
Архивы автоматически распаковываются во временную директорию и удаляются после анализа.
Возвращает `Path` к директории с содержимым пакета.

### Модуль 2 — Извлечение признаков (Feature Extraction)
**Файлы:** `src/preprocessing/text_cleaner.py`, `src/preprocessing/feature_extractor.py`

Выполняет предобработку исходного кода пакета:
- Удаление комментариев, нормализация пробелов, приведение к нижнему регистру
- Деобфускация `eval(atob(...))` паттернов
- Токенизация кода (биграммы + юниграммы)
- TF-IDF векторизация (1 024 признака)
- Масштабирование признаков (StandardScaler)

Класс `FeatureExtractor` сохраняет обученный векторайзер и скейлер в `models/` и
загружает их при инференсе — это гарантирует совместимость пространства признаков
при обучении и анализе новых пакетов.

### Модуль 3 — ML-движок (ML Engine)
**Файлы:** `models/random_forest.pkl`, `src/training/train_pipeline.py`

Основной классификатор — **Random Forest** с параметрами, подобранными на этапе 3:
- `n_estimators=300`, `max_depth=20`, `class_weight=balanced`
- Метрики на тестовой выборке: Accuracy=0.968, F1=0.968, ROC-AUC=0.996

Вспомогательный метод — **DBSCAN** (`src/training/train_dbscan.py`):
используется для кластеризации и выявления аномальных пакетов,
не попадающих ни в один кластер (noise-точки).

### Модуль 4 — Базовые методы (Baseline Engine)
**Файлы:** `src/baselines/`

Три традиционных метода для экспериментального сравнения:

| Метод | Файл | Принцип |
|-------|------|---------|
| Bandit | `bandit_scanner.py` | Статический анализ кода по правилам безопасности |
| Эвристика | `heuristic_scanner.py` | Поиск подозрительных паттернов (eval, subprocess, exfiltration) |
| OSV | `osv_checker.py` | Проверка имени пакета по базе CVE-уязвимостей |

### Модуль 5 — Интерфейс (Interface Layer)
**Файлы:** `src/api/main.py`, `src/cli/main.py`

**REST API** (FastAPI, порт 8000):

| Метод | Эндпоинт | Описание |
|-------|----------|---------|
| `POST` | `/analyze/upload` | Загрузить архив пакета и получить результат |
| `POST` | `/analyze/path` | Указать путь к директории пакета на сервере |
| `GET`  | `/results/{job_id}` | Получить сохранённый результат по ID |
| `GET`  | `/health` | Проверка работоспособности сервиса |

**CLI** (`python -m src.cli.main`):
- `analyze <path>` — анализ одного пакета
- `compare <path>` — сравнение всеми методами
- `serve` — запуск API-сервера

### Модуль 6 — Эксперимент (Experiment Runner)
**Файл:** `experiments/compare_methods.py`

Скрипт сравнивает все методы на стратифицированной выборке из 200+ пакетов.
Вычисляет Precision, Recall, F1-score, FPR, FNR, ROC-AUC и среднее время анализа.
Сохраняет результаты в `experiments/results/` в форматах CSV, JSON и PNG.

---

## Структура проекта

```
NIR/
├── data/
│   ├── packages/          # 3 255 пакетов (npm + PyPI)
│   ├── package_index.json # индекс с метками (legal/malicious)
│   ├── features.npy       # кэш TF-IDF матрицы
│   └── labels.csv
├── models/
│   ├── tfidf_vectorizer.pkl
│   ├── scaler.pkl
│   ├── random_forest.pkl  # F1=0.968, ROC-AUC=0.996
│   ├── label_encoder.pkl
│   └── model_info.json
├── src/
│   ├── preprocessing/     # Модуль 2
│   ├── training/          # Обучение моделей
│   ├── analysis/          # Модули 1 + 3
│   ├── baselines/         # Модуль 4
│   ├── api/               # Модуль 5 (REST)
│   └── cli/               # Модуль 5 (CLI)
├── experiments/           # Модуль 6
└── docs/
```
