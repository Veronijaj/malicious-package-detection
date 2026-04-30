# hyperparameter_tuning.py
"""
Расширенный перебор гиперпараметров для DBSCAN и Random Forest
"""
import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.ensemble import RandomForestClassifier
from sklearn.cluster import DBSCAN
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import (silhouette_score, davies_bouldin_score, 
                             calinski_harabasz_score, classification_report,
                             f1_score, roc_auc_score, confusion_matrix)
import matplotlib.pyplot as plt
import seaborn as sns
from itertools import product
import warnings
warnings.filterwarnings('ignore')

print("=" * 80)
print("🔬 РАСШИРЕННЫЙ ПЕРЕБОР ГИПЕРПАРАМЕТРОВ")
print("=" * 80)

# ===== Загрузка данных =====
print("\n📚 Загрузка данных...")
X = np.load("X.npy")
y_true = pd.read_csv("y_true.csv")["label"].values

le = LabelEncoder()
y = le.fit_transform(y_true)

scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

print(f"✓ Данные загружены: {X.shape[0]} образцов, {X.shape[1]} признаков")
print(f"✓ Классы: {le.classes_}")

# ========== ЧАСТЬ 1: RANDOM FOREST - РАСШИРЕННЫЙ ПЕРЕБОР ==========
print("\n" + "=" * 80)
print("🌲 СЛУЧАЙНЫЙ ЛЕС (Random Forest) - РАСШИРЕННЫЙ ПЕРЕБОР")
print("=" * 80)

X_train, X_test, y_train, y_test = train_test_split(
    X_scaled, y, test_size=0.2, random_state=42, stratify=y
)

# Расширенная сетка гиперпараметров
rf_params = {
    'n_estimators': [50, 100, 150, 200, 300],
    'max_depth': [5, 10, 15, 20, 25],
    'min_samples_split': [2, 5, 10],
    'min_samples_leaf': [1, 2, 4],
    'max_features': ['sqrt', 'log2']
}

# Создаём все комбинации
rf_param_combinations = list(product(
    rf_params['n_estimators'],
    rf_params['max_depth'],
    rf_params['min_samples_split'],
    rf_params['min_samples_leaf'],
    rf_params['max_features']
))

print(f"\n🔄 Всего комбинаций для перебора: {len(rf_param_combinations)}")
print(f"   (5 × 5 × 3 × 4 × 2 = {len(rf_param_combinations)})")

best_rf_score = -1
best_rf_params = None
best_rf_model = None
rf_results = []

print(f"\n🔍 Перебор гиперпараметров Random Forest...")
for i, (n_est, max_d, min_split, min_leaf, max_feat) in enumerate(rf_param_combinations, 1):
    if i % 50 == 0:
        print(f"   Прогресс: {i}/{len(rf_param_combinations)}")
    
    clf = RandomForestClassifier(
        n_estimators=n_est,
        max_depth=max_d,
        min_samples_split=min_split,
        min_samples_leaf=min_leaf,
        max_features=max_feat,
        class_weight='balanced',
        random_state=42,
        n_jobs=-1
    )
    
    # 5-fold cross-validation
    scores = cross_val_score(clf, X_train, y_train, cv=5, scoring='f1_weighted')
    avg_score = scores.mean()
    
    rf_results.append({
        'n_estimators': n_est,
        'max_depth': max_d,
        'min_samples_split': min_split,
        'min_samples_leaf': min_leaf,
        'max_features': max_feat,
        'f1_score': avg_score,
        'std': scores.std()
    })
    
    if avg_score > best_rf_score:
        best_rf_score = avg_score
        best_rf_params = (n_est, max_d, min_split, min_leaf, max_feat)
        best_rf_model = clf

print(f"\n✅ Random Forest перебор завершён!")
print(f"\n🏆 ТОП-10 ЛУЧШИХ КОНФИГУРАЦИЙ Random Forest:")
rf_results_df = pd.DataFrame(rf_results)
top_rf = rf_results_df.nlargest(10, 'f1_score')
for idx, (_, row) in enumerate(top_rf.iterrows(), 1):
    print(f"\n{idx}. F1={row['f1_score']:.4f} (std={row['std']:.4f})")
    print(f"   n_estimators={int(row['n_estimators'])}, max_depth={int(row['max_depth'])}, "
          f"min_samples_split={int(row['min_samples_split'])}, "
          f"min_samples_leaf={int(row['min_samples_leaf'])}, max_features={row['max_features']}")

# Обучение лучшей модели на полном train наборе
best_rf_model = RandomForestClassifier(
    n_estimators=int(best_rf_params[0]),
    max_depth=int(best_rf_params[1]),
    min_samples_split=int(best_rf_params[2]),
    min_samples_leaf=int(best_rf_params[3]),
    max_features=best_rf_params[4],
    class_weight='balanced',
    random_state=42,
    n_jobs=-1
)
best_rf_model.fit(X_train, y_train)

# Оценка на тесте
y_pred_rf = best_rf_model.predict(X_test)
y_pred_rf_proba = best_rf_model.predict_proba(X_test)

print(f"\n📊 Результаты ЛУЧШЕЙ модели Random Forest на тесте:")
print(f"\n{classification_report(y_test, y_pred_rf, target_names=le.classes_)}")
roc_auc_rf = roc_auc_score(y_test, y_pred_rf_proba[:, 1])
print(f"ROC-AUC: {roc_auc_rf:.4f}")

# ===== Confusion Matrix =====
cm = confusion_matrix(y_test, y_pred_rf)

print("\n🧩 Confusion Matrix:")
print(cm)

plt.figure(figsize=(6, 5))
sns.heatmap(
    cm,
    annot=True,
    fmt='d',
    cmap='Blues',
    xticklabels=le.classes_,
    yticklabels=le.classes_
)
plt.xlabel('Предсказанный класс')
plt.ylabel('Истинный класс')
plt.title('Confusion Matrix для итоговой модели Random Forest')
plt.tight_layout()
plt.savefig('confusion_matrix_rf.png', dpi=150)
plt.show()

print("✓ Confusion matrix сохранена: confusion_matrix_rf.png")


# ========== ЧАСТЬ 2: DBSCAN - РАСШИРЕННЫЙ ПЕРЕБОР ==========
print("\n\n" + "=" * 80)
print("🎯 DBSCAN - РАСШИРЕННЫЙ ПЕРЕБОР")
print("=" * 80)

# Расширенная сетка гиперпараметров для DBSCAN
dbscan_eps_values = np.arange(0.5, 3.0, 0.1)  # 0.5 to 2.9 (более крупные eps)
dbscan_min_samples = [3, 5, 10] 

print(f"\n🔄 Всего комбинаций для перебора: {len(dbscan_eps_values) * len(dbscan_min_samples)}")
print(f"   (eps: {len(dbscan_eps_values)} значений × min_samples: {len(dbscan_min_samples)} = {len(dbscan_eps_values) * len(dbscan_min_samples)})")

best_dbscan_score = -1
best_dbscan_params = None
dbscan_results = []

print(f"\n🔍 Перебор гиперпараметров DBSCAN...")
for eps in dbscan_eps_values:
    for min_samp in dbscan_min_samples:
        clustering = DBSCAN(eps=eps, min_samples=min_samp, n_jobs=-1).fit(X_scaled)
        labels = clustering.labels_
        
        # Пропускаем если нет кластеров или все точки шум
        if len(np.unique(labels)) < 2 or np.sum(labels == -1) == len(labels):
            continue
        
        # Вычисляем метрики кластеризации
        mask = labels != -1  # Исключаем шум
        
        if np.sum(mask) > 1:
            sil_score = silhouette_score(X_scaled[mask], labels[mask])
            db_score = davies_bouldin_score(X_scaled[mask], labels[mask])
            ch_score = calinski_harabasz_score(X_scaled[mask], labels[mask])
            
            # Используем silhouette как основную метрику
            dbscan_results.append({
                'eps': eps,
                'min_samples': min_samp,
                'n_clusters': len(np.unique(labels[labels != -1])),
                'n_noise': np.sum(labels == -1),
                'silhouette': sil_score,
                'davies_bouldin': db_score,
                'calinski_harabasz': ch_score
            })
            
            if sil_score > best_dbscan_score:
                best_dbscan_score = sil_score
                best_dbscan_params = (eps, min_samp)

print(f"\n✅ DBSCAN перебор завершён!")

if dbscan_results:
    print(f"\n🏆 ТОП-10 ЛУЧШИХ КОНФИГУРАЦИЙ DBSCAN (по Silhouette Score):")
    dbscan_results_df = pd.DataFrame(dbscan_results)
    top_dbscan = dbscan_results_df.nlargest(10, 'silhouette')
    for idx, (_, row) in enumerate(top_dbscan.iterrows(), 1):
        print(f"\n{idx}. Silhouette={row['silhouette']:.4f}")
        print(f"   eps={row['eps']:.2f}, min_samples={int(row['min_samples'])}")
        print(f"   Кластеров: {int(row['n_clusters'])}, Шума: {int(row['n_noise'])}")
        print(f"   Davies-Bouldin={row['davies_bouldin']:.4f}, Calinski-Harabasz={row['calinski_harabasz']:.2f}")
else:
    print("⚠️  Не найдено хороших конфигураций DBSCAN")

# ========== ЧАСТЬ 3: ВИЗУАЛИЗАЦИЯ РЕЗУЛЬТАТОВ ==========
print("\n\n" + "=" * 80)
print("📈 СОЗДАНИЕ ВИЗУАЛИЗАЦИИ")
print("=" * 80)

fig, axes = plt.subplots(2, 2, figsize=(15, 12))
fig.suptitle('🔬 Результаты расширенного перебора гиперпараметров', 
             fontsize=14, fontweight='bold')

# График 1: F1-score по n_estimators для Random Forest
ax = axes[0, 0]
rf_df = pd.DataFrame(rf_results)
rf_by_estimators = rf_df.groupby('n_estimators')['f1_score'].agg(['mean', 'std'])
ax.errorbar(rf_by_estimators.index, rf_by_estimators['mean'], 
            yerr=rf_by_estimators['std'], marker='o', capsize=5, linewidth=2)
ax.set_xlabel('N Estimators')
ax.set_ylabel('F1 Score')
ax.set_title('Random Forest: F1 vs Number of Trees')
ax.grid(alpha=0.3)

# График 2: F1-score по max_depth для Random Forest
ax = axes[0, 1]
rf_by_depth = rf_df.groupby('max_depth')['f1_score'].agg(['mean', 'std'])
ax.errorbar(rf_by_depth.index, rf_by_depth['mean'], 
            yerr=rf_by_depth['std'], marker='s', capsize=5, linewidth=2, color='orange')
ax.set_xlabel('Max Depth')
ax.set_ylabel('F1 Score')
ax.set_title('Random Forest: F1 vs Max Depth')
ax.grid(alpha=0.3)

# График 3: Silhouette Score по eps для DBSCAN
ax = axes[1, 0]
if dbscan_results:
    dbscan_df = pd.DataFrame(dbscan_results)
    dbscan_by_eps = dbscan_df.groupby('eps')['silhouette'].max()
    ax.plot(dbscan_by_eps.index, dbscan_by_eps.values, marker='o', linewidth=2, color='green')
    ax.set_xlabel('Epsilon')
    ax.set_ylabel('Silhouette Score')
    ax.set_title('DBSCAN: Silhouette vs Epsilon')
    ax.grid(alpha=0.3)
else:
    ax.text(0.5, 0.5, 'No valid DBSCAN results', ha='center', va='center')

# График 4: Сравнение топ моделей
ax = axes[1, 1]
top_5_rf = rf_results_df.nlargest(5, 'f1_score')['f1_score'].values
models = [f'RF#{i+1}' for i in range(len(top_5_rf))]
colors = ['steelblue'] * len(top_5_rf)
ax.barh(models, top_5_rf, color=colors)
ax.set_xlabel('F1 Score')
ax.set_title('Топ-5 моделей Random Forest')
ax.set_xlim(0.9, 1.0)
for i, v in enumerate(top_5_rf):
    ax.text(v - 0.01, i, f'{v:.4f}', va='center', ha='right', fontweight='bold')

plt.tight_layout()
plt.savefig('hyperparameter_tuning_results.png', dpi=150, bbox_inches='tight')
print("✓ График сохранён: hyperparameter_tuning_results.png")
plt.show()

# ========== СОХРАНЕНИЕ РЕЗУЛЬТАТОВ ==========
print("\n" + "=" * 80)
print("💾 СОХРАНЕНИЕ РЕЗУЛЬТАТОВ")
print("=" * 80)

# Сохраняем результаты Random Forest
rf_results_df.to_csv('rf_hyperparameter_results.csv', index=False)
print("✓ Результаты Random Forest сохранены в rf_hyperparameter_results.csv")

# Сохраняем результаты DBSCAN
if dbscan_results:
    dbscan_results_df.to_csv('dbscan_hyperparameter_results.csv', index=False)
    print("✓ Результаты DBSCAN сохранены в dbscan_hyperparameter_results.csv")

print("\n" + "=" * 80)
print("✅ РАСШИРЕННЫЙ ПЕРЕБОР ГИПЕРПАРАМЕТРОВ ЗАВЕРШЁН")
print("=" * 80)

print(f"\n🏆 ИТОГИ:")
print(f"\n📊 Random Forest:")
print(f"   Лучший F1-score: {best_rf_score:.4f}")
print(f"   Лучшие параметры:")
print(f"      n_estimators={int(best_rf_params[0])}")
print(f"      max_depth={int(best_rf_params[1])}")
print(f"      min_samples_split={int(best_rf_params[2])}")
print(f"      min_samples_leaf={int(best_rf_params[3])}")
print(f"      max_features={best_rf_params[4]}")
print(f"   ROC-AUC на тесте: {roc_auc_rf:.4f}")

if dbscan_results:
    print(f"\n🎯 DBSCAN:")
    print(f"   Лучший Silhouette Score: {best_dbscan_score:.4f}")
    print(f"   Лучшие параметры:")
    print(f"      eps={best_dbscan_params[0]:.2f}")
    print(f"      min_samples={best_dbscan_params[1]}")

print("\n" + "=" * 80)