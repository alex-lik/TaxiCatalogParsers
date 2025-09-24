#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Парсер для извлечения данных служб такси с различных сайтов каталогов.
"""

import requests
from bs4 import BeautifulSoup
import json
import time
import re
from abc import ABC, abstractmethod
from typing import List, Dict, Optional
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

@dataclass
class TaxiService:
    """Структура данных для службы такси"""
    name: str
    phones: List[str]
    website: Optional[str] = None
    prices: Optional[Dict[str, str]] = None
    description: Optional[str] = None
    source_url: Optional[str] = None
    city: Optional[str] = None  # Город, в котором работает служба
    # Новые поля для детального парсинга
    logo: Optional[str] = None
    min_order: Optional[str] = None
    waiting_rate: Optional[str] = None
    city_km_rate: Optional[str] = None
    out_city_km_rate: Optional[str] = None
    order_online_link: Optional[str] = None
    download_app_link: Optional[str] = None
    fleet: Optional[List[str]] = None
    payment_methods: Optional[List[str]] = None
    services: Optional[Dict[str, str]] = None
    car_delivery: Optional[bool] = None
    advance_booking: Optional[bool] = None
    sober_driver: Optional[bool] = None
    intercity_transport: Optional[bool] = None
    air_conditioning: Optional[bool] = None
    about_company: Optional[str] = None

    def __post_init__(self):
        if self.prices is None:
            self.prices = {}
        if self.fleet is None:
            self.fleet = []
        if self.payment_methods is None:
            self.payment_methods = []
        if self.services is None:
            self.services = {}

class BaseTaxiParser(ABC):
    """Базовый класс для всех парсеров такси"""

    def __init__(self, base_url: str, headers: Optional[Dict[str, str]] = None):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        if headers:
            self.session.headers.update(headers)
        self.services = []

    def get_page(self, url: str) -> Optional[BeautifulSoup]:
        """Получить и распарсить страницу"""
        try:
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            return BeautifulSoup(response.content, 'html.parser')
        except Exception as e:
            logging.error(f"Ошибка при получении страницы {url}: {e}")
            return None

    def clean_phone(self, phone: str) -> str:
        """Очистить номер телефона от лишних символов"""
        return re.sub(r'[^\d+]', '', phone.strip())

    def clean_text(self, text: str) -> str:
        """Очистить текст от лишних пробелов и символов"""
        return re.sub(r'\s+', ' ', text.strip()) if text else ""

    @abstractmethod
    def parse_service(self, element) -> Optional[TaxiService]:
        """Парсить отдельную службу такси из HTML элемента"""
        pass

    @abstractmethod
    def get_services_elements(self, soup: BeautifulSoup) -> List:
        """Получить список элементов со службами такси на странице"""
        pass

    def parse_page(self, url: str) -> List[TaxiService]:
        """Парсить одну страницу"""
        soup = self.get_page(url)
        if not soup:
            return []

        services = []
        elements = self.get_services_elements(soup)

        for element in elements:
            service = self.parse_service(element)
            if service:
                services.append(service)
                logging.info(f"Найдена служба: {service.name}")

        return services

    def parse_all(self) -> List[TaxiService]:
        """Парсить все доступные страницы"""
        self.services = []
        urls = self.get_all_urls()

        for url in urls:
            logging.info(f"Парсинг страницы: {url}")
            page_services = self.parse_page(url)
            self.services.extend(page_services)
            time.sleep(1)  # Пауза между запросами

        logging.info(f"Всего найдено служб: {len(self.services)}")
        return self.services

    def get_all_urls(self) -> List[str]:
        """Получить список всех URL для парсинга"""
        return [self.base_url]

    def urljoin(self, base: str, url: str) -> str:
        """Объединить базовый URL и относительный URL"""
        from urllib.parse import urljoin
        return urljoin(base, url)

    def save_to_json(self, filename: str):
        """Сохранить результаты в JSON файл"""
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
                # Новые поля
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

        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        logging.info(f"Данные сохранены в {filename}")