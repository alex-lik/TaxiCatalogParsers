#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Простой тест сохранения данных
"""

from parsers.catalog_taxiservice_parser import CatalogTaxiServiceParser
from taxi_parser import TaxiService
import json
import os

def test_save():
    print("Test save functionality")
    print("=" * 40)

    # Создаем парсер
    parser = CatalogTaxiServiceParser()

    # Создаем тестовую службу
    test_service = TaxiService(
        name='Test Taxi Service',
        phones=['123-456-789', '987-654-321'],
        website='https://test.com',
        source_url='https://catalog.taxiservice.com.ua/test'
    )

    # Добавляем в список
    parser.services.append(test_service)
    print(f"Added service: {test_service.name}")

    # Сохраняем
    parser.save_batch()
    print("Batch saved")

    # Проверяем файл
    temp_file = "catalog_taxiservice_services_temp.json"
    if os.path.exists(temp_file):
        file_size = os.path.getsize(temp_file)
        print(f"File created: {temp_file} ({file_size} bytes)")

        # Читаем содержимое
        try:
            with open(temp_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                print(f"Records in file: {len(data)}")
                if data:
                    record = data[0]
                    print(f"First record name: {record.get('name', 'N/A')}")
                    print(f"Phones: {record.get('phones', [])}")
        except Exception as e:
            print(f"Error reading file: {e}")
    else:
        print("File not found")

    print("Test completed")

if __name__ == "__main__":
    test_save()