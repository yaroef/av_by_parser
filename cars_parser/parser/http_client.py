"""
Модуль http_client: асинхронные HTTP-запросы и Playwright для парсинга av.by.

Предоставляет функции для получения HTML страниц и полной комплектации автомобилей
с динамическим контентом (JavaScript).
"""

import aiohttp
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

from .parsing import parse_equipment


async def fetch_html(session: aiohttp.ClientSession, url: str) -> str:
    """
    Выполняет асинхронный GET-запрос и возвращает HTML страницы.

    Используется для быстрого получения статического контента без JavaScript.

    Args:
        session: Активная aiohttp.ClientSession для повторного использования соединений
        url: URL страницы для загрузки

    Returns:
        str: HTML содержимое страницы

    Raises:
        aiohttp.ClientError: Ошибки сети/таймаут (10 секунд)
        aiohttp.ClientResponseError: HTTP ошибки (4xx, 5xx)
    """
    async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
        return await resp.text()


async def get_full_equipment(link: str) -> dict[str, list[str]]:
    """
    Получает полную комплектацию автомобиля с помощью Playwright (для JS-контента).

    1. Загружает страницу в headless Chromium
    2. Кликает кнопку "Показать все опции" (если есть)
    3. Парсит расширенный блок комплектации

    Args:
        link: Полная ссылка на страницу автомобиля (https://cars.av.by/bmw/...)

    Returns:
        dict[str, list[str]]: Словарь {категория: [опции]}, например:
            {
                "Салон": ["тёмный", "натуральная кожа"],
                "Системы безопасности": ["ABS", "ESP", "isofix"]
            }

    Raises:
        Exception: Критические ошибки Playwright (сеть, таймауты)

    Notes:
        - Автоматически обрабатывает отсутствие кнопки "Показать все"
        - Таймаут клика кнопки: 2 секунды
        - Использует domcontentloaded
        - Гарантированно закрывает браузер
    """
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        page = await browser.new_page()
        try:
            await page.goto(link, wait_until="domcontentloaded")
            await page.wait_for_timeout(1000)
            try:
                await page.click("div.card__options-action button", timeout=2000)
                await page.wait_for_timeout(1000)
            except Exception:
                pass
            content = await page.content()
        finally:
            await browser.close()

    soup = BeautifulSoup(content, "html.parser")
    equipment_div = soup.select_one("div.card__options")
    return parse_equipment(equipment_div)
