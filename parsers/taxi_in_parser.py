#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Парсер для taxi.in.ua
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

class TaxiInParser(BaseTaxiParser):
    """Парсер для taxi.in.ua"""

    def __init__(self):
        super().__init__("https://taxi.in.ua/place/kyevskaya-oblast/")

    def get_services_elements(self, soup: BeautifulSoup) -> List:
        """Получить элементы со службами такси"""
        # Согласно анализу, службы находятся в <article> с классом w2dc-listing
        services = soup.find_all('article', class_='w2dc-listing')

        if not services:
            # Попробуем альтернативные селекторы
            services = soup.find_all('div', class_='w2dc-listing')

        if not services:
            # Ищем по другим возможным классам
            services = soup.find_all('div', class_=re.compile(r'listing|service|taxi'))

        return services

    def parse_service(self, element) -> Optional[TaxiService]:
        """Парсить службу такси из элемента"""
        try:
            # Извлекаем название
            name = self.extract_name(element)
            if not name:
                return None

            # Извлекаем телефоны
            phones = self.extract_phones(element.get_text())

            # Извлекаем описание
            description = self.extract_description(element)

            # Извлекаем сайт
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
            logging.error(f"Ошибка при парсинге службы taxi.in.ua: {e}")
            return None

    def extract_name(self, element) -> Optional[str]:
        """Извлечь название службы"""
        # Ищем в h2 тегах
        h2_tag = element.find('h2')
        if h2_tag:
            name = self.clean_text(h2_tag.get_text())
            if name:
                return name

        # Ищем в заголовках других уровней
        for tag in ['h1', 'h3', 'h4']:
            header = element.find(tag)
            if header:
                name = self.clean_text(header.get_text())
                if name:
                    return name

        # Ищем в ссылках с классом title или подобными
        title_link = element.find('a', class_=re.compile(r'title|name'))
        if title_link:
            return self.clean_text(title_link.get_text())

        # Ищем первую ссылку
        first_link = element.find('a')
        if first_link:
            link_text = self.clean_text(first_link.get_text())
            if link_text and len(link_text) > 3:
                return link_text

        return None

    def extract_phones(self, text: str) -> List[str]:
        """Извлечь номера телефонов"""
        phone_patterns = [
            r'Phone:\s*(\d{3}\s+\d{3}\s+\d{2}\s+\d{2})',  # Phone: 067 777 0033
            r'Телефон:\s*(\d{3}[-\s]\d{3}[-\s]\d{2}[-\s]\d{2})',
            r'\b\d{3}[-\s]\d{3}[-\s]\d{2}[-\s]\d{2}\b',
            r'\b\d{3}[-\s]\d{3}[-\s]\d{4}\b',
            r'\b\+380\d{9}\b',
            r'\b380\d{9}\b',
            r'\b0\d{9}\b',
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
        # Ищем div с категориями
        categories = element.find('div', class_='w2dc-categories-columns')
        if categories:
            category_text = self.clean_text(categories.get_text())
            if category_text:
                return f"Категория: {category_text}"

        # Ищем параграфы
        paragraphs = element.find_all('p')
        for p in paragraphs:
            text = self.clean_text(p.get_text())
            if text and len(text) > 10:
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
            if href.startswith('http') and 'taxi.in.ua' not in href:
                return href
            # Обрабатываем относительные ссылки
            elif href.startswith('/') and not href.startswith('//'):
                full_url = urljoin('https://taxi.in.ua', href)
                if 'taxi.in.ua' not in full_url:  # Если это внешняя ссылка
                    return full_url

        return None

    def get_all_urls(self) -> List[str]:
        """Получить все URL для парсинга с полной пагинацией"""
        urls = []

        # Первая страница
        urls.append(self.base_url)

        # taxi.in.ua имеет 478 служб по 16 на странице = ~30 страниц
        # URL формат: ?p=2, ?p=3, etc.

        # Получаем первую страницу для анализа
        soup = self.get_page(self.base_url)
        if not soup:
            return urls

        # Ищем информацию о количестве записей
        total_text = soup.get_text()
        total_match = re.search(r'Найдено (\d+) служб', total_text)

        total_services = 478  # По умолчанию
        if total_match:
            total_services = int(total_match.group(1))

        services_per_page = 16
        total_pages = (total_services + services_per_page - 1) // services_per_page

        logging.info(f"Всего служб: {total_services}, страниц: {total_pages}")

        # Генерируем URL для всех страниц
        for page in range(2, min(total_pages + 1, 31)):  # Ограничиваем 30 страниц
            paginated_url = f"{self.base_url}?p={page}"
            urls.append(paginated_url)

        # Также ищем ссылки пагинации в HTML
        pagination_links = soup.find_all('a', href=True)
        for link in pagination_links:
            href = link['href']
            link_text = link.get_text().strip()

            # Ищем ссылки с параметром ?p=
            if '?p=' in href and 'kyevskaya-oblast' in href:
                full_url = urljoin(self.base_url, href)
                if full_url not in urls:
                    urls.append(full_url)
            # Ищем цифровые ссылки (номера страниц)
            elif link_text.isdigit() and int(link_text) <= 30:
                page_num = int(link_text)
                if page_num > 1:  # Первая страница уже добавлена
                    paginated_url = f"{self.base_url}?p={page_num}"
                    if paginated_url not in urls:
                        urls.append(paginated_url)

        logging.info(f"Сгенерировано {len(urls)} страниц для парсинга")
        return urls[:25]  # Ограничиваем максимум 25 страниц

if __name__ == "__main__":
    parser = TaxiInParser()
    services = parser.parse_all()
    parser.save_to_json("taxi_in_services.json")
    print(f"Найдено {len(services)} служб такси")