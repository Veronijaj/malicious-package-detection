import os
import json
import numpy as np
import pandas as pd
import re
import base64
from tqdm import tqdm
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import StandardScaler

# === Настройки ===
PACKAGES_DIR = "./pythonProject"
json_path = "malware.json"
base_path = "."
max_features = 10

def deobfuscate_eval_atob(text: str) -> str:
    pattern = re.compile(r'eval\s*\(\s*atob\s*\(\s*[\'"]([^\'"]+)[\'"]\s*\)\s*\)')

    def replace_func(match):
        encoded = match.group(1)
        try:
            decoded = base64.b64decode(encoded).decode('utf-8', errors='ignore')
            return decoded
        except Exception as e:
            return f"/* деобфускация не удалась: {e} */"

    return pattern.sub(replace_func, text)

# === Определение языка по расширению файла ===
def detect_language(file_path):
    if file_path.endswith((".py",)):
        return "python"
    elif file_path.endswith((".js", ".jsx", ".ts", ".tsx", ".cjs", ".mjs")):
        return "javascript"
    elif file_path.endswith(".json"):
        return "json"
    elif file_path.endswith((".md", ".txt")):
        return "text"
    else:
        return None

def normalize_file_path(file_path):
    """Нормализует путь: удаляет pythonProject если есть"""
    # Приводим к унифицированному формату
    file_path = file_path.lstrip("./")
    
    # Удаляем pythonProject/ из начала если есть
    if file_path.startswith("pythonProject/"):
        file_path = file_path.replace("pythonProject/", "", 1)
    
    return file_path

def clean_code(text: str) -> str:
    # Удаление однострочных комментариев
    text = re.sub(r'//.*', '', text)  # JavaScript
    text = re.sub(r'#.*', '', text)   # Python

    # Удаление многострочных комментариев
    text = re.sub(r'/\*.*?\*/', '', text, flags=re.DOTALL)

    text = deobfuscate_eval_atob(text)

    # Замена табуляций и возвратов каретки на пробел
    text = text.replace('\t', ' ')
    text = text.replace('\r', '')

    # Удаление лишних пробелов
    text = re.sub(r' {2,}', ' ', text)

    # Удаление пробелов перед и после скобок и запятых
    text = re.sub(r'\s*([\(\)\{\}\[\],;])\s*', r'\1', text)

    # Удаление пустых строк и обрезка пробелов
    lines = text.splitlines()
    cleaned_lines = [line.strip() for line in lines if line.strip() != '']

    cleaned_text = '\n'.join(cleaned_lines)

    # Приведение к нижнему регистру
    cleaned_text = cleaned_text.lower()

    return cleaned_text 

# === Извлечение токенов (упрощенный вариант) ===
def extract_tokens(code, lang_name):
    """
    Извлекает токены из кода
    """
    import re
    
    # Удаляем строки в кавычках
    code = re.sub(r'"[^"]*"', '""', code)
    code = re.sub(r"'[^']*'", "''", code)
    code = re.sub(r'`[^`]*`', '``', code)
    
    # Разделяем на токены: буквы, цифры, подчеркивание
    tokens = re.findall(r'\b\w+\b', code)
    
    # Фильтруем очень короткие токены
    tokens = [t for t in tokens if len(t) > 1]
    
    return tokens if tokens else []


# === Чтение JSON и сбор токенов по пакетам ===
texts = []
labels = []
empty_packages = 0
processed_files = 0

with open(json_path, "r", encoding="utf-8") as f:
    entries = json.load(f)

print(f"Current working directory: {os.getcwd()}")
print(f"Загружено пакетов из JSON: {len(entries)}")

# === Добавьте ЭТО ПЕРЕД основным циклом обработки ===

# Диагностика: смотрим первые пакеты
print("\n🔍 ДИАГНОСТИКА (первые 5 пакетов):")
for idx in range(min(5, len(entries))):
    entry = entries[idx]
    pkg_name = entry.get("package", "unknown")
    files = entry.get("files", [])
    print(f"\n  Пакет {idx+1}: {pkg_name}")
    print(f"    Всего файлов в JSON: {len(files)}")
    if files:
        for i, fp in enumerate(files[:3]):
            test_path = os.path.join(PACKAGES_DIR, fp.lstrip("./"))
            exists = "✓" if os.path.exists(test_path) else "✗"
            print(f"      {exists} {fp[:70]}")
        if len(files) > 3:
            print(f"      ... и ещё {len(files) - 3} файлов")

for idx, entry in enumerate(tqdm(entries, desc="Обработка пакетов")):
    package_tokens = []
    package_name = entry.get("package", "unknown")
    found_files_count = 0

    for file_path in entry.get("files", []):
        # Удаляем "./" если есть
        file_path = normalize_file_path(file_path)
        # Путь к файлу в папке pythonProject
        full_path = os.path.join(PACKAGES_DIR, file_path)

        if os.path.exists(full_path):
            found_files_count += 1
            lang = detect_language(file_path)
            if lang is None:
                continue

            try:
                with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                    code = f.read()
                    cleaned_code = clean_code(code)
                    tokens = extract_tokens(cleaned_code, lang)
                    package_tokens.extend(tokens)
                    processed_files += 1
            except Exception as e:
                print(f"Ошибка обработки {full_path}: {e}")
                continue
        else:
            # Показываем первые 3 ошибки
            if idx < 3:
                print(f"NOT FOUND: {full_path}")

    if package_tokens:
        texts.append(" ".join(package_tokens))
        labels.append(entry.get("label", "unknown"))
    else:
        empty_packages += 1

print(f"\n📊 Статистика до удаления дубликатов:")
print(f"  ✅ Обработано пакетов: {len(texts)}")
print(f"  ✅ Обработано файлов: {processed_files}")
print(f"  ⚠️  Пакеты без файлов: {empty_packages}")

# Проверка перед дальнейшей обработкой
if len(texts) == 0:
    print("❌ ОШИБКА: Нет обработанных пакетов! Проверьте malware.json и пути к файлам")
    exit(1)

# === Удаление дубликатов ===
# === Удаление дубликатов ===
print(f"\n🔍 Удаление дубликатов...")
print(f"   До: {len(texts)} пакетов")

# Преобразуем в DataFrame для удаления дубликатов
df = pd.DataFrame({
    'text': texts,
    'label': labels
})

# Удаляем точные дубликаты по тексту
df = df.drop_duplicates(subset=['text'], keep='first')

texts = df['text'].tolist()
labels = df['label'].tolist()

print(f"   После: {len(texts)} пакетов (удалено {len(labels) - len(texts)})")
print(f"   Распределение: {dict(df['label'].value_counts())}")

# === Векторизация токенов TF-IDF ===
print("\n🔄 Векторизация...")
vectorizer = TfidfVectorizer(
    max_features=max_features, 
    ngram_range=(1, 2), 
    min_df=2,      # убери редкие токены
    max_df=0.95    # убери очень частые
)
X = vectorizer.fit_transform(texts).toarray()

print(f"📈 Матрица признаков: {X.shape}")

# === Масштабирование признаков ===
scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

# === Сохранение обработанных данных ===
np.save("X.npy", X_scaled)
pd.DataFrame({"label": labels}).to_csv("y_true.csv", index=False)

print("✅ Обработка завершена! Удалены все дубликаты на уровне признаков.")