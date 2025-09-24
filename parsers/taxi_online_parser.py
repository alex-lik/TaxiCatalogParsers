#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Парсер для taxi-online.kiev.ua
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from taxi_parser import BaseTaxiParser, TaxiService
from bs4 import BeautifulSoup
from typing import List, Optional
import re
import logging

class TaxiOnlineParser(BaseTaxiParser):
    """Парсер для taxi-online.kiev.ua"""

    def __init__(self):
        super().__init__("https://taxi-online.kiev.ua/katalog-taxi/kiev.html")

    def get_services_elements(self, soup: BeautifulSoup) -> List:
        """Получить элементы со службами такси"""
        # Ищем все элементы, содержащие информацию о такси
        services = []

        # Попробуем найти различные селекторы
        possible_selectors = [
            'div.taxi-item',
            'div.service-item',
            'article',
            'div[class*="taxi"]',
            'div[class*="service"]'
        ]

        for selector in possible_selectors:
            elements = soup.select(selector)
            if elements:
                services = elements
                break

        # Если не нашли через селекторы, попробуем найти по содержимому
        if not services:
            # Ищем все div'ы которые содержат телефоны или названия такси
            all_divs = soup.find_all('div')
            for div in all_divs:
                text = div.get_text()
                if re.search(r'\d{3}[-\s]\d{3}[-\s]\d{2}[-\s]\d{2}', text) or 'такси' in text.lower():
                    services.append(div)

        return services

    def parse_service(self, element) -> Optional[TaxiService]:
        """Парсить службу такси из элемента"""
        try:
            text = element.get_text(strip=True)

            # Попытаемся извлечь название
            name = self.extract_name(element)
            if not name:
                return None

            # Извлекаем телефоны
            phones = self.extract_phones(text)

            # Извлекаем описание
            description = self.extract_description(element)

            # Извлекаем сайт (если есть ссылки)
            website = self.extract_website(element)

            service = TaxiService(
                name=name,
                phones=phones,
                website=website,
                description=description,
                source_url=self.base_url
            )

            return service

        except Exception as e:
            logging.error(f"Ошибка при парсинге службы: {e}")
            return None

    def extract_name(self, element) -> Optional[str]:
        """Извлечь название службы"""
        # Ищем заголовки h1-h6
        for tag in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
            header = element.find(tag)
            if header:
                name = self.clean_text(header.get_text())
                if name and 'такси' in name.lower():
                    return name

        # Ищем ссылки с названиями
        links = element.find_all('a')
        for link in links:
            link_text = self.clean_text(link.get_text())
            if link_text and 'такси' in link_text.lower():
                return link_text

        # Ищем strong/b теги
        for tag in ['strong', 'b']:
            strong = element.find(tag)
            if strong:
                name = self.clean_text(strong.get_text())
                if name and 'такси' in name.lower():
                    return name

        # Попробуем найти по классам или атрибутам
        for class_name in ['title', 'name', 'service-name', 'taxi-name']:
            name_elem = element.find(class_=class_name)
            if name_elem:
                return self.clean_text(name_elem.get_text())

        return None

    def extract_phones(self, text: str) -> List[str]:
        """Извлечь номера телефонов"""
        phone_patterns = [
            r'\b\d{3}[-\s]\d{3}[-\s]\d{2}[-\s]\d{2}\b',  # 067-123-45-67
            r'\b\d{3}[-\s]\d{3}[-\s]\d{4}\b',           # 067-123-4567
            r'\b\+380\d{9}\b',                          # +380671234567
            r'\b380\d{9}\b',                            # 380671234567
            r'\b0\d{9}\b',                              # 0671234567
            r'\(\d{3}\)\s*\d{3}[-\s]\d{2}[-\s]\d{2}',  # (067) 123-45-67
        ]

        phones = []
        for pattern in phone_patterns:
            matches = re.findall(pattern, text)
            for match in matches:
                clean_phone = self.clean_phone(match)
                if clean_phone and clean_phone not in phones:
                    phones.append(clean_phone)

        return phones

    def extract_description(self, element) -> Optional[str]:
        """Извлечь описание службы"""
        # Ищем параграфы с описанием
        paragraphs = element.find_all('p')
        for p in paragraphs:
            text = self.clean_text(p.get_text())
            if text and len(text) > 20:  # Описание должно быть достаточно длинным
                return text

        # Если нет параграфов, попробуем взять весь текст
        full_text = self.clean_text(element.get_text())
        if len(full_text) > 50:
            # Уберем телефоны из описания
            description = re.sub(r'\d{3}[-\s]\d{3}[-\s]\d{2}[-\s]\d{2}', '', full_text)
            description = self.clean_text(description)
            if len(description) > 20:
                return description

        return None

    def extract_website(self, element) -> Optional[str]:
        """Извлечь сайт службы"""
        links = element.find_all('a', href=True)
        for link in links:
            href = link['href']
            if href.startswith('http') and 'taxi-online.kiev.ua' not in href:
                return href
        return None

    def get_all_urls(self) -> List[str]:
        """Получить все URL для парсинга с учетом пагинации"""
        urls = []

        # Первая страница - базовый URL
        soup = self.get_page(self.base_url)
        if not soup:
            return [self.base_url]

        urls.append(self.base_url)

        # Ищем информацию о пагинации
        # На taxi-online.kiev.ua пагинация идет с параметром ?start=X, с шагом 10
        # По информации из анализа: ~70 служб, ~10 на странице = ~7 страниц

        # Генерируем URL для всех возможных страниц
        for start in range(10, 80, 10):  # start=10, 20, 30, ..., 70
            paginated_url = f"{self.base_url}?start={start}"
            urls.append(paginated_url)

        # Альтернативный способ - поиск ссылок пагинации в HTML
        pagination_links = soup.find_all('a', href=True)
        for link in pagination_links:
            href = link['href']
            link_text = link.get_text().strip()

            # Ищем ссылки на страницы с параметром start
            if 'start=' in href and href.startswith('/katalog-taxi/'):
                full_url = f"https://taxi-online.kiev.ua{href}"
                if full_url not in urls:
                    urls.append(full_url)
            # Ищем цифровые ссылки (номера страниц)
            elif link_text.isdigit() and int(link_text) <= 10:
                if 'start=' in href:
                    full_url = self.urljoin(self.base_url, href)
                    if full_url not in urls:
                        urls.append(full_url)

        logging.info(f"Найдено {len(urls)} страниц для парсинга")
        return urls[:10]  # Ограничиваем максимум 10 страниц

if __name__ == "__main__":
    parser = TaxiOnlineParser()
    services = parser.parse_all()
    parser.save_to_json("taxi_online_services.json")
    print(f"Найдено {len(services)} служб такси")