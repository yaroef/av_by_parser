"""
Модуль parsing: извлечение структурированных данных из HTML элементов av.by.

Содержит функции для парсинга технических характеристик и комплектации автомобилей.
"""

from bs4 import BeautifulSoup


def parse_params(params_div) -> dict[str, str | int]:
    """
    Парсит технические характеристики из блока параметров карточки.

    Извлекает: год, пробег, коробка, объем, топливо, кузов.

    Args:
        params_div: BeautifulSoup элемент div.listing-item__params

    Returns:
        Dict[str, str | int]: {
            "year": int,           # 2008
            "mileage": str,        # "303000км"
            "transmission": str,   # "автомат"
            "volume": str,         # "4,8"
            "fuel": str,           # "бензин"
            "body_type": str       # "седан"
        }

    Notes:
        - Год берется из первых 4 символов первого блока
        - Пробег очищается от \xa0, \u2009 пробелов
        - Двигатель парсится по шаблону "АКПП, 4,8, бензин, седан"
    """
    if not params_div:
        return {}
    param_blocks = params_div.select("div")
    data: dict[str, int | str] = {}
    if len(param_blocks) >= 3:
        data["year"] = int(param_blocks[0].text.strip()[:4])
        data["mileage"] = (
            param_blocks[2].text.strip().replace("\u2009", "").replace("\xa0", "")
        )
    engine_parts = param_blocks[1].text.strip().split(", ")
    data["transmission"] = engine_parts[0]
    data["volume"] = engine_parts[1][:3]
    data["fuel"] = engine_parts[2]
    data["body_type"] = engine_parts[3]
    return data


def parse_equipment(equipment_div: BeautifulSoup) -> dict[str, list[str]]:
    """
    Парсит полную комплектацию из блока опций автомобиля.

    Структура HTML:
    <div class="card__options">
        <h4 class="card__options-category">Салон</h4>
        <ul class="stripes">
            <li>тёмный</li><li>натуральная кожа</li>
        </ul>
        ...
    </div>

    Args:
        equipment_div: BeautifulSoup элемент div.card__options

    Returns:
        Dict[str, List[str]]: {
            "Салон": ["тёмный", "натуральная кожа"],
            "Системы безопасности": ["ABS", "ESP", "isofix"],
            ...
        }

    Notes:
        - Итерация по children для точного порядка
        - current_category сохраняет состояние между h4/ul
        - Пустые категории игнорируются
    """
    if not equipment_div:
        return {}
    equipment: dict[str, list[str]] = {}
    current_category: str | None = None
    for elem in equipment_div.children:
        if elem.name == "h4" and "card__options-category" in elem.get("class", []):
            current_category = elem.get_text(strip=True)
            equipment[current_category] = []
        elif (
            elem.name == "ul"
            and current_category
            and "stripes" in elem.get("class", [])
        ):
            for li in elem.select("li"):
                equipment[current_category].append(li.get_text(strip=True))
    return equipment
