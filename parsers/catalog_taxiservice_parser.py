#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Парсер для catalog.taxiservice.com.ua
"""

import sys
import os
import requests
import hashlib
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from taxi_parser import BaseTaxiParser, TaxiService
from bs4 import BeautifulSoup
from typing import List, Optional, Dict
import re
import logging
import json
import time
from urllib.parse import urljoin

class CatalogTaxiServiceParser(BaseTaxiParser):
    """Парсер для catalog.taxiservice.com.ua"""

    def __init__(self):
        super().__init__("https://catalog.taxiservice.com.ua/")
        self.processed_urls = set()  # Для отслеживания обработанных URL
        self.city_results = {}  # Для хранения результатов по городам
        self.batch_size = 5  # Сохранять каждые 5 служб для более частого сохранения

        # Словарь для определения города по URL
        self.city_mapping = {
            'taxi-kiev': 'Киев',
            'taxi-vinnitsa': 'Винница',
            'taxi-dnepr': 'Днепр',
            'taxi-zhitomir': 'Житомир',
            'taxi-zaporozhe': 'Запорожье',
            'taxi-ivano-frankovsk': 'Ивано-Франковск',
            'taxi-kropivnitskiy': 'Кропивницкий',
            'taxi-lutsk': 'Луцк',
            'taxi-lvov': 'Львов',
            'taxi-nikolaev': 'Николаев',
            'taxi-odessa': 'Одесса',
            'taxi-poltava': 'Полтава',
            'taxi-rovno': 'Ровно',
            'taxi-sumyi': 'Сумы',
            'taxi-ternopol': 'Тернополь',
            'taxi-uzhgorod': 'Ужгород',
            'taxi-harkov': 'Харьков',
            'taxi-herson': 'Херсон',
            'taxi-hmelnitskiy': 'Хмельницкий',
            'taxi-cherkassyi': 'Черкассы',
            'taxi-chernigov': 'Чернигов',
            'taxi-chernovtsyi': 'Черновцы',
            'taxi-avdeevka': 'Авдеевка',
            'taxi-akymovka': 'Акимовка'
        }

        # Директория для сохранения логотипов
        self.logos_dir = "results/logos"
        # Создаем директорию для логотипов, если её нет
        os.makedirs(self.logos_dir, exist_ok=True)

    def download_logo(self, logo_url: str, service_name: str) -> Optional[str]:
        """Скачать логотип и вернуть путь к локальному файлу"""
        try:
            if not logo_url:
                return None

            # Генерируем уникальное имя файла
            url_hash = hashlib.md5(logo_url.encode()).hexdigest()[:8]
            clean_name = re.sub(r'[^\w\s-]', '', service_name).strip()
            clean_name = re.sub(r'[-\s]+', '_', clean_name)
            filename = f"{clean_name}_{url_hash}.jpg"
            local_path = os.path.join(self.logos_dir, filename)

            # Если файл уже существует, возвращаем путь
            if os.path.exists(local_path):
                return local_path

            # Скачиваем изображение
            response = self.session.get(logo_url, timeout=10)
            response.raise_for_status()

            # Сохраняем файл
            with open(local_path, 'wb') as f:
                f.write(response.content)

            logging.info(f"Скачан логотип: {filename}")
            # Возвращаем относительный путь для портативности
            return os.path.relpath(local_path)

        except Exception as e:
            logging.error(f"Ошибка при скачивании логотипа {logo_url}: {e}")
            return None

    def get_services_elements(self, soup: BeautifulSoup) -> List:
        """Получить элементы со службами такси на странице города"""
        services = []

        # Ищем элементы с карточками служб такси
        # Основные селекторы для служб на странице города
        service_selectors = [
            'div.blog-card',
            'div.taxi-card',
            'div.service-card',
            'div.taxi-item',
            'div.service-item',
            'article.taxi',
            'article.service',
            'div[class*="taxi"]',
            'div[class*="service"]',
            'div[data-taxi]',
            '.aditem',
            '.item',
            '.card'
        ]

        for selector in service_selectors:
            elements = soup.select(selector)
            if elements:
                services = elements
                logging.info(f"Найдено {len(services)} элементов по селектору {selector}")
                break

        # Если стандартные селекторы не работают, ищем элементы с телефонами
        if not services:
            all_divs = soup.find_all('div')
            for div in all_divs:
                text = div.get_text()
                # Ищем div'ы с телефонами и названиями служб
                if (re.search(r'\d{3}[-\s]\d{3}[-\s]\d{2}[-\s]\d{2}', text) and
                    ('такси' in text.lower() or 'taxi' in text.lower())):
                    services.append(div)

        # Также ищем через таблицы, если данные представлены в табличном виде
        if not services:
            table_rows = soup.find_all('tr')
            for row in table_rows:
                text = row.get_text()
                if ('такси' in text.lower() or 'taxi' in text.lower()) and len(text.strip()) > 10:
                    services.append(row)

        logging.info(f"Всего найдено {len(services)} элементов для парсинга")
        return services

    def save_batch(self):
        """Сохранить текущий батч данных в файл"""
        if self.services:
            try:
                # Сохраняем в промежуточный файл
                temp_filename = "catalog_taxiservice_services_temp.json"
                data = []
                for service in self.services:
                    data.append({
                        'name': service.name,
                        'phones': service.phones,
                        'website': service.website,
                        'prices': service.prices,
                        'description': service.description,
                        'source_url': service.source_url,
                        'city': service.city,
                        'logo': service.logo,
                        'min_order': service.min_order,
                        'waiting_rate': service.waiting_rate,
                        'city_km_rate': service.city_km_rate,
                        'out_city_km_rate': service.out_city_km_rate,
                        'order_online_link': service.order_online_link,
                        'download_app_link': service.download_app_link,
                        'fleet': service.fleet,
                        'payment_methods': service.payment_methods,
                        'services': service.services,
                        'car_delivery': service.car_delivery,
                        'advance_booking': service.advance_booking,
                        'sober_driver': service.sober_driver,
                        'intercity_transport': service.intercity_transport,
                        'air_conditioning': service.air_conditioning,
                        'about_company': service.about_company
                    })

                with open(temp_filename, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)

                logging.info(f"Сохранено {len(self.services)} служб в промежуточный файл")
            except Exception as e:
                logging.error(f"Ошибка при сохранении батча: {e}")

    def parse_service(self, element, city_name: str = None) -> Optional[TaxiService]:
        """Парсить службу такси из элемента на странице города"""
        try:
            # Сначала ищем ссылку на детальную страницу внутри элемента
            detail_link = element.find('a', href=True)
            if detail_link:
                href = detail_link.get('href')
                if href and ('/taxi-' in href or href.startswith('/')):
                    # Это ссылка на детальную страницу
                    detail_url = urljoin(self.base_url, href)

                    # Проверяем, не обрабатывали ли уже эту страницу
                    if detail_url in self.processed_urls:
                        logging.debug(f"URL уже обработан: {detail_url}")
                        return None

                    self.processed_urls.add(detail_url)
                    service = self.parse_detail_page(detail_url, city_name)
                    return service

            # Если ссылки нет, парсим как обычно из элемента списка
            # Извлекаем название
            name = self.extract_name(element)
            if not name or name == "Найти такси":  # Пропускаем элементы поиска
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
                source_url=self.base_url,
                city=city_name
            )

            return service

        except Exception as e:
            logging.error(f"Ошибка при парсинге службы catalog.taxiservice.com.ua: {e}")
            return None

    def get_city_pages(self) -> List[str]:
        """Найти все страницы с такси по городам"""
        city_pages = []

        # Используем маппинг городов для создания правильных URL
        for city_key in self.city_mapping.keys():
            city_url = urljoin(self.base_url, f"/{city_key}")
            city_pages.append(city_url)

        logging.info(f"Сгенерировано {len(city_pages)} городских страниц")
        return city_pages

    def parse_all(self) -> Dict[str, List[TaxiService]]:
        """Парсить все города с такси по отдельности"""
        self.city_results = {}
        self.processed_urls = set()

        # Находим все городские страницы
        city_pages = self.get_city_pages()

        for city_url in city_pages:
            city_name = self.get_city_from_url(city_url)
            if not city_name:
                logging.warning(f"Не удалось определить город для URL: {city_url}")
                continue

            logging.info(f"Парсинг города: {city_name}")

            # Парсим текущий город
            city_services = self.parse_city(city_url, city_name)
            if city_services:
                self.city_results[city_name] = city_services

            # Сохраняем результаты по городу
            self.save_city_results(city_name, city_services)

            time.sleep(1)  # Пауза между городами

        # Сохраняем все результаты
        self.save_all_results()

        logging.info(f"Всего обработано городов: {len(self.city_results)}")
        total_services = sum(len(services) for services in self.city_results.values())
        logging.info(f"Всего найдено служб: {total_services}")

        return self.city_results

    def parse_city(self, city_url: str, city_name: str) -> List[TaxiService]:
        """Парсить один город"""
        city_services = []

        # Получаем все страницы для текущего города
        city_page_urls = self.get_city_urls(city_url)

        for i, page_url in enumerate(city_page_urls):
            logging.info(f"Парсинг страницы {i+1}/{len(city_page_urls)} для города {city_name}")

            page_services = self.parse_city_page(page_url, city_name)
            if page_services:
                city_services.extend(page_services)

            time.sleep(1)  # Пауза между запросами

        return city_services

    def parse_city_page(self, page_url: str, city_name: str) -> List[TaxiService]:
        """Парсить одну страницу города"""
        soup = self.get_page(page_url)
        if not soup:
            return []

        services = []
        elements = self.get_services_elements(soup)

        for element in elements:
            service = self.parse_service(element, city_name)
            if service:
                services.append(service)
                logging.info(f"Найдена служба в {city_name}: {service.name}")

        return services

    def get_city_urls(self, city_base_url: str) -> List[str]:
        """Получить все URL для парсинга одного города"""
        urls = [city_base_url]

        # Получаем первую страницу для определения пагинации
        soup = self.get_page(city_base_url)
        if soup:
            # Ищем ссылки пагинации в HTML
            pagination_selectors = [
                'div.pagination a',
                'nav.pagination a',
                'ul.pagination a',
                'div.pager a',
                '.page-numbers a',
                '.djrv_pagination_link'
            ]

            for selector in pagination_selectors:
                page_links = soup.select(selector)
                if page_links:
                    for link in page_links:
                        href = link.get('href')
                        if isinstance(href, str) and href != '#':
                            full_url = urljoin(city_base_url, href)
                            if full_url not in urls and 'taxiservice.com.ua' in full_url:
                                urls.append(full_url)

        # Если не нашли пагинацию, используем стандартный формат ?start=X
        if len(urls) == 1:
            # Для Киева по вашему примеру: start=11, start=22, start=33 и т.д.
            max_start = 264  # По вашему примеру в Киеве 264 службы, 24 страницы по 11 служб
            for start in range(11, max_start, 11):
                paginated_url = f"{city_base_url}?start={start}"
                urls.append(paginated_url)

        # Убираем дубликаты
        unique_urls = list(dict.fromkeys(urls))
        logging.info(f"Сгенерировано {len(unique_urls)} страниц для города {city_base_url}")
        return unique_urls

    def extract_name(self, element) -> Optional[str]:
        """Извлечь название службы"""
        # Ищем в заголовках
        for tag in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
            header = element.find(tag)
            if header:
                name = self.clean_text(header.get_text())
                if name:
                    return name

        # Ищем в ссылках
        links = element.find_all('a')
        for link in links:
            link_text = self.clean_text(link.get_text())
            if (link_text and
                ('такси' in link_text.lower() or 'taxi' in link_text.lower()) and
                len(link_text) < 100):
                return link_text

        # Ищем в strong/b тегах
        for tag in ['strong', 'b']:
            strong = element.find(tag)
            if strong:
                name = self.clean_text(strong.get_text())
                if name and ('такси' in name.lower() or 'taxi' in name.lower()):
                    return name

        # Для табличных данных - берем первую ячейку
        if element.name == 'tr':
            first_cell = element.find('td')
            if first_cell:
                name = self.clean_text(first_cell.get_text())
                if name and len(name) > 2:
                    return name

        # Ищем по классам
        for class_name in ['title', 'name', 'service-name', 'taxi-name']:
            name_elem = element.find(class_=class_name)
            if name_elem:
                return self.clean_text(name_elem.get_text())

        return None

    def extract_phones(self, text: str) -> List[str]:
        """Извлечь номера телефонов"""
        phone_patterns = [
            r'\b\d{3}[-\s]\d{3}[-\s]\d{2}[-\s]\d{2}\b',
            r'\b\d{3}[-\s]\d{3}[-\s]\d{4}\b',
            r'\b\+380\d{9}\b',
            r'\b380\d{9}\b',
            r'\b0\d{9}\b',
            r'\(\d{3}\)\s*\d{3}[-\s]\d{2}[-\s]\d{2}',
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
            'base_rate': r'Базовый тариф[:\s]*(\d+[\d\s]*грн)',
            'min_order': r'Минимальный заказ[:\s]*(\d+[\d\s]*грн)',
            'city_rate': r'По городу[:\s]*(\d+[\d\s]*грн)',
            'waiting_rate': r'Ожидание[:\s]*(\d+[\d\s]*грн)',
        }

        for key, pattern in price_patterns.items():
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                prices[key] = match.group(1)

        return prices

    def extract_description(self, element) -> Optional[str]:
        """Извлечь описание службы"""
        # Ищем параграфы
        paragraphs = element.find_all('p')
        for p in paragraphs:
            text = self.clean_text(p.get_text())
            if text and len(text) > 15:
                return text

        # Ищем div с описанием
        desc_selectors = [
            'div.description',
            'div.desc',
            'div.content',
            'div.info'
        ]

        for selector in desc_selectors:
            desc_elem = element.select_one(selector)
            if desc_elem:
                return self.clean_text(desc_elem.get_text())

        # Для табличных данных
        if element.name == 'tr':
            cells = element.find_all('td')
            if len(cells) > 2:  # Если есть несколько колонок
                for i, cell in enumerate(cells[1:], 1):  # Пропускаем первую (название)
                    text = self.clean_text(cell.get_text())
                    if text and len(text) > 10:
                        return text

        return None

    def extract_website(self, element) -> Optional[str]:
        """Извлечь сайт службы"""
        links = element.find_all('a', href=True)
        for link in links:
            href = link['href']
            if href.startswith('http') and 'catalog.taxiservice.com.ua' not in href:
                return href
            # Для относительных ссылок
            elif href.startswith('/') and not href.startswith('//'):
                full_url = urljoin('https://catalog.taxiservice.com.ua', href)
                if 'catalog.taxiservice.com.ua' not in full_url:
                    return full_url

        return None

    # Методы для парсинга детальной страницы

    def extract_detail_name(self, soup: BeautifulSoup) -> Optional[str]:
        """Извлечь название службы из детальной страницы"""
        # Ищем h1 с названием
        title_elem = soup.select_one('h1.aditem_title-item')
        if title_elem:
            return self.clean_text(title_elem.get_text())

        # Альтернативные селекторы
        title_selectors = ['h1', '.aditem_title', '.service-title']
        for selector in title_selectors:
            title_elem = soup.select_one(selector)
            if title_elem:
                return self.clean_text(title_elem.get_text())

        return None

    def extract_detail_phones(self, soup: BeautifulSoup) -> List[str]:
        """Извлечь телефоны из детальной страницы"""
        phones = []

        # Ищем контакты в блоке aditem_contacts-box
        contact_links = soup.select('a.aditem_contact-link')
        for link in contact_links:
            href = link.get('href', '')
            if isinstance(href, str) and href.startswith('tel:'):
                phone = href.replace('tel:', '')
                clean_phone = self.clean_phone(phone)
                if clean_phone and clean_phone not in phones:
                    phones.append(clean_phone)

        # Также ищем в тексте
        text = soup.get_text()
        phones.extend(self.extract_phones(text))

        return phones

    def extract_detail_website(self, soup: BeautifulSoup) -> Optional[str]:
        """Извлечь сайт из детальной страницы"""
        # Ищем ссылки, которые не ведут на catalog.taxiservice.com.ua
        links = soup.find_all('a', href=True)
        for link in links:
            href = link['href']
            if href.startswith('http') and 'catalog.taxiservice.com.ua' not in href:
                return href
        return None

    def extract_detail_prices(self, soup: BeautifulSoup) -> dict:
        """Извлечь цены из детальной страницы"""
        prices = {}

        # Ищем основные тарифы в aditem_main-tarif-item
        tarif_items = soup.select('.aditem_main-tarif-item')
        for item in tarif_items:
            label_elem = item.select_one('.aditem_main-tarif-label')
            value_elem = item.select_one('.aditem_main-tarif-value')

            if label_elem and value_elem:
                label = self.clean_text(label_elem.get_text())
                value = self.clean_text(value_elem.get_text())

                if 'минимальный заказ' in label.lower():
                    prices['min_order'] = value
                elif 'ожидание' in label.lower():
                    prices['waiting_rate'] = value
                elif 'по городу' in label.lower():
                    prices['city_rate'] = value
                elif 'за городом' in label.lower():
                    prices['out_city_rate'] = value

        return prices

    def extract_logo(self, soup: BeautifulSoup) -> Optional[str]:
        """Извлечь логотип службы"""
        # Ищем основное изображение по селектору из примера
        main_image_link = soup.select_one('a.aditem_image-link.main-image-link')
        if main_image_link:
            href = main_image_link.get('href')
            if isinstance(href, str) and href.endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp')):
                return urljoin(self.base_url, href)

        # Ищем изображение внутри main-image-link
        main_image = soup.select_one('a.aditem_image-link.main-image-link img')
        if main_image:
            src = main_image.get('src') or main_image.get('data-src')
            if isinstance(src, str) and src.endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp')):
                return urljoin(self.base_url, src)

        # Альтернативные селекторы для логотипов
        logo_selectors = [
            '.aditem_image-link img',
            '.service-logo img',
            '.logo img',
            '.company-logo img',
            '.aditem_image img'
        ]

        for selector in logo_selectors:
            img_elem = soup.select_one(selector)
            if img_elem:
                src = img_elem.get('src') or img_elem.get('data-src')
                if isinstance(src, str) and src.endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp')):
                    return urljoin(self.base_url, src)

        return None

    def extract_min_order(self, soup: BeautifulSoup) -> Optional[str]:
        """Извлечь минимальный заказ"""
        # Ищем в основных тарифах
        tarif_items = soup.select('.aditem_main-tarif-item')
        for item in tarif_items:
            label_elem = item.select_one('.aditem_main-tarif-label')
            if label_elem and 'минимальный заказ' in label_elem.get_text().lower():
                value_elem = item.select_one('.aditem_main-tarif-value')
                if value_elem:
                    return self.clean_text(value_elem.get_text())
        return None

    def extract_waiting_rate(self, soup: BeautifulSoup) -> Optional[str]:
        """Извлечь стоимость ожидания"""
        tarif_items = soup.select('.aditem_main-tarif-item')
        for item in tarif_items:
            label_elem = item.select_one('.aditem_main-tarif-label')
            if label_elem and 'ожидание' in label_elem.get_text().lower():
                value_elem = item.select_one('.aditem_main-tarif-value')
                if value_elem:
                    return self.clean_text(value_elem.get_text())
        return None

    def extract_city_km_rate(self, soup: BeautifulSoup) -> Optional[str]:
        """Извлечь стоимость 1 км по городу"""
        tarif_items = soup.select('.aditem_main-tarif-item')
        for item in tarif_items:
            label_elem = item.select_one('.aditem_main-tarif-label')
            if label_elem and 'по городу' in label_elem.get_text().lower():
                value_elem = item.select_one('.aditem_main-tarif-value')
                if value_elem:
                    return self.clean_text(value_elem.get_text())
        return None

    def extract_out_city_km_rate(self, soup: BeautifulSoup) -> Optional[str]:
        """Извлечь стоимость 1 км за городом"""
        tarif_items = soup.select('.aditem_main-tarif-item')
        for item in tarif_items:
            label_elem = item.select_one('.aditem_main-tarif-label')
            if label_elem and 'за городом' in label_elem.get_text().lower():
                value_elem = item.select_one('.aditem_main-tarif-value')
                if value_elem:
                    return self.clean_text(value_elem.get_text())
        return None

    def extract_order_online_link(self, soup: BeautifulSoup) -> Optional[str]:
        """Извлечь ссылку на онлайн заказ"""
        # Ищем кнопку "Заказать онлайн"
        online_btn = soup.select_one('.aditem_button-online:not(.is-deactive)')
        if online_btn:
            link_elem = online_btn.find_parent('a')
            if link_elem:
                href = link_elem.get('href')
                if isinstance(href, str):
                    return urljoin(self.base_url, href)
        return None

    def extract_download_app_link(self, soup: BeautifulSoup) -> Optional[str]:
        """Извлечь ссылку на скачивание приложения"""
        # Ищем кнопку "Скачать приложение"
        app_btn = soup.select_one('.aditem_button-app:not(.is-deactive)')
        if app_btn:
            link_elem = app_btn.find_parent('a')
            if link_elem:
                href = link_elem.get('href')
                if isinstance(href, str):
                    return urljoin(self.base_url, href)
        return None

    def extract_fleet(self, soup: BeautifulSoup) -> Optional[List[str]]:
        """Извлечь информацию об автопарке"""
        fleet = []

        # Ищем в блоке aditem_autopark-box
        autopark_items = soup.select('.aditem_autopark-item .aditem_autopark-label')
        for item in autopark_items:
            fleet_type = self.clean_text(item.get_text())
            if fleet_type:
                fleet.append(fleet_type)

        return fleet if fleet else None

    def extract_payment_methods(self, soup: BeautifulSoup) -> Optional[List[str]]:
        """Извлечь формы оплаты"""
        payment_methods = []

        # Ищем активные методы оплаты
        payment_items = soup.select('.aditem_payment-item.active')
        for item in payment_items:
            title = item.get('title', '')
            if title:
                payment_methods.append(title)

        return payment_methods if payment_methods else None

    def extract_services(self, soup: BeautifulSoup) -> Optional[Dict[str, str]]:
        """Извлечь тарифы и услуги"""
        services = {}

        # Ищем таблицу тарифов
        tarif_rows = soup.select('.aditem_all-tariffs-row')
        for row in tarif_rows:
            label_elem = row.select_one('.aditem_all-tariffs-label')
            value_elem = row.select_one('.aditem_all-tariffs-value')

            if label_elem and value_elem:
                label = self.clean_text(label_elem.get_text())
                value = self.clean_text(value_elem.get_text())
                if label and value and value.lower() != 'не указано':
                    services[label] = value

        return services if services else None

    def extract_about_company(self, soup: BeautifulSoup) -> Optional[str]:
        """Извлечь описание компании"""
        # Ищем в блоке aditem_description-box
        desc_elem = soup.select_one('.aditem_description')
        if desc_elem:
            return self.clean_text(desc_elem.get_text())

        # Альтернативные селекторы
        desc_selectors = ['.company-description', '.about-company', '.service-description']
        for selector in desc_selectors:
            desc_elem = soup.select_one(selector)
            if desc_elem:
                return self.clean_text(desc_elem.get_text())

        return None

    # Методы для определения булевых полей

    def check_car_delivery(self, services: Optional[Dict[str, str]]) -> Optional[bool]:
        """Проверить наличие подачи автомобиля"""
        if not services:
            return None
        for label in services.keys():
            if 'подача автомобиля' in label.lower():
                return services[label].lower() != 'не указано'
        return None

    def check_advance_booking(self, services: Optional[Dict[str, str]]) -> Optional[bool]:
        """Проверить наличие предварительного заказа"""
        if not services:
            return None
        for label in services.keys():
            if 'предварительный заказ' in label.lower():
                return services[label].lower() != 'не указано'
        return None

    def check_sober_driver(self, services: Optional[Dict[str, str]]) -> Optional[bool]:
        """Проверить наличие трезвого водителя"""
        if not services:
            return None
        for label in services.keys():
            if 'трезвый водитель' in label.lower() or 'трезвого водителя' in label.lower():
                return services[label].lower() != 'не указано'
        return None

    def check_intercity_transport(self, services: Optional[Dict[str, str]]) -> Optional[bool]:
        """Проверить наличие междугородних перевозок"""
        if not services:
            return None
        for label in services.keys():
            if 'междугородние' in label.lower() or 'междугород' in label.lower():
                return services[label].lower() != 'не указано'
        return None

    def check_air_conditioning(self, services: Optional[Dict[str, str]]) -> Optional[bool]:
        """Проверить наличие кондиционера"""
        if not services:
            return None
        for label in services.keys():
            if 'кондиционер' in label.lower():
                return services[label].lower() != 'не указано'
        return None

    def parse_detail_page(self, url: str, city_name: str = None) -> Optional[TaxiService]:
        """Парсить детальную страницу службы такси"""
        try:
            logging.info(f"Парсинг детальной страницы: {url}")
            soup = self.get_page(url)
            if not soup:
                return None

            # Извлекаем основную информацию
            name = self.extract_detail_name(soup)
            if not name:
                return None

            phones = self.extract_detail_phones(soup)
            website = self.extract_detail_website(soup)
            prices = self.extract_detail_prices(soup)

            # Извлекаем детальную информацию
            logo_url = self.extract_logo(soup)
            logo = self.download_logo(logo_url, name) if logo_url else None
            min_order = self.extract_min_order(soup)
            waiting_rate = self.extract_waiting_rate(soup)
            city_km_rate = self.extract_city_km_rate(soup)
            out_city_km_rate = self.extract_out_city_km_rate(soup)
            order_online_link = self.extract_order_online_link(soup)
            download_app_link = self.extract_download_app_link(soup)
            fleet = self.extract_fleet(soup)
            payment_methods = self.extract_payment_methods(soup)
            services = self.extract_services(soup)
            about_company = self.extract_about_company(soup)

            # Определяем булевы поля на основе найденных данных
            car_delivery = self.check_car_delivery(services)
            advance_booking = self.check_advance_booking(services)
            sober_driver = self.check_sober_driver(services)
            intercity_transport = self.check_intercity_transport(services)
            air_conditioning = self.check_air_conditioning(services)

            # Определяем город по URL или используем переданный
            if not city_name:
                city_name = self.get_city_from_url(url)

            service = TaxiService(
                name=name,
                phones=phones,
                website=website,
                prices=prices,
                description=about_company,
                source_url=url,
                city=city_name,
                logo=logo,
                min_order=min_order,
                waiting_rate=waiting_rate,
                city_km_rate=city_km_rate,
                out_city_km_rate=out_city_km_rate,
                order_online_link=order_online_link,
                download_app_link=download_app_link,
                fleet=fleet,
                payment_methods=payment_methods,
                services=services,
                car_delivery=car_delivery,
                advance_booking=advance_booking,
                sober_driver=sober_driver,
                intercity_transport=intercity_transport,
                air_conditioning=air_conditioning,
                about_company=about_company
            )

            return service

        except Exception as e:
            logging.error(f"Ошибка при парсинге детальной страницы {url}: {e}")
            return None

    def get_all_urls(self) -> List[str]:
        """Получить все URL для парсинга с пагинацией catalog.taxiservice.com.ua"""
        urls = []

        # Первая страница
        urls.append(self.base_url)

        # На основе анализа HTML структуры, сайт использует пагинацию ?start=X
        # Каждый элемент занимает примерно 11 позиций (как в HTML: ?start=11, ?start=22)
        for start in range(11, 221, 11):  # Начинаем с 11, шаг 11 (как в HTML)
            paginated_url = f"{self.base_url}?start={start}"
            urls.append(paginated_url)

        # Также проверим альтернативные форматы пагинации
        for page in range(2, 21):  # Проверяем до 20 страниц
            paginated_url = f"{self.base_url}?page={page}"
            urls.append(paginated_url)

        # Получаем первую страницу для поиска реальных ссылок пагинации
        soup = self.get_page(self.base_url)
        if soup:
            # Ищем ссылки пагинации в HTML
            pagination_selectors = [
                'div.pagination a',
                'nav.pagination a',
                'ul.pagination a',
                'div.pager a',
                '.page-numbers a',
                '.djrv_pagination_link'
            ]

            for selector in pagination_selectors:
                page_links = soup.select(selector)
                if page_links:
                    for link in page_links:
                        href = link.get('href')
                        if isinstance(href, str) and href != '#':
                            full_url = urljoin(self.base_url, href)
                            if full_url not in urls and 'taxiservice.com.ua' in full_url:
                                urls.append(full_url)

        # Убираем дубликаты
        unique_urls = list(dict.fromkeys(urls))

        logging.info(f"Сгенерировано {len(unique_urls)} уникальных страниц для парсинга")
        return unique_urls

    def get_city_from_url(self, url: str) -> Optional[str]:
        """Определить город по URL"""
        for city_key, city_name in self.city_mapping.items():
            if f'/{city_key}' in url:
                return city_name
        return None

    def save_city_results(self, city_name: str, services: List[TaxiService]):
        """Сохранить результаты по одному городу"""
        if not services:
            return

        # Создаем структуру: {city_name: {city_name: ..., taxi: [...]}}
        city_data = {
            'city_name': city_name,
            'taxi': []
        }

        for service in services:
            service_data = {
                'name': service.name,
                'phones': service.phones,
                'website': service.website,
                'prices': service.prices,
                'description': service.description,
                'source_url': service.source_url,
                'city': service.city,
                'logo': service.logo,
                'min_order': service.min_order,
                'waiting_rate': service.waiting_rate,
                'city_km_rate': service.city_km_rate,
                'out_city_km_rate': service.out_city_km_rate,
                'order_online_link': service.order_online_link,
                'download_app_link': service.download_app_link,
                'fleet': service.fleet,
                'payment_methods': service.payment_methods,
                'services': service.services,
                'car_delivery': service.car_delivery,
                'advance_booking': service.advance_booking,
                'sober_driver': service.sober_driver,
                'intercity_transport': service.intercity_transport,
                'air_conditioning': service.air_conditioning,
                'about_company': service.about_company
            }
            city_data['taxi'].append(service_data)

        # Сохраняем в файл с названием города
        filename = f"results/{city_name.lower().replace(' ', '_')}.json"
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(city_data, f, ensure_ascii=False, indent=2)
            logging.info(f"Сохранено {len(services)} служб для города {city_name} в {filename}")
        except Exception as e:
            logging.error(f"Ошибка при сохранении результатов для города {city_name}: {e}")

    def save_all_results(self):
        """Сохранить все результаты в общий файл"""
        all_results = {}
        for city_name, services in self.city_results.items():
            all_results[city_name] = {
                'city_name': city_name,
                'taxi': []
            }

            for service in services:
                service_data = {
                    'name': service.name,
                    'phones': service.phones,
                    'website': service.website,
                    'prices': service.prices,
                    'description': service.description,
                    'source_url': service.source_url,
                    'city': service.city,
                    'logo': service.logo,
                    'min_order': service.min_order,
                    'waiting_rate': service.waiting_rate,
                    'city_km_rate': service.city_km_rate,
                    'out_city_km_rate': service.out_city_km_rate,
                    'order_online_link': service.order_online_link,
                    'download_app_link': service.download_app_link,
                    'fleet': service.fleet,
                    'payment_methods': service.payment_methods,
                    'services': service.services,
                    'car_delivery': service.car_delivery,
                    'advance_booking': service.advance_booking,
                    'sober_driver': service.sober_driver,
                    'intercity_transport': service.intercity_transport,
                    'air_conditioning': service.air_conditioning,
                    'about_company': service.about_company
                }
                all_results[city_name]['taxi'].append(service_data)

        # Сохраняем общий файл
        filename = "results/all_cities_results.json"
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(all_results, f, ensure_ascii=False, indent=2)
            logging.info(f"Сохранены все результаты в {filename}")
        except Exception as e:
            logging.error(f"Ошибка при сохранении общих результатов: {e}")

if __name__ == "__main__":
    parser = CatalogTaxiServiceParser()
    city_results = parser.parse_all()
    print(f"Обработано городов: {len(city_results)}")
    total_services = sum(len(services) for services in city_results.values())
    print(f"Всего найдено служб: {total_services}")