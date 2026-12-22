# MedFinder: пробная выгрузка каталога «Аптека со склада»
# Установка: py -m pip install requests beautifulsoup4
# Запуск: py medfinder_aptekasosklada_scraper.py
#
# ВАЖНО:
# - сайт показывает цену «от» и наличие зависит от города;
# - карточки товара подгружают остатки динамически;
# - этот скрипт сохраняет товары и видимую цену каталога, но НЕ подтверждает
#   наличие в каждом конкретном филиале.
# - сначала собирает несколько страниц для теста; после проверки можно расширить.

import csv
import re
import time
from datetime import datetime
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

BASE = "https://www.aptekasosklada.kz"
CATALOG = BASE + "/catalog"
CITY = "Алматы"
MAX_PAGES = 5  # тестовый запуск; после проверки структуры можно увеличить
OUT = "medfinder_aptekasosklada_catalog.csv"

session = requests.Session()
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) MedFinderCatalog/0.1",
    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.7",
})

def clean(s):
    return re.sub(r"\s+", " ", s or "").strip()

def get_soup(url):
    r = session.get(url, timeout=30)
    r.raise_for_status()
    r.encoding = r.apparent_encoding or "utf-8"
    return BeautifulSoup(r.text, "html.parser")

def parse_price(text):
    # Ищет сумму рядом с ₸, не захватывая размер упаковки/номер товара.
    m = re.search(r"(\d[\d\s\u00a0]*)\s*₸", text)
    if not m:
        return ""
    digits = re.sub(r"\D", "", m.group(1))
    return int(digits) if digits else ""

def parse_catalog_page(url):
    soup = get_soup(url)
    items = []
    seen = set()

    for a in soup.select("a[href*='/product/']"):
        name = clean(a.get_text(" ", strip=True))
        href = urljoin(BASE, a.get("href", ""))
        if not href or href in seen or not name:
            continue
        seen.add(href)

        # Ищем ближайший контейнер карточки и читаем текст в нём.
        card = a
        for _ in range(5):
            if card.parent:
                card = card.parent
            txt = clean(card.get_text(" ", strip=True))
            if "₸" in txt and len(txt) < 1200:
                break

        text = clean(card.get_text(" ", strip=True))
        price = parse_price(text)
        if not price:
            continue

        items.append({
            "medicine_name": name,
            "price_tenge_from": price,
            "pharmacy_name": "Аптека со склада (сеть)",
            "city": CITY,
            "address": "",
            "availability_city": "Наличие зависит от города; точный остаток уточняется на сайте",
            "availability_branch": "Не подтверждено",
            "product_url": href,
            "source": url,
            "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        })
    return items

def main():
    all_items = []
    errors = []
    for page_num in range(1, MAX_PAGES + 1):
        url = CATALOG if page_num == 1 else f"{CATALOG}?page={page_num}"
        try:
            items = parse_catalog_page(url)
            print(f"Страница {page_num}: {len(items)} товаров")
            all_items.extend(items)
        except Exception as e:
            errors.append(f"{url}: {e}")
            print(f"Ошибка страницы {page_num}: {e}")
        time.sleep(1.2)

    unique = {}
    for item in all_items:
        unique[item["product_url"]] = item
    rows = list(unique.values())

    fields = [
        "medicine_name", "price_tenge_from", "pharmacy_name", "city", "address",
        "availability_city", "availability_branch", "product_url", "source", "scraped_at"
    ]
    with open(OUT, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    print(f"\nCSV создан: {OUT}")
    print(f"Всего уникальных товаров: {len(rows)}")
    print("Это каталог цен 'от', а не проверенные остатки по каждому филиалу.")
    if errors:
        print("\nОшибки:")
        print("\n".join(errors))

if __name__ == "__main__":
    main()
