# randomForesr.py
"""
Random Forest - ФИНАЛЬНАЯ МОДЕЛЬ
Лучшая конфигурация: n_estimators=300, max_depth=20, 
                     min_samples_split=2, min_samples_leaf=1, max_features='sqrt'
F1-score: 0.9811
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, roc_auc_score, confusion_matrix, f1_score
from sklearn.preprocessing import StandardScaler, LabelEncoder
import pickle

print("=" * 80)
print("🌲 RANDOM FOREST - ФИНАЛЬНАЯ МОДЕЛЬ")
print("=" * 80)

# ===== Загрузка данных =====
print("\n📚 Загрузка данных...")
X = np.load("X.npy")
y_true = pd.read_csv("y_true.csv")["label"].values

le = LabelEncoder()
y = le.fit_transform(y_true)

print(f"✓ Данные загружены: {X.shape[0]} образцов, {X.shape[1]} признаков")
print(f"✓ Классы: {le.classes_}")
print(f"✓ Распределение: {dict(zip(le.classes_, np.bincount(y)))}")

# ===== Масштабирование =====
print("\n🔄 Масштабирование данных...")
scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)
print("✓ Данные масштабированы")

# ===== Разделение на train/test =====
print("\n📊 Разделение на train/test (80/20)...")
X_train, X_test, y_train, y_test = train_test_split(
    X_scaled, y,
    test_size=0.2,
    random_state=42,
    stratify=y  # Сохраняет баланс классов
)

print(f"✓ Train: {X_train.shape[0]} образцов")
print(f"✓ Test: {X_test.shape[0]} образцов")
print(f"✓ Train распределение: {dict(zip(le.classes_, np.bincount(y_train)))}")
print(f"✓ Test распределение: {dict(zip(le.classes_, np.bincount(y_test)))}")

# ===== ОБУЧЕНИЕ ЛУЧШЕЙ МОДЕЛИ =====
print("\n" + "=" * 80)
print("🧠 ОБУЧЕНИЕ ЛУЧШЕЙ КОНФИГУРАЦИИ")
print("=" * 80)

# Лучшие параметры найденные в extreme_clustering_optimization.py
best_params = {
    'n_estimators': 300,
    'max_depth': 20,
    'min_samples_split': 2,
    'min_samples_leaf': 1,
    'max_features': 'sqrt',
    'class_weight': 'balanced',
    'random_state': 42,
    'n_jobs': -1
}

print(f"\n📋 Параметры модели:")
for param, value in best_params.items():
    print(f"   {param:25s}: {value}")

print(f"\n🔄 Обучение модели...")
model = RandomForestClassifier(**best_params)
model.fit(X_train, y_train)
print(f"✓ Модель обучена")

# ===== ОЦЕНКА НА ТЕСТОВОМ НАБОРЕ =====
print("\n" + "=" * 80)
print("📊 РЕЗУЛЬТАТЫ НА ТЕСТОВОМ НАБОРЕ")
print("=" * 80)

y_pred = model.predict(X_test)
y_pred_proba = model.predict_proba(X_test)

# Классификационный отчёт
print("\n📋 КЛАССИФИКАЦИОННЫЙ ОТЧЁТ:")
print(classification_report(y_test, y_pred, target_names=le.classes_))

# Дополнительные метрики
roc_auc = roc_auc_score(y_test, y_pred_proba[:, 1])
f1 = f1_score(y_test, y_pred, average='weighted')
accuracy = np.mean(y_pred == y_test)

print(f"\n🎯 КЛЮЧЕВЫЕ МЕТРИКИ:")
print(f"   • Accuracy: {accuracy:.4f} ({accuracy:.1%})")
print(f"   • F1-score (weighted): {f1:.4f}")
print(f"   • ROC-AUC: {roc_auc:.4f}")

# ===== ВИЗУАЛИЗАЦИЯ ROC-КРИВОЙ =====
import matplotlib.pyplot as plt
from sklearn.metrics import roc_curve, auc

fpr, tpr, thresholds = roc_curve(y_test, y_pred_proba[:, 1])
roc_auc_value = auc(fpr, tpr)

plt.figure(figsize=(8, 6))
plt.plot(fpr, tpr, color='darkorange', lw=2, label=f'ROC curve (area = {roc_auc_value:.4f})')
plt.plot([0, 1], [0, 1], color='navy', lw=1, linestyle='--')
plt.xlim([0.0, 1.0])
plt.ylim([0.0, 1.05])
plt.xlabel('False Positive Rate', fontsize=12)
plt.ylabel('True Positive Rate', fontsize=12)
plt.title('ROC-кривая модели Random Forest', fontsize=14, fontweight='bold')
plt.legend(loc='lower right')
plt.grid(True, alpha=0.3)
plt.tight_layout()
plt.savefig("roc_curve_rf.png", dpi=150)
plt.show()


# Матрица ошибок
cm = confusion_matrix(y_test, y_pred)
print(f"\n🔲 Матрица ошибок:")
print(f"   True Negative (TN):  {cm[0,0]:3d}  |  False Positive (FP): {cm[0,1]:3d}  (Legal)")
print(f"   False Negative (FN): {cm[1,0]:3d}  |  True Positive (TP):  {cm[1,1]:3d}  (Malicious)")

errors = np.where(y_pred != y_test)[0]
print(f"\n❌ ОШИБКИ:")
print(f"   Всего ошибок: {len(errors)}/{len(y_test)} ({100*len(errors)/len(y_test):.1f}%)")

if len(errors) > 0:
    print(f"\n   Примеры ошибок (первые 10):")
    for i, idx in enumerate(errors[:10], 1):
        true_label = le.classes_[y_test[idx]]
        pred_label = le.classes_[y_pred[idx]]
        confidence = y_pred_proba[idx].max()
        print(f"      {i:2d}. True: {true_label:10s} → Pred: {pred_label:10s} (conf: {confidence:.1%})")

# ===== ВАЖНОСТЬ ПРИЗНАКОВ =====
print("\n" + "=" * 80)
print("🎯 ВАЖНОСТЬ ПРИЗНАКОВ (ТОП-20)")
print("=" * 80)

importances = model.feature_importances_
indices = np.argsort(importances)[-20:][::-1]

print()
for rank, idx in enumerate(indices, 1):
    print(f"   {rank:2d}. Feature {idx:4d}: {importances[idx]:.6f}")

# ===== СОХРАНЕНИЕ МОДЕЛИ =====
print("\n" + "=" * 80)
print("💾 СОХРАНЕНИЕ МОДЕЛИ")
print("=" * 80)

# Сохраняем модель
with open('rf_model_final.pkl', 'wb') as f:
    pickle.dump(model, f)
print("✓ Модель сохранена: rf_model_final.pkl")

# Сохраняем scaler
with open('scaler_final.pkl', 'wb') as f:
    pickle.dump(scaler, f)
print("✓ Scaler сохранён: scaler_final.pkl")

# Сохраняем LabelEncoder
with open('label_encoder_final.pkl', 'wb') as f:
    pickle.dump(le, f)
print("✓ LabelEncoder сохранён: label_encoder_final.pkl")

# Сохраняем параметры в текстовый файл
with open('model_config.txt', 'w') as f:
    f.write("=" * 80 + "\n")
    f.write("ФИНАЛЬНАЯ МОДЕЛЬ RANDOM FOREST\n")
    f.write("=" * 80 + "\n\n")
    
    f.write("ПАРАМЕТРЫ:\n")
    f.write("-" * 80 + "\n")
    for param, value in best_params.items():
        f.write(f"{param:25s}: {value}\n")
    
    f.write(f"\nМЕТРИКИ НА ТЕСТЕ:\n")
    f.write("-" * 80 + "\n")
    f.write(f"Accuracy:  {accuracy:.4f}\n")
    f.write(f"F1-score:  {f1:.4f}\n")
    f.write(f"ROC-AUC:   {roc_auc:.4f}\n")
    f.write(f"Ошибок:    {len(errors)}/{len(y_test)}\n")
    
    f.write(f"\nДАННЫЕ:\n")
    f.write("-" * 80 + "\n")
    f.write(f"Train size: {X_train.shape[0]}\n")
    f.write(f"Test size:  {X_test.shape[0]}\n")
    f.write(f"Features:   {X_train.shape[1]}\n")
    f.write(f"Classes:    {list(le.classes_)}\n")

print("✓ Конфигурация сохранена: model_config.txt")


# ===== ФИНАЛЬНЫЙ ОТЧЁТ =====
print("\n" + "=" * 80)
print("✅ ФИНАЛЬНЫЙ ОТЧЁТ")
print("=" * 80)

print("\n🏆 МОДЕЛЬ ПОЛНОСТЬЮ ГОТОВА К ИСПОЛЬЗОВАНИЮ\n")
print(f"📊 ИТОГОВЫЕ МЕТРИКИ:")
print(f"   • Accuracy:      {accuracy:.1%}")
print(f"   • F1-score:      {f1:.4f}")
print(f"   • ROC-AUC:       {roc_auc:.4f}")
print(f"   • Ошибок на тесте: {len(errors)}/{len(y_test)} ({100*len(errors)/len(y_test):.1f}%)")

print(f"\n🌲 КОНФИГУРАЦИЯ:")
print(f"   • n_estimators: {best_params['n_estimators']}")
print(f"   • max_depth: {best_params['max_depth']}")
print(f"   • min_samples_split: {best_params['min_samples_split']}")
print(f"   • min_samples_leaf: {best_params['min_samples_leaf']}")
print(f"   • max_features: {best_params['max_features']}")

print(f"\n💾 СОХРАНЁННЫЕ ФАЙЛЫ:")
print(f"   • rf_model_final.pkl (обученная модель)")
print(f"   • scaler_final.pkl (масштабировщик)")
print(f"   • label_encoder_final.pkl (кодировщик классов)")
print(f"   • model_config.txt (параметры и метрики)")

print("\n" + "=" * 80)