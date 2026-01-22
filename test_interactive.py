# test_interactive.py
"""
Интерактивная система для тестирования модели на реальных пакетах
"""
import numpy as np
import pandas as pd
from pathlib import Path
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.ensemble import RandomForestClassifier
import pickle
import os

print("=" * 70)
print("🧪 ИНТЕРАКТИВНОЕ ТЕСТИРОВАНИЕ МОДЕЛИ")
print("=" * 70)

# Загрузка модели и предпроцессоров
print("\n📚 Загрузка модели...")

X = np.load("X.npy")
y_true = pd.read_csv("y_true.csv")["label"].values

le = LabelEncoder()
y = le.fit_transform(y_true)

scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

from sklearn.model_selection import train_test_split
X_train, X_test, y_train, y_test = train_test_split(
    X_scaled, y, test_size=0.2, random_state=42, stratify=y
)

model = RandomForestClassifier(
    n_estimators=200, max_depth=15, class_weight='balanced', random_state=42
)
model.fit(X_train, y_train)

print("✓ Модель загружена")
print(f"✓ Классы: {le.classes_}")

# ===== Интерактивный режим =====
def test_random_samples(n=5):
    """Тестирует N случайных образцов из тестового набора"""
    print(f"\n🎲 Случайное тестирование ({n} образцов):")
    indices = np.random.choice(len(y_test), n, replace=False)
    
    for i, idx in enumerate(indices, 1):
        true_label = le.classes_[y_test[idx]]
        pred_label = le.classes_[y_pred[idx]]
        confidence = y_pred_proba[idx].max()
        
        is_correct = "✓ ВЕРНО" if true_label == pred_label else "✗ ОШИБКА"
        print(f"{i}. {is_correct}")
        print(f"   Истина:      {true_label}")
        print(f"   Предсказание: {pred_label}")
        print(f"   Уверенность: {confidence:.1%}")
        print()

def test_by_type(label_type):
    """Тестирует образцы определённого типа"""
    print(f"\n🔍 Тестирование для класса '{label_type}':")
    
    mask = y_test == le.transform([label_type])[0]
    indices = np.where(mask)[0]
    
    print(f"   Всего образцов: {len(indices)}")
    
    correct = np.sum(y_pred[indices] == y_test[indices])
    incorrect = len(indices) - correct
    
    print(f"   Правильно: {correct}/{len(indices)} ({100*correct/len(indices):.1f}%)")
    print(f"   Ошибок: {incorrect}/{len(indices)}")
    
    if incorrect > 0:
        error_indices = np.where((y_pred[indices] != y_test[indices]))[0]
        print(f"\n   Примеры ошибок:")
        for j, err_idx in enumerate(error_indices[:5], 1):
            actual_idx = indices[err_idx]
            print(f"      {j}. Предсказано: {le.classes_[y_pred[actual_idx]]} "
                  f"({y_pred_proba[actual_idx].max():.1%})")

# Выполняем
y_pred = model.predict(X_test)
y_pred_proba = model.predict_proba(X_test)

print("\n" + "=" * 70)
test_random_samples(5)
print("\n" + "=" * 70)

for label in le.classes_:
    test_by_type(label)

print("\n" + "=" * 70)
print("✅ ИНТЕРАКТИВНОЕ ТЕСТИРОВАНИЕ ЗАВЕРШЕНО")
print("=" * 70)