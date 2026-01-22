import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.cluster import DBSCAN
from sklearn.neighbors import NearestNeighbors
from sklearn.metrics import silhouette_score

# ============================================================
print("=" * 80)
print("🎯 DBSCAN — КОРРЕКТНЫЙ ПОДБОР ГИПЕРПАРАМЕТРОВ")
print("=" * 80)

# ===================== ЗАГРУЗКА ДАННЫХ ======================
print("\n📚 Загрузка данных...")
X = np.load("X.npy")

print(f"✓ Данные: {X.shape[0]} объектов, {X.shape[1]} признаков")

# ===================== PCA (КЛЮЧЕВОЙ ШАГ) ===================
print("\n🔻 Снижение размерности (PCA)...")

pca = PCA(n_components=20, random_state=42)
X_pca = pca.fit_transform(X)

explained_var = pca.explained_variance_ratio_.sum()
print(f"✓ Размерность после PCA: {X_pca.shape[1]}")
print(f"✓ Объяснённая дисперсия: {explained_var:.2f}")

# ===================== K-DISTANCE GRAPH =====================
print("\n📈 Построение k-distance графика...")

min_samples_for_graph = 10
nn = NearestNeighbors(n_neighbors=min_samples_for_graph)
nn.fit(X_pca)
distances, _ = nn.kneighbors(X_pca)

k_distances = np.sort(distances[:, -1])

plt.figure(figsize=(7, 4))
plt.plot(k_distances)
plt.xlabel("Отсортированные объекты")
plt.ylabel(f"{min_samples_for_graph}-NN расстояние")
plt.title("k-distance graph для выбора eps (DBSCAN)")
plt.grid(alpha=0.3)
plt.tight_layout()
plt.savefig("k_distance_graph.png", dpi=150)
plt.show()

print("✓ График сохранён: k_distance_graph.png")
print("👉 eps выбирается в области излома кривой")

# ===================== ПОДБОР DBSCAN ========================
print("\n🔍 Подбор гиперпараметров DBSCAN...")

eps_values = np.linspace(0.5, 3.0, 15)
min_samples_values = [5, 10, 15]

results = []

for eps in eps_values:
    for min_s in min_samples_values:
        dbscan = DBSCAN(eps=eps, min_samples=min_s, n_jobs=-1)
        labels = dbscan.fit_predict(X_pca)

        n_clusters = len(set(labels)) - (1 if -1 in labels else 0)
        noise_ratio = np.mean(labels == -1)

        # Фильтрация плохих конфигураций
        if n_clusters < 2 or noise_ratio > 0.5:
            continue

        try:
            sil = silhouette_score(
                X_pca[labels != -1],
                labels[labels != -1]
            )
        except:
            continue

        results.append({
            "eps": eps,
            "min_samples": min_s,
            "clusters": n_clusters,
            "noise_ratio": noise_ratio,
            "silhouette": sil
        })

import matplotlib.pyplot as plt
import pandas as pd

df = pd.DataFrame(results)

# Для каждого eps выбираем максимальный Silhouette по min_samples
sil_vs_eps = df.groupby("eps")["silhouette"].max()

plt.figure(figsize=(7, 4))
plt.plot(sil_vs_eps.index, sil_vs_eps.values, marker='o', linestyle='-')
plt.xlabel("eps")
plt.ylabel("Максимальный Silhouette Score")
plt.title("Зависимость максимального Silhouette Score от eps (DBSCAN)")
plt.grid(alpha=0.3)
plt.tight_layout()
plt.savefig("silhouette_vs_eps.png", dpi=150)
plt.show()

print("✓ График Silhouette vs eps сохранён: silhouette_vs_eps.png")


# ===================== РЕЗУЛЬТАТЫ ===========================
print("\n✅ Подбор завершён!")

if not results:
    print("⚠️ DBSCAN не выявил устойчивых кластеров")
    print("👉 Это ожидаемо для высокоразмерных данных")
else:
    df = pd.DataFrame(results)
    df = df.sort_values("silhouette", ascending=False)

    print("\n🏆 ТОП-5 ЛУЧШИХ КОНФИГУРАЦИЙ DBSCAN:")
    for i, row in df.head(5).iterrows():
        print(
            f"\nSilhouette={row['silhouette']:.4f} | "
            f"eps={row['eps']:.2f}, min_samples={int(row['min_samples'])}\n"
            f"Кластеров={int(row['clusters'])}, "
            f"Шум={row['noise_ratio']:.2%}"
        )

    df.to_csv("dbscan_results.csv", index=False)
    print("\n✓ Результаты сохранены: dbscan_results.csv")

print("\n" + "=" * 80)
print("✅ DBSCAN АНАЛИЗ ЗАВЕРШЁН")
print("=" * 80)
