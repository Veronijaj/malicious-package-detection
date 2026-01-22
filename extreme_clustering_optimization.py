# extreme_clustering_optimization.py
"""
ЭКСТРЕМАЛЬНАЯ ОПТИМИЗАЦИЯ АЛГОРИТМОВ КЛАСТЕРИЗАЦИИ
Перебор всех параметров для DBSCAN + альтернативные алгоритмы
"""
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.decomposition import PCA
from sklearn.cluster import (DBSCAN, AgglomerativeClustering, 
                             KMeans, SpectralClustering)
from sklearn.mixture import GaussianMixture
from sklearn.metrics import (silhouette_score, davies_bouldin_score,
                             calinski_harabasz_score, mutual_info_score)
import matplotlib.pyplot as plt
import seaborn as sns
from tqdm import tqdm
import warnings
warnings.filterwarnings('ignore')

print("=" * 100)
print("🔥 ЭКСТРЕМАЛЬНАЯ ОПТИМИЗАЦИЯ АЛГОРИТМОВ КЛАСТЕРИЗАЦИИ")
print("=" * 100)

# ===== Загрузка данных =====
print("\n📚 Загрузка данных...")
X = np.load("X.npy")
y_true = pd.read_csv("y_true.csv")["label"].values

le = LabelEncoder()
y = le.fit_transform(y_true)

scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

print(f"✓ Данные: {X.shape[0]} образцов, {X.shape[1]} признаков")

# ========== ШАГО 1: DBSCAN - ЭКСТРЕМАЛЬНЫЙ ПЕРЕБОР ==========
print("\n" + "=" * 100)
print("🎯 ЭТАП 1: DBSCAN - ЭКСТРЕМАЛЬНЫЙ ПЕРЕБОР")
print("=" * 100)

# ОЧЕНЬ РАСШИРЕННАЯ сетка параметров
eps_values = np.concatenate([
    np.arange(0.1, 0.5, 0.05),      # 0.1 - 0.45 (шаг 0.05)
    np.arange(0.5, 2.0, 0.1),       # 0.5 - 1.9 (шаг 0.1)
    np.arange(2.0, 5.0, 0.25)       # 2.0 - 4.75 (шаг 0.25)
])
min_samples_values = [2, 3, 5, 10, 15, 20]

print(f"\n🔍 Параметры для перебора:")
print(f"   eps: {len(eps_values)} значений ({eps_values.min():.2f} - {eps_values.max():.2f})")
print(f"   min_samples: {len(min_samples_values)} значений")
print(f"   Всего комбинаций: {len(eps_values) * len(min_samples_values)}")

dbscan_results = []
best_dbscan_score = -1
best_dbscan_config = None

print(f"\n⏳ Перебор DBSCAN параметров...")
for eps in tqdm(eps_values, desc="eps"):
    for min_samp in min_samples_values:
        try:
            clustering = DBSCAN(eps=eps, min_samples=min_samp, n_jobs=-1).fit(X_scaled)
            labels = clustering.labels_
            
            n_clusters = len(np.unique(labels[labels != -1]))
            n_noise = np.sum(labels == -1)
            
            # Пропускаем совсем плохие конфигурации
            if n_clusters < 1 or n_noise == len(labels):
                continue
            
            mask = labels != -1
            if np.sum(mask) < 10:  # Нужно минимум 10 точек
                continue
            
            # Вычисляем метрики
            sil_score = silhouette_score(X_scaled[mask], labels[mask])
            db_score = davies_bouldin_score(X_scaled[mask], labels[mask])
            ch_score = calinski_harabasz_score(X_scaled[mask], labels[mask])
            
            # Информационное сходство с реальными классами
            mi_score = mutual_info_score(y[mask], labels[mask])
            
            dbscan_results.append({
                'eps': eps,
                'min_samples': min_samp,
                'n_clusters': n_clusters,
                'n_noise': n_noise,
                'noise_pct': 100 * n_noise / len(labels),
                'silhouette': sil_score,
                'davies_bouldin': db_score,
                'calinski_harabasz': ch_score,
                'mutual_info': mi_score,
                'algorithm': 'DBSCAN'
            })
            
            if sil_score > best_dbscan_score:
                best_dbscan_score = sil_score
                best_dbscan_config = (eps, min_samp)
        except:
            continue

print(f"✅ DBSCAN: найдено {len(dbscan_results)} хороших конфигураций")

if dbscan_results:
    dbscan_df = pd.DataFrame(dbscan_results).sort_values('silhouette', ascending=False)
    print(f"\n🏆 ТОП-10 DBSCAN конфигураций:")
    for idx, (_, row) in enumerate(dbscan_df.head(10).iterrows(), 1):
        print(f"{idx:2d}. Silhouette={row['silhouette']:.4f}, MI={row['mutual_info']:.4f}")
        print(f"    eps={row['eps']:.2f}, min_samples={int(row['min_samples'])}, "
              f"кластеров={int(row['n_clusters'])}, шума={row['noise_pct']:.1f}%")

# ========== ШАГО 2: АЛЬТЕРНАТИВНЫЕ АЛГОРИТМЫ ==========
print("\n" + "=" * 100)
print("🎯 ЭТАП 2: АЛЬТЕРНАТИВНЫЕ АЛГОРИТМЫ КЛАСТЕРИЗАЦИИ")
print("=" * 100)

all_results = dbscan_results.copy()

# ===== Алгоритм 1: K-Means =====
print("\n🔄 K-Means перебор...")
kmeans_results = []

for n_clusters in tqdm(range(5, 51, 2), desc="K-Means"):  # 5, 7, 9, ..., 49
    try:
        kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10, max_iter=300)
        labels = kmeans.fit_predict(X_scaled)
        
        sil_score = silhouette_score(X_scaled, labels)
        db_score = davies_bouldin_score(X_scaled, labels)
        ch_score = calinski_harabasz_score(X_scaled, labels)
        mi_score = mutual_info_score(y, labels)
        
        kmeans_results.append({
            'n_clusters': n_clusters,
            'silhouette': sil_score,
            'davies_bouldin': db_score,
            'calinski_harabasz': ch_score,
            'mutual_info': mi_score,
            'algorithm': 'K-Means'
        })
    except:
        continue

print(f"✅ K-Means: найдено {len(kmeans_results)} конфигураций")
all_results.extend(kmeans_results)

if kmeans_results:
    kmeans_df = pd.DataFrame(kmeans_results).sort_values('silhouette', ascending=False)
    print(f"\n🏆 ТОП-5 K-Means конфигураций:")
    for idx, (_, row) in enumerate(kmeans_df.head(5).iterrows(), 1):
        print(f"{idx}. Silhouette={row['silhouette']:.4f}, MI={row['mutual_info']:.4f}, "
              f"n_clusters={int(row['n_clusters'])}")

# ===== Алгоритм 2: Agglomerative Clustering =====
print("\n🔄 Agglomerative Clustering перебор...")
agg_results = []

for n_clusters in tqdm(range(5, 51, 2), desc="Agglomerative"):
    try:
        for linkage in ['ward', 'complete', 'average']:
            agg = AgglomerativeClustering(n_clusters=n_clusters, linkage=linkage)
            labels = agg.fit_predict(X_scaled)
            
            sil_score = silhouette_score(X_scaled, labels)
            db_score = davies_bouldin_score(X_scaled, labels)
            ch_score = calinski_harabasz_score(X_scaled, labels)
            mi_score = mutual_info_score(y, labels)
            
            agg_results.append({
                'n_clusters': n_clusters,
                'linkage': linkage,
                'silhouette': sil_score,
                'davies_bouldin': db_score,
                'calinski_harabasz': ch_score,
                'mutual_info': mi_score,
                'algorithm': 'Agglomerative'
            })
    except:
        continue

print(f"✅ Agglomerative: найдено {len(agg_results)} конфигураций")
all_results.extend(agg_results)

if agg_results:
    agg_df = pd.DataFrame(agg_results).sort_values('silhouette', ascending=False)
    print(f"\n🏆 ТОП-5 Agglomerative конфигураций:")
    for idx, (_, row) in enumerate(agg_df.head(5).iterrows(), 1):
        print(f"{idx}. Silhouette={row['silhouette']:.4f}, MI={row['mutual_info']:.4f}, "
              f"n_clusters={int(row['n_clusters'])}, linkage={row['linkage']}")

# ===== Алгоритм 3: Gaussian Mixture Model =====
print("\n🔄 Gaussian Mixture Model перебор...")
gmm_results = []

for n_components in tqdm(range(5, 51, 2), desc="GMM"):
    try:
        gmm = GaussianMixture(n_components=n_components, random_state=42, n_init=10)
        labels = gmm.fit_predict(X_scaled)
        
        sil_score = silhouette_score(X_scaled, labels)
        db_score = davies_bouldin_score(X_scaled, labels)
        ch_score = calinski_harabasz_score(X_scaled, labels)
        mi_score = mutual_info_score(y, labels)
        
        gmm_results.append({
            'n_components': n_components,
            'silhouette': sil_score,
            'davies_bouldin': db_score,
            'calinski_harabasz': ch_score,
            'mutual_info': mi_score,
            'algorithm': 'GMM'
        })
    except:
        continue

print(f"✅ GMM: найдено {len(gmm_results)} конфигураций")
all_results.extend(gmm_results)

if gmm_results:
    gmm_df = pd.DataFrame(gmm_results).sort_values('silhouette', ascending=False)
    print(f"\n🏆 ТОП-5 GMM конфигураций:")
    for idx, (_, row) in enumerate(gmm_df.head(5).iterrows(), 1):
        print(f"{idx}. Silhouette={row['silhouette']:.4f}, MI={row['mutual_info']:.4f}, "
              f"n_components={int(row['n_components'])}")

# ========== ШАГО 3: СРАВНЕНИЕ АЛГОРИТМОВ ==========
print("\n" + "=" * 100)
print("📊 СРАВНЕНИЕ ВСЕХ АЛГОРИТМОВ")
print("=" * 100)

all_df = pd.DataFrame(all_results)

print(f"\n🏆 ЛУЧШИЕ КОНФИГУРАЦИИ ПО SILHOUETTE SCORE:")
top_overall = all_df.nlargest(15, 'silhouette')
for idx, (_, row) in enumerate(top_overall.iterrows(), 1):
    algo = row['algorithm']
    sil = row['silhouette']
    mi = row['mutual_info']
    
    if algo == 'DBSCAN':
        print(f"{idx:2d}. {algo:15s} | Silhouette={sil:.4f}, MI={mi:.4f} | "
              f"eps={row['eps']:.2f}, min_samples={int(row['min_samples'])}")
    elif algo == 'K-Means':
        print(f"{idx:2d}. {algo:15s} | Silhouette={sil:.4f}, MI={mi:.4f} | "
              f"n_clusters={int(row['n_clusters'])}")
    elif algo == 'Agglomerative':
        print(f"{idx:2d}. {algo:15s} | Silhouette={sil:.4f}, MI={mi:.4f} | "
              f"n_clusters={int(row['n_clusters'])}, linkage={row['linkage']}")
    else:  # GMM
        print(f"{idx:2d}. {algo:15s} | Silhouette={sil:.4f}, MI={mi:.4f} | "
              f"n_components={int(row['n_components'])}")

# ===== Сравнение по Mutual Information (важнее для нас!) =====
print(f"\n🏆 ЛУЧШИЕ КОНФИГУРАЦИИ ПО MUTUAL INFORMATION (важнее для классификации!):")
top_mi = all_df.nlargest(15, 'mutual_info')
for idx, (_, row) in enumerate(top_mi.iterrows(), 1):
    algo = row['algorithm']
    sil = row['silhouette']
    mi = row['mutual_info']
    
    if algo == 'DBSCAN':
        print(f"{idx:2d}. {algo:15s} | MI={mi:.4f}, Silhouette={sil:.4f} | "
              f"eps={row['eps']:.2f}, min_samples={int(row['min_samples'])}")
    elif algo == 'K-Means':
        print(f"{idx:2d}. {algo:15s} | MI={mi:.4f}, Silhouette={sil:.4f} | "
              f"n_clusters={int(row['n_clusters'])}")
    elif algo == 'Agglomerative':
        print(f"{idx:2d}. {algo:15s} | MI={mi:.4f}, Silhouette={sil:.4f} | "
              f"n_clusters={int(row['n_clusters'])}, linkage={row['linkage']}")
    else:  # GMM
        print(f"{idx:2d}. {algo:15s} | MI={mi:.4f}, Silhouette={sil:.4f} | "
              f"n_components={int(row['n_components'])}")

# ========== ВИЗУАЛИЗАЦИЯ ==========
print("\n📈 Создание визуализации...")

fig, axes = plt.subplots(2, 2, figsize=(16, 12))
fig.suptitle('🔥 Экстремальная оптимизация алгоритмов кластеризации', 
             fontsize=16, fontweight='bold')

# График 1: Silhouette Score по алгоритмам
ax = axes[0, 0]
for algo in all_df['algorithm'].unique():
    algo_data = all_df[all_df['algorithm'] == algo]['silhouette']
    ax.scatter([algo]*len(algo_data), algo_data, alpha=0.6, s=50, label=algo)

ax.set_ylabel('Silhouette Score', fontsize=11)
ax.set_title('Распределение Silhouette Score по алгоритмам')
ax.grid(alpha=0.3)
ax.legend()

# График 2: Silhouette vs Mutual Information
ax = axes[0, 1]
colors = {'DBSCAN': 'red', 'K-Means': 'blue', 'Agglomerative': 'green', 'GMM': 'orange'}
for algo in all_df['algorithm'].unique():
    algo_data = all_df[all_df['algorithm'] == algo]
    ax.scatter(algo_data['silhouette'], algo_data['mutual_info'], 
              alpha=0.6, s=50, label=algo, color=colors.get(algo, 'gray'))

ax.set_xlabel('Silhouette Score', fontsize=11)
ax.set_ylabel('Mutual Information', fontsize=11)
ax.set_title('Silhouette vs Mutual Information')
ax.grid(alpha=0.3)
ax.legend()

# График 3: Davies-Bouldin Score
ax = axes[1, 0]
for algo in all_df['algorithm'].unique():
    algo_data = all_df[all_df['algorithm'] == algo]['davies_bouldin']
    if len(algo_data) > 0:
        ax.scatter([algo]*len(algo_data), algo_data, alpha=0.6, s=50, label=algo)

ax.set_ylabel('Davies-Bouldin Score (ниже лучше)', fontsize=11)
ax.set_title('Распределение Davies-Bouldin Score')
ax.grid(alpha=0.3)
ax.legend()

# График 4: ТОП-10 конфигураций
ax = axes[1, 1]
top_10 = all_df.nlargest(10, 'mutual_info').copy()
top_10['config'] = [f"{row['algorithm'][:4]}#{i}" for i, (_, row) in enumerate(top_10.iterrows(), 1)]

ax.barh(range(len(top_10)), top_10['mutual_info'], color='steelblue', alpha=0.7)
ax.set_yticks(range(len(top_10)))
ax.set_yticklabels(top_10['config'])
ax.set_xlabel('Mutual Information', fontsize=11)
ax.set_title('ТОП-10 конфигураций по MI')
ax.invert_yaxis()

for i, (idx, row) in enumerate(top_10.iterrows()):
    ax.text(row['mutual_info'] + 0.01, i, f"{row['mutual_info']:.4f}", 
            va='center', fontweight='bold', fontsize=9)

plt.tight_layout()
plt.savefig('extreme_clustering_optimization.png', dpi=150, bbox_inches='tight')
print("✓ График сохранён: extreme_clustering_optimization.png")
plt.show()

# ========== СОХРАНЕНИЕ РЕЗУЛЬТАТОВ ==========
print("\n💾 Сохранение результатов...")
all_df.to_csv('all_clustering_results.csv', index=False)
print("✓ Все результаты сохранены в all_clustering_results.csv")

print("\n" + "=" * 100)
print("✅ ЭКСТРЕМАЛЬНАЯ ОПТИМИЗАЦИЯ ЗАВЕРШЕНА")
print("=" * 100)