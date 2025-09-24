#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Финальный парсер catalog.taxiservice.com.ua с промежуточным сохранением
"""

from parsers.catalog_taxiservice_parser import CatalogTaxiServiceParser
import logging
import os
import json

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('final_parser.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

def main():
    """Основная функция парсера"""
    print("Запуск финального парсера catalog.taxiservice.com.ua")
    print("=" * 60)

    # Создаем парсер
    parser = CatalogTaxiServiceParser()

    try:
        # Запускаем парсинг всех страниц
        print("Начинаем парсинг всех доступных страниц...")
        services = parser.parse_all()

        print("\nПарсинг завершен!")
        print(f"Всего найдено служб: {len(services)}")

        # Финальное сохранение в основной файл
        if services:
            parser.save_to_json("catalog_taxiservice_services_final.json")
            print("Данные сохранены в catalog_taxiservice_services_final.json")

        # Проверяем созданные файлы
        print("\nПроверка файлов:")
        temp_file = "catalog_taxiservice_services_temp.json"
        final_file = "catalog_taxiservice_services_final.json"

        for file_path in [temp_file, final_file]:
            if os.path.exists(file_path):
                size = os.path.getsize(file_path)
                print(f"✓ {file_path}: {size} байт")

                # Покажем количество записей
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        print(f"  Записей: {len(data)}")
                except Exception as e:
                    print(f"  Ошибка чтения: {e}")
            else:
                print(f"✗ {file_path}: файл не найден")

    except KeyboardInterrupt:
        print("\nПарсинг прерван пользователем")
        # Сохраняем то, что успели собрать
        if parser.services:
            parser.save_to_json("catalog_taxiservice_services_interrupted.json")
            print("Частичные данные сохранены в catalog_taxiservice_services_interrupted.json")

    except Exception as e:
        print(f"\nОшибка выполнения: {e}")
        logging.error(f"Ошибка выполнения: {e}")

    print("\nПарсер завершен!")
    print("=" * 60)

if __name__ == "__main__":
    main()