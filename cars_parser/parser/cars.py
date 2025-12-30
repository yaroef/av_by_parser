"""
Модуль cars: основная бизнес-логика парсинга автомобилей с cars.av.by.

Содержит функции для получения комплектации, парсинга отдельных машин и
полного обхода каталога с конкурентностью.
"""

import asyncio

import aiohttp
from bs4 import BeautifulSoup

from .config import HEADERS, MAX_CONCURRENCY, URL_BASE_TEMPLATE, URL_TEMPLATE
from .http_client import fetch_html, get_full_equipment
from .parsing import parse_equipment, parse_params

semaphore = asyncio.Semaphore(MAX_CONCURRENCY)


async def get_car_equipment(link: str) -> dict:
    """
    Получает комплектацию автомобиля с оптимизацией (aiohttp + Playwright fallback).

    Алгоритм:
    1. Быстрый aiohttp запрос
    2. Если <20 опций → Playwright для полной комплектации
    3. Иначе возвращает базовую комплектацию

    Args:
        link: Полная ссылка на страницу автомобиля

    Returns:
        Dict[str, List[str]]: Комплектация {категория: [опции]}

    Raises:
        aiohttp.ClientError: Сетевые ошибки
        Exception: Ошибки Playwright (fallback обрабатывает)
    """
    async with aiohttp.ClientSession(headers=HEADERS) as session:
        html = await fetch_html(session, link)
    soup = BeautifulSoup(html, "html.parser")
    equipment_div = soup.select_one("div.card__options.card__options--stripes")
    if equipment_div and len(equipment_div.select("li")) < 20:
        return await get_full_equipment(link)
    return parse_equipment(equipment_div)


async def parse_single_car(link: str, item: BeautifulSoup) -> dict:
    """
    Парсит одну машину с ограничением конкурентности (семафор).

    Args:
        link: Ссылка на страницу автомобиля
        item: BeautifulSoup элемент карточки со списка

    Returns:
        Dict[str, Dict]: {link: {name, price, info, equipment}}

    Notes:
        - Семафор ограничивает MAX_CONCURRENCY одновременных Playwright
        - Очищает цену от \xa0, \u2009 пробелов
        - Выводит прогресс "🔄 Парсим"
    """
    print(f"🔄 Парсим: {link}")
    async with semaphore:
        equipment = await get_car_equipment(link)
        price_text = (
            item.select_one(".listing-item__prices .listing-item__price-primary")
            .text.strip()
            .replace("\xa0", "")
            .replace("\u2009", "")
        )
        price_int = int(price_text[:-2])

        return {
            link: {
                "name": item.select_one(".listing-item__about .link-text").text.strip(),
                "price": price_int,
                "info": parse_params(item.select_one("div.listing-item__params")),
                "equipment": equipment,
            }
        }


async def get_car_info(soup: BeautifulSoup) -> dict:
    """
    Параллельно парсит ВСЕ машины на странице (с семафором).

    1. Создает задачи для всех карточек
    2. Ждет asyncio.gather() с обработкой ошибок
    3. Объединяет результаты в один словарь

    Args:
        soup: BeautifulSoup спарсенной страницы каталога

    Returns:
        Dict[str, Dict]: Все машины страницы {link: {данные}}

    Raises:
        Exception: Любые ошибки задач (обрабатываются return_exceptions=True)
    """
    items = soup.select("div.listing-item")
    tasks = []
    for item in items:
        link_elem = item.select_one(".listing-item__about .listing-item__link")
        if link_elem and link_elem.get("href"):
            link = URL_BASE_TEMPLATE + link_elem["href"]
            tasks.append(parse_single_car(link, item))
    cars_json: dict = {}
    results = await asyncio.gather(*tasks, return_exceptions=True)
    for result in results:
        if isinstance(result, Exception):
            print(f"❌ Ошибка: {result}")
        else:
            cars_json.update(result)
            print(f"✅ Спарсено: {result}...")
    return cars_json


async def parse() -> dict:
    """
    Полный обход каталога с пагинацией и задержками.

    1. Перебирает страницы пока есть машины
    2. Останавливается на "listing__empty" или 404
    3. Задержка 1 сек между страницами (антибан)

    Returns:
        Dict[str, Dict]: ВСЕ машины со всех страниц

    Notes:
        - Объединяет результаты всех страниц
        - Автоматически определяет конец каталога
        - Глобальная сессия aiohttp для эффективности
    """
    cars: dict = {}
    async with aiohttp.ClientSession(headers=HEADERS) as session:
        n = 1
        while True:
            html = await fetch_html(session, URL_TEMPLATE + str(n))
            soup = BeautifulSoup(html, "html.parser")
            if soup.find("div", {"class": "listing__empty"}):
                break
            page_cars = await get_car_info(soup)
            cars.update(page_cars)
            n += 1
            await asyncio.sleep(1)
    return cars
