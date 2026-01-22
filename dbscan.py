import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.cluster import DBSCAN
from sklearn.metrics import silhouette_score, davies_bouldin_score, mutual_info_score
import matplotlib.pyplot as plt

# ========================
# Загрузка данных
# ========================
X = np.load("X.npy")
y_true = pd.read_csv("y_true.csv")["label"].values

print(f"📊 Данные:")
print(f"   X shape: {X.shape}")
print(f"   Классы: {np.unique(y_true)}")
print(f"   Распределение: {np.bincount([1 if y=='malicious' else 0 for y in y_true])}")

# Масштабирование
scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

# ========================
# Лучшая конфигурация DBSCAN
# ========================
best_eps = 0.5
best_min_samples = 5

dbscan = DBSCAN(eps=best_eps, min_samples=best_min_samples)
cluster_labels = dbscan.fit_predict(X_scaled)

# Отдельно выделяем шум
noise_mask = cluster_labels == -1
num_noise = np.sum(noise_mask)
total_objects = X_scaled.shape[0]

print(f"\n🔹 DBSCAN завершен!")
print(f"   Количество кластеров (без учета шума): {len(np.unique(cluster_labels)) - (1 if -1 in cluster_labels else 0)}")
print(f"   Количество объектов-шумов: {num_noise} ({num_noise/total_objects*100:.2f}%)")

# ========================
# Метрики кластеризации
# ========================
sil_score = silhouette_score(X_scaled[~noise_mask], cluster_labels[~noise_mask])
db_score = davies_bouldin_score(X_scaled[~noise_mask], cluster_labels[~noise_mask])

# Преобразуем классы в числа для Mutual Information
label_map = {'legal': 0, 'malicious': 1}
y_numeric = np.array([label_map[label] for label in y_true])
mi_score = mutual_info_score(y_numeric, cluster_labels)

print(f"\n📈 Метрики кластеризации:")
print(f"   Silhouette Score: {sil_score:.4f}")
print(f"   Davies-Bouldin Index: {db_score:.4f}")
print(f"   Mutual Information: {mi_score:.4f} (корреляция с истинными классами)")

# ========================
# Состав кластеров
# ========================
cluster_compositions = []

for cluster_id in sorted(np.unique(cluster_labels)):
    if cluster_id == -1:  # шум
        continue
    mask = cluster_labels == cluster_id
    cluster_y = y_numeric[mask]
    legal_count = np.sum(cluster_y == 0)
    malicious_count = np.sum(cluster_y == 1)
    total = len(cluster_y)
    cluster_compositions.append({
        'cluster_id': cluster_id,
        'total': total,
        'legal': legal_count,
        'malicious': malicious_count,
        'legal_pct': 100*legal_count/total,
        'malicious_pct': 100*malicious_count/total
    })

comp_df = pd.DataFrame(cluster_compositions)

# Кластеры с явным преобладанием
pure_legal = np.sum(comp_df['legal_pct'] > 70)
pure_malicious = np.sum(comp_df['malicious_pct'] > 70)
mixed = len(comp_df) - pure_legal - pure_malicious

print(f"\n📊 Распределение кластеров:")
print(f"   Преимущественно Legal (>70%): {pure_legal}")
print(f"   Преимущественно Malicious (>70%): {pure_malicious}")
print(f"   Смешанные: {mixed}")

# ========================
# PCA визуализация
# ========================
pca_2d = PCA(n_components=2)
X_2d = pca_2d.fit_transform(X_scaled)
expl_var = pca_2d.explained_variance_ratio_

plt.figure(figsize=(12, 5))

# Кластеры
plt.subplot(1, 2, 1)
scatter = plt.scatter(X_2d[:, 0], X_2d[:, 1], c=cluster_labels, cmap='tab20c',
                      s=50, alpha=0.6, edgecolors='black', linewidth=0.3)
plt.xlabel(f"PCA 1 ({expl_var[0]:.1%})")
plt.ylabel(f"PCA 2 ({expl_var[1]:.1%})")
plt.title("DBSCAN: Кластеры")
plt.colorbar(scatter, label='Cluster ID')
plt.grid(alpha=0.3)

# Истинные классы
plt.subplot(1, 2, 2)
scatter = plt.scatter(X_2d[:, 0], X_2d[:, 1], c=y_numeric, cmap='RdYlGn_r',
                      s=50, alpha=0.6, edgecolors='black', linewidth=0.3)
plt.xlabel(f"PCA 1 ({expl_var[0]:.1%})")
plt.ylabel(f"PCA 2 ({expl_var[1]:.1%})")
plt.title("Реальные классы (Legal/Malicious)")
cbar = plt.colorbar(scatter)
cbar.set_ticks([0, 1])
cbar.set_ticklabels(['Legal', 'Malicious'])
plt.grid(alpha=0.3)

plt.tight_layout()
plt.savefig("dbscan_final.png", dpi=150)
plt.show()
print("\n✅ График сохранён: dbscan_final.png")

# ========================
# Сохранение результатов
# ========================
np.save("dbscan_labels.npy", cluster_labels)
comp_df.to_csv("dbscan_cluster_composition.csv", index=False)
print("✅ Метки кластеров и состав сохранены")
