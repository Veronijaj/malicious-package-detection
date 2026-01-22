import json

# Загружаем malware.json
with open("malware.json", "r", encoding="utf-8") as f:
    data = json.load(f)

print(f"📊 Исходно пакетов: {len(data)}")

# Словарь для отслеживания уникальных пакетов
seen_packages = {}
unique_data = []

for entry in data:
    package_name = entry.get("package")
    
    if package_name not in seen_packages:
        # Первое появление пакета - добавляем
        seen_packages[package_name] = entry
        unique_data.append(entry)
    else:
        # Пакет уже встречался - пропускаем
        print(f"⏭️  Пропущен дубликат: {package_name}")

print(f"\n✅ После удаления дубликатов: {len(unique_data)}")
print(f"❌ Удалено дубликатов: {len(data) - len(unique_data)}")

# Сохраняем обратно в malware.json
with open("malware.json", "w", encoding="utf-8") as f:
    json.dump(unique_data, f, ensure_ascii=False, indent=4)

print(f"\n💾 Файл malware.json обновлен!")