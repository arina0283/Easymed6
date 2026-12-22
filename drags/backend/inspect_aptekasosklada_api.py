"""
MedFinder: исследование публичных запросов сайта «Аптека со склада».

Скрипт:
- открывает каталог;
- собирает ссылки на товары;
- сохраняет HTML страниц;
- записывает XHR/fetch/JSON ответы сайта;
- изучает страницу аптек Алматы.

Не оформляет заказы и не отправляет формы покупки.
"""

import asyncio
import json
from pathlib import Path
from urllib.parse import urlparse

from playwright.async_api import async_playwright


OUT = Path("aptekasosklada_site_inspection")
OUT.mkdir(exist_ok=True)

BASE_URL = "https://www.aptekasosklada.kz"


async def main():
    responses = []
    response_tasks = []

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=False
        )

        context = await browser.new_context(
            locale="ru-RU"
        )

        page = await context.new_page()

        async def save_response(response):
            try:
                request = response.request

                content_type = response.headers.get(
                    "content-type", ""
                ).lower()

                if (
                    request.resource_type not in ("xhr", "fetch")
                    and "json" not in content_type
                ):
                    return

                item = {
                    "url": response.url,
                    "status": response.status,
                    "resource_type": request.resource_type,
                    "content_type": content_type,
                }

                try:
                    body = await response.text()

                    item["body_preview"] = body[:25000]

                    safe_name = (
                        f"response_{len(responses) + 1:03d}.txt"
                    )

                    (OUT / safe_name).write_text(
                        body[:250000],
                        encoding="utf-8",
                        errors="replace",
                    )

                    item["saved_file"] = safe_name

                except Exception as error:
                    item["body_error"] = str(error)

                responses.append(item)

            except Exception as error:
                print("Ошибка сохранения ответа:", error)

        def on_response(response):
            task = asyncio.create_task(
                save_response(response)
            )
            response_tasks.append(task)

        page.on("response", on_response)

        async def open_page(url, filename):
            print(f"\nОткрываю: {url}")

            try:
                await page.goto(
                    url,
                    wait_until="domcontentloaded",
                    timeout=60000,
                )

                await page.wait_for_timeout(5000)

                html = await page.content()

                (OUT / filename).write_text(
                    html,
                    encoding="utf-8",
                    errors="replace",
                )

                print(f"Сохранено: {filename}")

                return True

            except Exception as error:
                print("Не удалось открыть страницу:", error)
                return False

        # 1. Каталог
        if await open_page(
            BASE_URL + "/catalog",
            "catalog_page.html",
        ):
            try:
                links = await page.locator("a").evaluate_all(
                    """
                    els => els.map(a => ({
                        text: (a.innerText || "").trim(),
                        href: a.href
                    })).filter(x =>
                        x.href.includes("aptekasosklada.kz")
                    )
                    """
                )

                (OUT / "catalog_links.json").write_text(
                    json.dumps(
                        links,
                        ensure_ascii=False,
                        indent=2,
                    ),
                    encoding="utf-8",
                )

                print("Найдено ссылок:", len(links))

            except Exception as error:
                print("Ошибка сбора ссылок:", error)
                links = []

        else:
            links = []

        # 2. Ищем ссылку на товар
        product_link = None

        for item in links:
            path = urlparse(item["href"]).path.lower()

            if (
                "/product/" in path
                or "/catalog/" in path
            ):
                if item["text"]:
                    product_link = item["href"]
                    break

        if product_link:
            await open_page(
                product_link,
                "product_page.html",
            )
        else:
            print(
                "Карточка товара автоматически не найдена."
            )

        # 3. Аптеки Алматы
        await open_page(
            BASE_URL + "/pharmacies/almaty",
            "pharmacies_almaty.html",
        )

        # 4. Дожидаемся завершения всех фоновых сохранений
        print("\nЖду завершения записи сетевых ответов...")

        if response_tasks:
            await asyncio.gather(
                *response_tasks,
                return_exceptions=True,
            )

        # 5. Сохраняем список сетевых ответов
        (OUT / "network_responses.json").write_text(
            json.dumps(
                responses,
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

        print("Сетевых ответов сохранено:", len(responses))

        await browser.close()

    print("\nИССЛЕДОВАНИЕ ЗАВЕРШЕНО")
    print("Папка:", OUT.resolve())
    print("Пришли мне network_responses.json")
    print("и product_page.html либо ZIP всей папки.")


if __name__ == "__main__":
    asyncio.run(main())