#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Парсер для taxiukraine.com.ua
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

class TaxiUkraineParser(BaseTaxiParser):
    """Парсер для taxiukraine.com.ua"""

    def __init__(self):
        super().__init__("https://taxiukraine.com.ua/kyiv")

    def get_services_elements(self, soup: BeautifulSoup) -> List:
        """Получить элементы со службами такси"""
        services = []

        # Согласно анализу, службы находятся в слайдере с ID #rec589881717
        slider_section = soup.find('div', id='rec589881717')
        if slider_section:
            # Ищем элементы внутри слайдера
            services = slider_section.find_all('div', class_=re.compile(r'card|item|service'))

        # Если не нашли в слайдере, попробуем другие селекторы
        if not services:
            possible_selectors = [
                'div.taxi-card',
                'div.service-card',
                'div.taxi-item',
                'div.service-item',
                'div[class*="taxi"]',
                'div[class*="service"]'
            ]

            for selector in possible_selectors:
                elements = soup.select(selector)
                if elements:
                    services = elements
                    break

        # Поиск через текстовое содержимое
        if not services:
            all_divs = soup.find_all('div')
            for div in all_divs:
                text = div.get_text()
                # Ищем div'ы которые содержат названия такси и цены
                if (('такси' in text.lower() or 'taxi' in text.lower()) and
                    ('грн' in text.lower() or 'від' in text.lower()) and
                    len(text.strip()) > 10 and len(text.strip()) < 200):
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
            logging.error(f"Ошибка при парсинге службы taxiukraine.com.ua: {e}")
            return None

    def extract_name(self, element) -> Optional[str]:
        """Извлечь название службы"""
        # Ищем в заголовках
        for tag in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
            header = element.find(tag)
            if header:
                name = self.clean_text(header.get_text())
                if name:
                    return name

        # Ищем в strong/b тегах
        for tag in ['strong', 'b']:
            strong = element.find(tag)
            if strong:
                name = self.clean_text(strong.get_text())
                if name:
                    return name

        # Ищем в ссылках
        links = element.find_all('a')
        for link in links:
            link_text = self.clean_text(link.get_text())
            if (link_text and len(link_text) > 2 and len(link_text) < 50):
                return link_text

        # Попробуем извлечь из текста элемента (первая строка)
        text_lines = element.get_text().strip().split('\n')
        for line in text_lines:
            line = self.clean_text(line)
            if (line and len(line) > 2 and len(line) < 50 and
                not re.match(r'^від \d+', line.lower()) and  # Не начинается с цены
                not re.match(r'^\d{3}[-\s]\d{3}', line)):    # Не является телефоном
                return line

        return None

    def extract_phones(self, text: str) -> List[str]:
        """Извлечь номера телефонов"""
        phone_patterns = [
            r'\b\d{3}-\d{3}-\d{2}-\d{2}\b',  # 093-500-00-25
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

    def extract_prices(self, text: str) -> dict:
        """Извлечь информацию о тарифах"""
        prices = {}

        # Паттерны для поиска цен
        price_patterns = {
            'from_price': r'від (\d+) грн',  # від 70 грн.
            'base_price': r'(\d+) грн',      # 55 грн.
        }

        for key, pattern in price_patterns.items():
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                prices[key] = match.group(1) + ' грн'

        return prices

    def extract_description(self, element) -> Optional[str]:
        """Извлечь описание службы"""
        text = element.get_text()

        # Ищем ключевые слова для описания
        description_keywords = ['економік', 'economy', 'гарне', 'good', 'класс', 'app', 'приложение']

        text_lines = text.strip().split('\n')
        for line in text_lines:
            line = self.clean_text(line)
            if line and len(line) > 5:
                for keyword in description_keywords:
                    if keyword in line.lower():
                        return line

        # Если нет специального описания, попробуем найти любую подходящую строку
        for line in text_lines:
            line = self.clean_text(line)
            if (line and len(line) > 10 and len(line) < 100 and
                'грн' not in line and
                not re.match(r'\d{3}[-\s]\d{3}', line)):
                return line

        return None

    def extract_website(self, element) -> Optional[str]:
        """Извлечь сайт службы"""
        links = element.find_all('a', href=True)
        for link in links:
            href = link['href']
            if href.startswith('http') and 'taxiukraine.com.ua' not in href:
                return href

        return None

    def get_all_urls(self) -> List[str]:
        """Получить все URL для парсинга с разными категориями"""
        urls = []

        # Первая страница - основная
        urls.append(self.base_url)

        # На taxiukraine.com.ua услуги разделены по категориям
        # Добавляем страницы разных категорий
        category_urls = [
            f"{self.base_url}/economic",      # Эконом
            f"{self.base_url}/comfort",       # Комфорт
            f"{self.base_url}/business",      # Бизнес
            f"{self.base_url}/premium",       # Премиум
            f"{self.base_url}/delivery",      # Доставка
        ]

        for url in category_urls:
            urls.append(url)

        # Получаем первую страницу для поиска дополнительных ссылок
        soup = self.get_page(self.base_url)
        if soup:
            # Ищем все ссылки связанные с Киевом
            all_links = soup.find_all('a', href=True)
            for link in all_links:
                href = link['href']
                link_text = link.get_text().strip()

                # Ищем ссылки на разные категории или страницы Киева
                if (('kiev' in href.lower() or 'kyiv' in href.lower() or
                     'киев' in href.lower() or 'київ' in href.lower()) and
                    href != self.base_url):

                    full_url = urljoin(self.base_url, href)
                    if full_url not in urls and 'taxiukraine.com.ua' in full_url:
                        urls.append(full_url)

                # Ищем ссылки на пагинацию или дополнительные разделы
                elif (re.match(r'^\d+$', link_text) or
                      'page' in href.lower() or
                      'показать' in link_text.lower() or
                      'ещё' in link_text.lower() or
                      'больше' in link_text.lower()):

                    full_url = urljoin(self.base_url, href)
                    if full_url not in urls and 'taxiukraine.com.ua' in full_url:
                        urls.append(full_url)

        # Убираем дубликаты
        unique_urls = list(dict.fromkeys(urls))

        logging.info(f"Сгенерировано {len(unique_urls)} страниц для парсинга")
        return unique_urls[:8]  # Ограничиваем максимум 8 страниц

if __name__ == "__main__":
    parser = TaxiUkraineParser()
    services = parser.parse_all()
    parser.save_to_json("taxiukraine_services.json")
    print(f"Найдено {len(services)} служб такси")