import asyncio
import json
from parser.cars import parse


async def main():
    cars = await parse()
    print(f"Всего машин: {len(cars)}")
    with open("cars.json", "w", encoding="utf-8") as f:
        json.dump(cars, f, indent=4, ensure_ascii=False)


if __name__ == "__main__":
    asyncio.run(main())
