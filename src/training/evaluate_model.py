# evaluate_model.py
import numpy as np
import pandas as pd
import json
import os
from pathlib import Path
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import classification_report, confusion_matrix, roc_auc_score
from sklearn.metrics import precision_recall_curve, auc
import matplotlib.pyplot as plt
import seaborn as sns
from tqdm import tqdm

print("=" * 70)
print("🎯 ОЦЕНКА МОДЕЛИ ДЛЯ ДЕТЕКТИРОВАНИЯ ВРЕДОНОСНЫХ ПАКЕТОВ")
print("=" * 70)

# ===== ШАГИ 1-2: Загрузка и препроцессинг =====
print("\n📚 ШАГ 1: Загрузка данных обучения...")
X = np.load("X.npy")
y_true = pd.read_csv("y_true.csv")["label"].values

le = LabelEncoder()
y = le.fit_transform(y_true)

scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

print(f"✓ Загружено: {X.shape[0]} образцов, {X.shape[1]} признаков")
print(f"✓ Классы: {le.classes_}")
print(f"✓ Распределение: {dict(zip(le.classes_, np.bincount(y)))}")

# ===== ШАГ 3: Обучение финальной модели =====
print("\n🧠 ШАГ 2: Обучение финальной модели...")

from sklearn.model_selection import train_test_split

X_train, X_test, y_train, y_test = train_test_split(
    X_scaled, y, test_size=0.2, random_state=42, stratify=y
)

# Лучшие параметры из предыдущего анализа
best_model = RandomForestClassifier(
    n_estimators=200,
    max_depth=15,
    class_weight='balanced',
    random_state=42,
    n_jobs=-1
)

best_model.fit(X_train, y_train)
print(f"✓ Модель обучена на {X_train.shape[0]} образцах")

# ===== ШАГ 4: Оценка на тестовом наборе =====
print("\n📊 ШАГ 3: Оценка качества модели...")
y_pred = best_model.predict(X_test)
y_pred_proba = best_model.predict_proba(X_test)

print("\n📋 ОТЧЁТ ПО КЛАССИФИКАЦИИ:")
print(classification_report(y_test, y_pred, target_names=le.classes_))

# Матрица ошибок
cm = confusion_matrix(y_test, y_pred)
print("\n🔲 Матрица ошибок:")
print(f"   TN={cm[0,0]:3d}  FP={cm[0,1]:3d}  (легальные пакеты)")
print(f"   FN={cm[1,0]:3d}  TP={cm[1,1]:3d}  (вредоносные пакеты)")

# ROC-AUC
if len(le.classes_) == 2:
    roc_auc = roc_auc_score(y_test, y_pred_proba[:, 1])
    print(f"\n🎯 ROC-AUC Score: {roc_auc:.4f}")

# ===== ШАГ 5: Статистика ошибок =====
print("\n❌ СТАТИСТИКА ОШИБОК:")
errors_idx = np.where(y_pred != y_test)[0]
accuracy = 1 - len(errors_idx) / len(y_test)
print(f"   Accuracy: {accuracy:.1%}")
print(f"   Ошибок: {len(errors_idx)}/{len(y_test)}")

if len(errors_idx) > 0:
    print(f"\n   Примеры ошибок (первые 10):")
    for i, idx in enumerate(errors_idx[:10], 1):
        true_label = le.classes_[y_test[idx]]
        pred_label = le.classes_[y_pred[idx]]
        confidence = y_pred_proba[idx].max()
        print(f"      {i}. Истина: {true_label:10s} → Предсказание: {pred_label:10s} (уверенность: {confidence:.1%})")

# ===== ШАГ 6: Важность признаков =====
print("\n🎯 ТОП-20 ВАЖНЫХ ПРИЗНАКОВ:")
importances = best_model.feature_importances_
indices = np.argsort(importances)[-20:][::-1]
for rank, idx in enumerate(indices, 1):
    print(f"   {rank:2d}. Feature {idx:4d}: {importances[idx]:.5f}")

# ===== ШАГ 7: Визуализация =====
print("\n📈 Создание графиков...")

fig, axes = plt.subplots(2, 2, figsize=(14, 10))
fig.suptitle('📊 Оценка модели детектирования вредоносных пакетов', fontsize=14, fontweight='bold')

# График 1: Матрица ошибок
ax = axes[0, 0]
sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', 
            xticklabels=le.classes_, yticklabels=le.classes_, ax=ax)
ax.set_title('Матрица ошибок')
ax.set_ylabel('Истинный класс')
ax.set_xlabel('Предсказанный класс')

# График 2: Важность признаков (топ-10)
ax = axes[0, 1]
top_indices = np.argsort(importances)[-10:][::-1]
top_importances = importances[top_indices]
ax.barh(range(len(top_indices)), top_importances, color='steelblue')
ax.set_yticks(range(len(top_indices)))
ax.set_yticklabels([f'Feature {idx}' for idx in top_indices])
ax.set_xlabel('Важность')
ax.set_title('Топ-10 важных признаков')
ax.invert_yaxis()

# График 3: Распределение вероятностей для каждого класса
ax = axes[1, 0]
for class_idx, class_name in enumerate(le.classes_):
    class_probs = y_pred_proba[y_test == class_idx, class_idx]
    ax.hist(class_probs, bins=20, alpha=0.6, label=f'{class_name} (n={len(class_probs)})')
ax.set_xlabel('Вероятность предсказания')
ax.set_ylabel('Количество')
ax.set_title('Распределение вероятностей')
ax.legend()
ax.grid(alpha=0.3)

# График 4: Precision-Recall кривая (для бинарной классификации)
ax = axes[1, 1]
if len(le.classes_) == 2:
    precision, recall, _ = precision_recall_curve(y_test, y_pred_proba[:, 1])
    pr_auc = auc(recall, precision)
    ax.plot(recall, precision, linewidth=2, label=f'PR-AUC = {pr_auc:.3f}')
    ax.set_xlabel('Recall')
    ax.set_ylabel('Precision')
    ax.set_title('Precision-Recall кривая')
    ax.grid(alpha=0.3)
    ax.legend()
else:
    ax.text(0.5, 0.5, 'N/A для мультиклассовой классификации', 
            ha='center', va='center', transform=ax.transAxes)
    ax.set_title('Precision-Recall кривая')

plt.tight_layout()
plt.savefig('model_evaluation.png', dpi=150, bbox_inches='tight')
print("✓ График сохранён в model_evaluation.png")
plt.show()

# ===== ШАГ 8: Итоги =====
print("\n" + "=" * 70)
print("✅ ОЦЕНКА МОДЕЛИ ЗАВЕРШЕНА")
print("=" * 70)
print("\n📊 ИТОГОВЫЕ МЕТРИКИ:")
print(f"   • Accuracy: {accuracy:.1%}")
print(f"   • Ошибок на тесте: {len(errors_idx)}/{len(y_test)}")
if len(le.classes_) == 2:
    print(f"   • ROC-AUC: {roc_auc:.4f}")
print("=" * 70)