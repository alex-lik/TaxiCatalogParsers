#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Тестовый скрипт для проверки работы парсера с промежуточным сохранением
"""

from parsers.catalog_taxiservice_parser import CatalogTaxiServiceParser
import logging
import os

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('parser_test.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

def test_parser():
    """Тестирование парсера с промежуточным сохранением"""
    print("Запуск тестового парсера catalog.taxiservice.com.ua")
    print("=" * 60)

    # Создаем парсер
    parser = CatalogTaxiServiceParser()

    # Получаем список URL для парсинга
    urls = parser.get_all_urls()
    print(f"Найдено {len(urls)} страниц для парсинга")

    # Тестируем только первые 3 страницы для демонстрации
    test_urls = urls[:3]
    print(f"Будем тестировать на {len(test_urls)} страницах")

    for i, url in enumerate(test_urls, 1):
        print(f"\nПарсинг страницы {i}/{len(test_urls)}: {url}")

        try:
            # Парсим страницу
            page_services = parser.parse_page(url)
            services_count = len(page_services) if page_services else 0
            print(f"Найдено {services_count} служб на странице")

            if page_services:
                # Покажем первые 2 службы
                for j, service in enumerate(page_services[:2], 1):
                    print(f"   {j}. {service.name}")
                    if service.phones:
                        print(f"      Телефоны: {', '.join(service.phones[:2])}")

            # Проверяем, нужно ли сохранить батч
            if len(parser.services) >= parser.batch_size:
                print(f"Сохранение батча ({len(parser.services)} служб)")
                parser.save_batch()

                # Проверяем, создался ли файл
                temp_file = "catalog_taxiservice_services_temp.json"
                if os.path.exists(temp_file):
                    file_size = os.path.getsize(temp_file)
                    print(f"Создан файл: {temp_file} ({file_size} байт)")
                else:
                    print("Файл не создан")

        except Exception as e:
            print(f"Ошибка при парсинге страницы {url}: {e}")

    # Финальное сохранение
    if parser.services:
        print(f"\nФинальное сохранение ({len(parser.services)} служб)")
        parser.save_batch()

    # Проверяем итоговые файлы
    print("\nРезультаты:")
    temp_file = "catalog_taxiservice_services_temp.json"
    if os.path.exists(temp_file):
        file_size = os.path.getsize(temp_file)
        print(f"Промежуточный файл: {temp_file} ({file_size} байт)")
    else:
        print("Промежуточный файл не найден")

    final_file = "catalog_taxiservice_services.json"
    if os.path.exists(final_file):
        file_size = os.path.getsize(final_file)
        print(f"Финальный файл: {final_file} ({file_size} байт)")
    else:
        print("Финальный файл не найден")

    print("\nТест завершен!")
    print("=" * 60)

if __name__ == "__main__":
    test_parser()