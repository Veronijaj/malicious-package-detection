import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
import matplotlib.pyplot as plt

# Загрузка данных
X = np.load("X.npy")
y_true = pd.read_csv("y_true.csv")["label"].values

print("=" * 70)
print("ГЛУБОКИЙ АНАЛИЗ ДАННЫХ")
print("=" * 70)

# Базовая статистика
print(f"\n📊 БАЗОВАЯ СТАТИСТИКА:")
print(f"   Образцов: {X.shape[0]}")
print(f"   Признаков: {X.shape[1]}")
print(f"   Памяти: {X.nbytes / 1024 / 1024:.1f} MB")

# Проверка на NaN и Inf
print(f"\n🔍 ПРОВЕРКА КАЧЕСТВА:")
print(f"   NaN значений: {np.isnan(X).sum()}")
print(f"   Inf значений: {np.isinf(X).sum()}")
print(f"   Нулевых строк: {(X == 0).all(axis=1).sum()}")

# Статистика по значениям
print(f"\n📈 СТАТИСТИКА ЗНАЧЕНИЙ:")
print(f"   Min: {X.min():.3f}")
print(f"   Max: {X.max():.3f}")
print(f"   Mean: {X.mean():.3f}")
print(f"   Std: {X.std():.3f}")
print(f"   Медиана: {np.median(X):.3f}")

# Спарсность (сколько нулей)
sparsity = (X == 0).sum() / X.size * 100
print(f"   Спарсность: {sparsity:.1f}% нулей")

# Распределение по классам
print(f"\n📊 РАСПРЕДЕЛЕНИЕ ПО КЛАССАМ:")
for cls in np.unique(y_true):
    count = (y_true == cls).sum()
    pct = count / len(y_true) * 100
    print(f"   {cls:10s}: {count:3d} ({pct:.1f}%)")

# Различия между классами
print(f"\n🔬 РАЗЛИЧИЯ МЕЖДУ КЛАССАМИ:")
legal_mask = y_true == 'legal'
malicious_mask = y_true == 'malicious'

X_legal = X[legal_mask]
X_malicious = X[malicious_mask]

print(f"   Legal:")
print(f"      Mean: {X_legal.mean():.3f}, Std: {X_legal.std():.3f}")
print(f"      Min: {X_legal.min():.3f}, Max: {X_legal.max():.3f}")

print(f"   Malicious:")
print(f"      Mean: {X_malicious.mean():.3f}, Std: {X_malicious.std():.3f}")
print(f"      Min: {X_malicious.min():.3f}, Max: {X_malicious.max():.3f}")

# PCA анализ
print(f"\n📉 PCA АНАЛИЗ:")
scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

pca_full = PCA()
pca_full.fit(X_scaled)

# Сколько компонент нужно для 90% дисперсии
cumsum = np.cumsum(pca_full.explained_variance_ratio_)
n_components_90 = np.argmax(cumsum >= 0.90) + 1
print(f"   Компонент для 90% дисперсии: {n_components_90} из {X.shape[1]}")

print(f"   Первые 10 компонент:")
for i in range(min(10, len(pca_full.explained_variance_ratio_))):
    print(f"      PC{i+1}: {pca_full.explained_variance_ratio_[i]:.4f} ({cumsum[i]:.4f} сумма)")

# Корреляция между классами
print(f"\n🔗 СРЕДНИЕ РАЗЛИЧИЯ:")
mean_legal = X_legal.mean(axis=0)
mean_malicious = X_malicious.mean(axis=0)
diff = np.abs(mean_legal - mean_malicious)
print(f"   Среднее различие: {diff.mean():.3f}")
print(f"   Max различие: {diff.max():.3f} (feature {diff.argmax()})")
print(f"   Top-5 различающихся признаков:")
top_indices = np.argsort(diff)[-5:][::-1]
for i, idx in enumerate(top_indices, 1):
    print(f"      {i}. Feature {idx}: {diff[idx]:.3f}")

# Дублирование данных
print(f"\n⚠️  ДУБЛИРОВАНИЕ:")
unique_rows = len(np.unique(X, axis=0))
print(f"   Уникальных строк: {unique_rows} из {X.shape[0]}")
print(f"   Дублей: {X.shape[0] - unique_rows}")

# Визуализация компонент
print(f"\n📊 СОЗДАНИЕ ВИЗУАЛИЗАЦИИ...")
fig, axes = plt.subplots(2, 2, figsize=(14, 10))

# График 1: Первые 2 PCA компоненты
pca2 = PCA(n_components=2)
X_2d = pca2.fit_transform(X_scaled)
label_map = {'malicious': 1, 'legal': 0}
y_numeric = np.array([label_map[label] for label in y_true])

scatter = axes[0, 0].scatter(X_2d[:, 0], X_2d[:, 1], c=y_numeric, cmap='RdYlGn_r', s=50, alpha=0.6)
axes[0, 0].set_xlabel(f"PC1 ({pca2.explained_variance_ratio_[0]:.1%})")
axes[0, 0].set_ylabel(f"PC2 ({pca2.explained_variance_ratio_[1]:.1%})")
axes[0, 0].set_title("Первые 2 компоненты PCA")
plt.colorbar(scatter, ax=axes[0, 0])

# График 2: Объяснённая дисперсия
axes[0, 1].plot(cumsum[:50])
axes[0, 1].axhline(y=0.90, color='r', linestyle='--', label='90%')
axes[0, 1].set_xlabel("Компонент")
axes[0, 1].set_ylabel("Накопленная дисперсия")
axes[0, 1].set_title("Объяснённая дисперсия PCA")
axes[0, 1].legend()
axes[0, 1].grid(True, alpha=0.3)

# График 3: Распределение средних значений
axes[1, 0].hist(mean_legal, bins=30, alpha=0.5, label='Legal')
axes[1, 0].hist(mean_malicious, bins=30, alpha=0.5, label='Malicious')
axes[1, 0].set_xlabel("Среднее значение признака")
axes[1, 0].set_ylabel("Количество признаков")
axes[1, 0].set_title("Распределение средних значений по классам")
axes[1, 0].legend()

# График 4: Различия между классами
axes[1, 1].hist(diff, bins=30)
axes[1, 1].set_xlabel("Абсолютное различие")
axes[1, 1].set_ylabel("Количество признаков")
axes[1, 1].set_title("Различия между классами (mean difference)")

plt.tight_layout()
plt.savefig("data_analysis.png", dpi=150)
print(f"   ✅ График сохранён в data_analysis.png")
plt.close()

print("\n" + "=" * 70)
print("✅ АНАЛИЗ ЗАВЕРШЕН")
print("=" * 70)