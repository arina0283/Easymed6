
import requests
import csv
import re
from pathlib import Path
from bs4 import BeautifulSoup

BASE_URL = "https://almatypharma.kz/ru/tseny/"

OUTPUT_FILE = Path(__file__).parent / "pharmacy_prices.csv"

LETTERS = [
    "a.html", "b.html", "v.html", "g.html", "d.html",
    "e-z.html", "i.html", "y-k.html", "l.html", "m.html",
    "n.html", "o.html", "p.html", "r.html", "s.html",
    "t.html", "u-f.html", "h-c.html", "ch-ya.html",
    "lat-cifry.html"
]

HEADERS = {
    "User-Agent": "Mozilla/5.0"
}


def get_page(url):
    response = requests.get(
        url,
        headers=HEADERS,
        timeout=30
    )

    response.raise_for_status()

    return BeautifulSoup(
        response.text,
        "html.parser"
    )


def extract_products(soup, page_url):
    products = []

    # На страницах каталога есть таблицы товаров
    for table in soup.find_all("table"):

        rows = table.find_all("tr")

        for row in rows:
            cells = row.find_all("td")

            if len(cells) < 3:
                continue

            name = cells[0].get_text(
                " ",
                strip=True
            )

            availability = cells[1].get_text(
                " ",
                strip=True
            )

            price_text = cells[2].get_text(
                " ",
                strip=True
            )

            # Берём только товары с указанной ценой
            numbers = re.findall(
                r"\d[\d\s]*",
                price_text
            )

            if not numbers:
                continue

            # Извлекаем первую цену
            price_string = numbers[0].replace(
                " ",
                ""
            )

            try:
                price = float(price_string)
            except ValueError:
                continue

            if not name or price <= 0:
                continue

            products.append({
                "medicine_name": name,
                "pharmacy_name": "Almaty Pharma",
                "city": "Алматы",
                "address": "ул. Ер Тостык, 3 к2, Alatau Golf Residences",
                "price_tenge": price,
                "availability": availability,
                "source": page_url
            })

    return products


def main():
    all_products = []

    for letter in LETTERS:
        url = BASE_URL + letter

        try:
            print("Загружаем:", url)

            soup = get_page(url)

            products = extract_products(
                soup,
                url
            )

            print("Найдено товаров:", len(products))

            all_products.extend(products)

        except Exception as error:
            print("Ошибка страницы:", url)
            print(error)

    # Удаляем дубли
    unique_products = []
    seen = set()

    for product in all_products:
        key = (
            product["medicine_name"].lower(),
            product["price_tenge"]
        )

        if key not in seen:
            seen.add(key)
            unique_products.append(product)

    fields = [
        "medicine_name",
        "pharmacy_name",
        "city",
        "address",
        "price_tenge",
        "availability",
        "source"
    ]

    with open(
        OUTPUT_FILE,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fields
        )

        writer.writeheader()

        writer.writerows(unique_products)

    print("\nГОТОВО!")
    print("Всего товаров:", len(unique_products))
    print("Файл:", OUTPUT_FILE)


if __name__ == "__main__":
    main()
