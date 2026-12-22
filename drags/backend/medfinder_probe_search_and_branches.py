"""
MedFinder — следующий этап исследования публичных данных сайта Darihana.

Проверяет:
1) публичный каталог API для поисковых параметров;
2) поиск товара через поле поиска сайта;
3) карточку товара и страницу аптек Алматы;
4) собирает новые XHR/fetch/JSON ответы и HTML.

Не оформляет заказ, не добавляет товары в корзину и не отправляет формы покупки.
"""
import asyncio
import json
from pathlib import Path
from urllib.parse import urlparse

from playwright.async_api import async_playwright

OUT = Path("medfinder_search_branch_probe")
OUT.mkdir(exist_ok=True)
BASE = "https://www.aptekasosklada.kz"
QUERY = "Парацетамол"


async def main():
    captured = []
    tasks = []

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=False)
        context = await browser.new_context(locale="ru-RU")
        page = await context.new_page()

        async def capture(response):
            try:
                req = response.request
                ct = response.headers.get("content-type", "").lower()
                if req.resource_type not in ("xhr", "fetch") and "json" not in ct:
                    return
                body = await response.text()
                item = {
                    "url": response.url,
                    "status": response.status,
                    "method": req.method,
                    "resource_type": req.resource_type,
                    "content_type": ct,
                    "post_data": req.post_data,
                    "body": body[:300000],
                }
                captured.append(item)
            except Exception as e:
                print("Ответ не удалось сохранить:", e)

        page.on("response", lambda r: tasks.append(asyncio.create_task(capture(r))))

        # Сначала проверяем API каталога и несколько возможных поисковых параметров.
        candidates = [
            f"{BASE}/api/catalog?limit=10&offset=0&prescription=all&sort=relevance&facets=1&q={QUERY}",
            f"{BASE}/api/catalog?limit=10&offset=0&prescription=all&sort=relevance&facets=1&query={QUERY}",
            f"{BASE}/api/catalog?limit=10&offset=0&prescription=all&sort=relevance&facets=1&search={QUERY}",
        ]

        for i, url in enumerate(candidates, 1):
            print(f"Проверяю каталог API {i}/3")
            try:
                response = await page.goto(url, wait_until="domcontentloaded", timeout=60000)
                text = await page.locator("body").inner_text(timeout=15000)
                (OUT / f"api_probe_{i}.txt").write_text(text, encoding="utf-8")
                print("HTTP:", response.status if response else "нет ответа",
                      "| начало ответа:", text[:180].replace("\\n", " "))
            except Exception as e:
                print("Ошибка API запроса:", e)

        # Проверяем реальный поиск через интерфейс сайта.
        print("Открываю сайт и ищу препарат через интерфейс...")
        try:
            await page.goto(BASE + "/catalog", wait_until="domcontentloaded", timeout=60000)
            await page.wait_for_timeout(3500)
            (OUT / "catalog_before_search.html").write_text(
                await page.content(), encoding="utf-8"
            )

            inputs = page.locator("input")
            count = await inputs.count()
            print("Полей ввода на странице:", count)

            filled = False
            for i in range(count):
                el = inputs.nth(i)
                try:
                    placeholder = (await el.get_attribute("placeholder") or "").lower()
                    aria = (await el.get_attribute("aria-label") or "").lower()
                    typ = (await el.get_attribute("type") or "").lower()
                    if typ in ("search", "text") or "поиск" in placeholder or "поиск" in aria:
                        await el.fill(QUERY)
                        await el.press("Enter")
                        filled = True
                        print("Заполнил поле поиска:", i)
                        break
                except Exception:
                    pass

            if not filled:
                print("Поле поиска автоматически не найдено. Попробуй вручную в открытом браузере поискать Парацетамол.")
                await page.wait_for_timeout(10000)

            await page.wait_for_timeout(7000)
            (OUT / "search_results.html").write_text(
                await page.content(), encoding="utf-8"
            )

        except Exception as e:
            print("Ошибка интерфейсного поиска:", e)

        # Сохраняем страницу товара, из которой уже известен slug.
        product_url = BASE + "/product/paratsetamol-500-mg-10--d-M2MyMGVlYmUtM2VlMS00ZDllLWJkMzQtMGJhMmFmZDg1Mjg2"
        try:
            print("Открываю карточку Парацетамола...")
            await page.goto(product_url, wait_until="domcontentloaded", timeout=60000)
            await page.wait_for_timeout(6000)
            (OUT / "paracetamol_product.html").write_text(
                await page.content(), encoding="utf-8"
            )
        except Exception as e:
            print("Ошибка карточки товара:", e)

        # Страница филиалов и отдельные карточки филиалов.
        try:
            print("Открываю список аптек Алматы...")
            await page.goto(BASE + "/pharmacies/almaty", wait_until="domcontentloaded", timeout=60000)
            await page.wait_for_timeout(5000)
            pharmacy_html = await page.content()
            (OUT / "pharmacies_almaty.html").write_text(pharmacy_html, encoding="utf-8")

            links = await page.locator("a").evaluate_all("""
              els => els.map(a => ({text:(a.innerText||'').trim(), href:a.href}))
                .filter(x => x.href.includes('aptekasosklada.kz'))
            """)
            (OUT / "pharmacy_links.json").write_text(
                json.dumps(links, ensure_ascii=False, indent=2), encoding="utf-8"
            )

            # Открываем первые 3 ссылки на филиалы, отличные от общей страницы,
            # и сохраняем HTML + сетевые ответы.
            branch_links = []
            for item in links:
                path = urlparse(item["href"]).path
                if path.startswith("/pharmacies/") and path != "/pharmacies/almaty":
                    if item["href"] not in branch_links:
                        branch_links.append(item["href"])
                if len(branch_links) >= 3:
                    break

            for i, url in enumerate(branch_links, 1):
                try:
                    print(f"Изучаю страницу филиала {i}: {url}")
                    await page.goto(url, wait_until="domcontentloaded", timeout=60000)
                    await page.wait_for_timeout(4000)
                    (OUT / f"branch_{i}.html").write_text(
                        await page.content(), encoding="utf-8"
                    )
                except Exception as e:
                    print("Не удалось открыть филиал:", e)

        except Exception as e:
            print("Ошибка страницы аптек:", e)

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

        (OUT / "captured_network.json").write_text(
            json.dumps(captured, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        await browser.close()

    print("\\nГотово. Результаты в папке:", OUT.resolve())
    print("Пришли ZIP этой папки — проверю поиск и API филиалов.")


if __name__ == "__main__":
    asyncio.run(main())
