#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Парсер для taksico.com.ua
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from taxi_parser import BaseTaxiParser, TaxiService
from bs4 import BeautifulSoup
from typing import List, Optional
import re
import logging
from urllib.parse import urljoin

class TaksicoParser(BaseTaxiParser):
    """Парсер для taksico.com.ua"""

    def __init__(self):
        super().__init__("https://taksico.com.ua/taksi/ko/kiev")

    def get_services_elements(self, soup: BeautifulSoup) -> List:
        """Получить элементы со службами такси"""
        # Ищем элементы с информацией о службах такси
        services = []

        # Попробуем найти различные селекторы
        possible_selectors = [
            'div.taxi-service',
            'div.service-item',
            'div.taxi-item',
            'article',
            'div[class*="taxi"]',
            'div[class*="service"]'
        ]

        for selector in possible_selectors:
            elements = soup.select(selector)
            if elements:
                services = elements
                break

        # Если не нашли через селекторы, попробуем найти элементы, содержащие данные о такси
        if not services:
            all_divs = soup.find_all('div')
            for div in all_divs:
                text = div.get_text()
                # Проверяем, содержит ли элемент телефоны и название такси
                if (re.search(r'\d{3}[-\s]\d{3}[-\s]\d{2}[-\s]\d{2}', text) and
                    ('такси' in text.lower() or 'taxi' in text.lower())):
                    services.append(div)

        return services

    def parse_service(self, element) -> Optional[TaxiService]:
        """Парсить службу такси из элемента"""
        try:
            # Извлекаем название
            name = self.extract_name(element)
            if not name:
                return None

            # Извлекаем телефоны
            text = element.get_text()
            phones = self.extract_phones(text)

            # Извлекаем описание
            description = self.extract_description(element)

            # Извлекаем сайт
            website = self.extract_website(element)

            # Извлекаем тарифы
            prices = self.extract_prices(text)

            service = TaxiService(
                name=name,
                phones=phones,
                website=website,
                prices=prices,
                description=description,
                source_url=self.base_url
            )

            return service

        except Exception as e:
            logging.error(f"Ошибка при парсинге службы taksico.com.ua: {e}")
            return None

    def extract_name(self, element) -> Optional[str]:
        """Извлечь название службы"""
        # Ищем в ссылках
        links = element.find_all('a')
        for link in links:
            link_text = self.clean_text(link.get_text())
            if (link_text and
                ('такси' in link_text.lower() or 'taxi' in link_text.lower()) and
                len(link_text) < 100):  # Исключаем слишком длинные тексты
                return link_text

        # Ищем в заголовках
        for tag in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
            header = element.find(tag)
            if header:
                name = self.clean_text(header.get_text())
                if name and ('такси' in name.lower() or 'taxi' in name.lower()):
                    return name

        # Ищем в strong/b тегах
        for tag in ['strong', 'b']:
            strong = element.find(tag)
            if strong:
                name = self.clean_text(strong.get_text())
                if name and ('такси' in name.lower() or 'taxi' in name.lower()):
                    return name

        return None

    def extract_phones(self, text: str) -> List[str]:
        """Извлечь номера телефонов"""
        phone_patterns = [
            r'Vodafone:\s*(\d{3}[-\s]\d{3}[-\s]\d{2}[-\s]\d{2})',  # Vodafone: 050-123-45-67
            r'Kyivstar:\s*(\d{3}[-\s]\d{3}[-\s]\d{2}[-\s]\d{2})',  # Kyivstar: 067-123-45-67
            r'Life:\s*(\d{3}[-\s]\d{3}[-\s]\d{2}[-\s]\d{2})',      # Life: 093-123-45-67
            r'\b\d{3}[-\s]\d{3}[-\s]\d{2}[-\s]\d{2}\b',            # Общий формат
            r'\b\d{3}[-\s]\d{3}[-\s]\d{4}\b',
            r'\b\+380\d{9}\b',
            r'\b380\d{9}\b',
            r'\b0\d{9}\b',
        ]

        phones = []
        for pattern in phone_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                clean_phone = self.clean_phone(match)
                if clean_phone and clean_phone not in phones:
                    phones.append(clean_phone)

        return phones

    def extract_prices(self, text: str) -> dict:
        """Извлечь информацию о тарифах"""
        prices = {}

        # Паттерны для поиска цен
        price_patterns = {
            'min_order': r'Минимальный заказ[:\s]*(\d+[\d\s]*грн)',
            'city_rate': r'Тариф по городу[:\s]*(\d+[\d\s]*грн/км)',
            'out_city_rate': r'Тариф за город[:\s]*(\d+[\d\s]*грн/км)',
            'waiting_rate': r'Ожидание[:\s]*(\d+[\d\s]*грн/мин)',
        }

        for key, pattern in price_patterns.items():
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                prices[key] = match.group(1)

        return prices

    def extract_description(self, element) -> Optional[str]:
        """Извлечь описание службы"""
        # Ищем параграфы с описанием
        paragraphs = element.find_all('p')
        for p in paragraphs:
            text = self.clean_text(p.get_text())
            if text and len(text) > 20 and 'комментарии' not in text.lower():
                return text

        # Ищем div с описанием
        desc_div = element.find('div', class_=re.compile(r'description|desc|content'))
        if desc_div:
            return self.clean_text(desc_div.get_text())

        return None

    def extract_website(self, element) -> Optional[str]:
        """Извлечь сайт службы"""
        links = element.find_all('a', href=True)
        for link in links:
            href = link['href']
            if href.startswith('http') and 'taksico.com.ua' not in href:
                return href

        return None

    def get_all_urls(self) -> List[str]:
        """Получить все URL для парсинга с полной пагинацией"""
        urls = []

        # Первая страница
        urls.append(self.base_url)

        # Получаем первую страницу для анализа пагинации
        soup = self.get_page(self.base_url)
        if not soup:
            return urls

        # На taksico.com.ua пагинация идет с параметром ?start=X, с шагом 12
        # По анализу: 22 страницы, 12 служб на странице

        # Генерируем URL для всех страниц
        # start=0 (первая страница), start=12, start=24, ...
        for start in range(12, 264, 12):  # 22 страницы * 12 = 264
            paginated_url = f"{self.base_url}?start={start}"
            urls.append(paginated_url)

        # Дополнительно ищем ссылки пагинации в HTML
        pagination_links = soup.find_all('a', href=True)
        for link in pagination_links:
            href = link['href']
            link_text = link.get_text().strip()

            # Ищем ссылки с параметром ?start=
            if '?start=' in href and '/taksi/ko/kiev' in href:
                full_url = urljoin(self.base_url, href)
                if full_url not in urls:
                    urls.append(full_url)
            # Ищем цифровые ссылки (номера страниц)
            elif link_text.isdigit() and int(link_text) <= 25:
                page_num = int(link_text)
                if page_num > 1:  # Первая страница уже добавлена
                    start_param = (page_num - 1) * 12
                    paginated_url = f"{self.base_url}?start={start_param}"
                    if paginated_url not in urls:
                        urls.append(paginated_url)
            # Ищем ссылку "Вперёд"
            elif 'вперёд' in link_text.lower() or 'next' in link_text.lower():
                if 'start=' in href:
                    full_url = urljoin(self.base_url, href)
                    if full_url not in urls:
                        urls.append(full_url)

        logging.info(f"Сгенерировано {len(urls)} страниц для парсинга")
        return urls[:20]  # Ограничиваем максимум 20 страниц

if __name__ == "__main__":
    parser = TaksicoParser()
    services = parser.parse_all()
    parser.save_to_json("taksico_services.json")
    print(f"Найдено {len(services)} служб такси")