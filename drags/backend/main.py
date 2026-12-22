from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool
from pathlib import Path
from PIL import Image, UnidentifiedImageError
from difflib import SequenceMatcher
import sqlite3
import csv
import easyocr
import numpy as np
import io
import re
import json
import time
import tempfile
import os
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen

app = FastAPI(title="MedFinder API")

BASE_DIR = Path(__file__).resolve().parent
DB_FILE = BASE_DIR / "medfinder.db"
CATALOG_CSV = BASE_DIR / "medfinder_aptekasosklada_catalog.csv"
PHARMACY_CACHE_FILE = BASE_DIR / "nearby_pharmacies_cache.json"
# PHARMACY_CACHE_FILE = Path(tempfile.gettempdir()) / "nearby_pharmacies_cache.json"

PHARMACY_CACHE_TTL = 12 * 60 * 60

MAX_FILE_SIZE = 10 * 1024 * 1024

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "http://127.0.0.1:5501",
        "http://localhost:5501"
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

reader = None


def validate_photo_with_knn(image_bytes, content_type):
    """Classify uploaded image quality using the locally trained KNN model."""
    try:
        from quality_knn import check_image_quality
    except ImportError as exc:
        return {
            "status": "classifier_unavailable",
            "good_quality": None,
            "message": f"KNN модуль недоступен: {exc}"
        }

    suffix = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}.get(content_type, ".img")
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            temp_file.write(image_bytes)
            temp_path = temp_file.name
        return check_image_quality(temp_path)
    except Exception as exc:
        return {
            "status": "classifier_error",
            "good_quality": None,
            "message": f"Ошибка проверки KNN: {exc}"
        }
    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)


# -------------------------
# OCR
# -------------------------

def get_reader():
    global reader

    if reader is None:
        reader = easyocr.Reader(
            ["ru", "en"],
            gpu=False
        )

    return reader


def normalize_text(value):
    value = str(value or "").casefold()
    value = value.replace("ё", "е")
    value = re.sub(r"[^a-zа-я0-9]+", " ", value)
    return " ".join(value.split())


def recognize_image(image_bytes):
    try:
        image = Image.open(io.BytesIO(image_bytes))
        image = image.convert("RGB")
    except (UnidentifiedImageError, OSError):
        raise HTTPException(
            status_code=400,
            detail="Не удалось прочитать изображение"
        )

    image_array = np.array(image)
    ocr_reader = get_reader()

    results = ocr_reader.readtext(
        image_array,
        detail=1,
        paragraph=False
    )

    lines = []

    for item in results:
        text = item[1].strip()
        confidence = float(item[2])

        if text:
            lines.append({
                "text": text,
                "confidence": round(confidence, 3)
            })

    full_text = "\n".join(
        item["text"] for item in lines
    )

    return {
        "full_text": full_text,
        "lines": lines
    }


# -------------------------
# DATABASE
# -------------------------

def get_connection():
    if not DB_FILE.exists():
        raise HTTPException(
            status_code=500,
            detail="База данных не найдена"
        )

    connection = sqlite3.connect(DB_FILE)
    connection.row_factory = sqlite3.Row

    return connection


# -------------------------
# MEDICINE SEARCH
# -------------------------

def search_medicines(query):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            registration_number,
            trade_name,
            manufacturer,
            country,
            inn,
            dosage_form,
            dispensing_form,
            atc_code
        FROM medicines
    """)

    rows = cursor.fetchall()
    connection.close()

    query_normalized = normalize_text(query)

    if not query_normalized:
        return []

    results = []

    for row in rows:
        medicine = dict(row)

        name = normalize_text(
            medicine.get("trade_name")
        )

        inn = normalize_text(
            medicine.get("inn")
        )

        if not name:
            continue

        if query_normalized in name or name in query_normalized:
            score = 1.0
            match_type = "name"

        elif inn and (
            query_normalized in inn
            or inn in query_normalized
        ):
            score = 0.95
            match_type = "inn"

        else:
            score = SequenceMatcher(
                None,
                query_normalized,
                name
            ).ratio()

            match_type = "similarity"

        if score >= 0.62:
            medicine["match_score"] = round(score, 3)
            medicine["match_type"] = match_type
            results.append(medicine)

    results.sort(
        key=lambda item: item["match_score"],
        reverse=True
    )

    return results[:10]


# -------------------------
# LIVE APTEKA SO SKLADA PUBLIC CATALOG API
# -------------------------

CATALOG_API = "https://www.aptekasosklada.kz/api/catalog"

def live_catalog_search(query, limit=20):
    """Получает текущие каталожные цены и общее число аптек с остатком.
    Не выдаёт общее число аптек за подтверждение остатка конкретного филиала.
    """
    query = str(query or "").strip()
    if len(query) < 2:
        return []
    params = {
        "limit": min(max(int(limit), 1), 50),
        "offset": 0,
        "prescription": "all",
        "sort": "relevance",
        "facets": 1,
        "q": query,
    }
    url = CATALOG_API + "?" + urlencode(params)
    request = Request(url, headers={
        "User-Agent": "Mozilla/5.0 MedFinder/1.0",
        "Accept": "application/json",
    })
    try:
        with urlopen(request, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))
        products = payload.get("products", [])
        if not isinstance(products, list):
            return []
        return products
    except Exception:
        return []

# -------------------------
# PHARMACY OFFERS
# -------------------------

def live_product_availability(product_id, city="Алматы"):
    """Получает подтверждённые по ответу сайта остатки и адреса конкретных филиалов."""
    if not product_id:
        return []
    params = {"city": city or "Алматы"}
    url = "https://www.aptekasosklada.kz/api/availability/" + quote(str(product_id), safe="") + "?" + urlencode(params)
    request = Request(url, headers={
        "User-Agent": "Mozilla/5.0 MedFinder/1.0",
        "Accept": "application/json",
        "Referer": "https://www.aptekasosklada.kz/",
    })
    try:
        with urlopen(request, timeout=25) as response:
            payload = json.loads(response.read().decode("utf-8"))
        pharmacies = payload.get("pharmacies", [])
        return pharmacies if isinstance(pharmacies, list) else []
    except Exception:
        return []


def get_pharmacy_offers(medicine, city=None, max_price=None):
    """Ищет товар в живом каталоге и запрашивает филиалы/остатки по ID товара."""
    query = medicine.get("trade_name") or medicine.get("inn") or ""
    products = live_catalog_search(query, limit=30)
    offers = []
    city_for_api = city or "Алматы"

    for product in products:
        product_name = product.get("name") or product.get("providerName") or ""
        product_id = product.get("id")
        catalog_price = product.get("price")
        try:
            catalog_price = float(catalog_price)
        except (TypeError, ValueError):
            catalog_price = None

        branches = live_product_availability(product_id, city_for_api)

        # Если филиальный API вернул список, отображаем только его записи.
        # Не добавляем адреса из общего справочника без подтверждения товара.
        for branch in branches:
            branch_price = branch.get("price", catalog_price)
            try:
                branch_price = float(branch_price)
            except (TypeError, ValueError):
                branch_price = catalog_price

            quantity = branch.get("quantity")
            try:
                quantity = int(quantity) if quantity is not None else None
            except (TypeError, ValueError):
                quantity = None

            if max_price is not None and (branch_price is None or branch_price > float(max_price)):
                continue

            offers.append({
                "medicine_name": product_name,
                "pharmacy_name": branch.get("name") or "Аптека со склада",
                "city": branch.get("city") or city_for_api,
                "address": branch.get("address") or "",
                "latitude": branch.get("lat"),
                "longitude": branch.get("lon"),
                "price_tenge": branch_price,
                "availability": "В наличии" if quantity is not None and quantity > 0 else "Остаток не указан",
                "quantity": quantity,
                "hours": branch.get("hours") or "",
                "source": "https://www.aptekasosklada.kz" + str(branch.get("path") or branch.get("directoryPage") or "/catalog"),
                "updated_at": product.get("stockSourceDate") or "",
                "match_note": "Сверьте дозировку, форму и упаковку",
                "price_type": "цена филиала из API",
                "branch_stock_confirmed": quantity is not None and quantity > 0,
                "product_id": product_id,
                "manufacturer": product.get("manufacturer") or product.get("brand") or "",
                "volume": product.get("volume") or "",
                "product_url": "https://www.aptekasosklada.kz/" + str(product.get("slug") or ""),
            })

        # Если API филиального наличия ничего не вернул, не показываем выдуманный адрес.
        # Оставляем карточку каталога как честную fallback-информацию.
        if not branches:
            if max_price is not None and (catalog_price is None or catalog_price > float(max_price)):
                continue
            offers.append({
                "medicine_name": product_name,
                "pharmacy_name": "Аптека со склада — каталог",
                "city": city_for_api,
                "address": "",
                "latitude": "",
                "longitude": "",
                "price_tenge": catalog_price,
                "availability": "Наличие в филиалах не получено от API",
                "availability_city": "Аптек с остатком по каталогу: {}".format(product.get("stockPharmacies", "не указано")),
                "source": "https://www.aptekasosklada.kz/catalog",
                "updated_at": product.get("stockSourceDate") or "",
                "match_note": "Сверьте дозировку, форму и упаковку",
                "price_type": "цена каталога",
                "branch_stock_confirmed": False,
                "stock_pharmacies": product.get("stockPharmacies"),
                "manufacturer": product.get("manufacturer") or product.get("brand") or "",
                "volume": product.get("volume") or "",
                "product_url": "https://www.aptekasosklada.kz/" + str(product.get("slug") or ""),
            })

    offers.sort(key=lambda item: item.get("price_tenge") or float("inf"))
    return offers[:50]

# -------------------------
# ADD OFFERS TO MEDICINES
# -------------------------

def add_pharmacy_offers(
    medicines,
    city=None,
    max_price=None
):
    results = []

    for medicine in medicines:
        item = dict(medicine)

        offers = get_pharmacy_offers(
            medicine,
            city=city,
            max_price=max_price
        )

        item["offers"] = offers
        item["offers_count"] = len(offers)

        results.append(item)

    return results


# -------------------------
# OCR MEDICINE MATCHING
# -------------------------

def find_from_ocr(ocr_result):
    lines = ocr_result["lines"]

    candidates = {}

    for line in lines:
        text = line["text"]

        if len(normalize_text(text)) < 3:
            continue

        matches = search_medicines(text)

        for medicine in matches:
            key = medicine["registration_number"]

            if key not in candidates:
                candidates[key] = medicine
            elif medicine["match_score"] > candidates[key]["match_score"]:
                candidates[key] = medicine

    return sorted(
        candidates.values(),
        key=lambda item: item["match_score"],
        reverse=True
    )[:10]


# -------------------------
# API ROUTES
# -------------------------

@app.get("/")
def home():
    return {
        "message": "MedFinder API работает"
    }


@app.get("/health")
def health():
    return {
        "status": "ok",
        "database_exists": DB_FILE.exists()
    }


# Поиск по названию + аптечные цены
@app.get("/api/medicines")
async def find_medicines(
    q: str,
    city: str = None,
    max_price: float = None
):
    if not q.strip():
        raise HTTPException(
            status_code=400,
            detail="Введите название препарата"
        )

    medicines = await run_in_threadpool(
        search_medicines,
        q.strip()
    )

    # If local registry has no match, search the live public pharmacy catalog.
    if not medicines:
        catalog_products = await run_in_threadpool(live_catalog_search, q.strip(), 10)
        medicines = []
        for product in catalog_products:
            medicines.append({
                "registration_number": str(product.get("sku") or product.get("id") or ""),
                "trade_name": product.get("name") or product.get("providerName") or q.strip(),
                "manufacturer": product.get("manufacturer") or product.get("brand") or "",
                "country": product.get("country") or "",
                "inn": product.get("mnn") or "",
                "dosage_form": product.get("volume") or "",
                "dispensing_form": "По данным каталога",
                "atc_code": "",
                "match_score": 1.0,
                "match_type": "live_catalog"
            })

    results = await run_in_threadpool(
        add_pharmacy_offers,
        medicines,
        city,
        max_price
    )

    return {
        "success": True,
        "count": len(results),
        "medicines": results,
        "notice": (
            "Каталожные цены получены из публичного API Аптеки со склада. "
            "Количество аптек с остатком не означает подтверждение наличия "
            "в конкретном филиале; уточняйте адрес и остаток у сети."
        )
    }



@app.get("/api/nearby-pharmacies")
async def nearby_pharmacies(lat: float, lon: float, radius: int = 3000):
    """Прокси поиска аптек OpenStreetMap, чтобы браузер не упирался в CORS."""
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise HTTPException(status_code=400, detail="Некорректные координаты")
    radius = max(250, min(int(radius), 20000))
    query = f'''[out:json][timeout:50];
    (node["amenity"="pharmacy"](around:{radius},{lat},{lon});
     way["amenity"="pharmacy"](around:{radius},{lat},{lon});
     relation["amenity"="pharmacy"](around:{radius},{lat},{lon}););
    out center tags;'''
    # Несколько публичных Overpass-серверов: если один перегружен, пробуем другой.
    endpoints = [
        "https://overpass.kumi.systems/api/interpreter",
        "https://overpass.private.coffee/api/interpreter",
        "https://overpass-api.de/api/interpreter",
    ]
    last_error = "неизвестная ошибка"
    payload = None
    # Уменьшаем нагрузку: пробуем серверы по очереди, а успешный результат
    # сохраняем локально на 12 часов для повторного поиска в той же зоне.
    cache_key = f"{round(lat, 2)}:{round(lon, 2)}:{radius}"
    cached = None
    try:
        if PHARMACY_CACHE_FILE.exists():
            cache_data = json.loads(PHARMACY_CACHE_FILE.read_text(encoding="utf-8"))
            cached = cache_data.get(cache_key)
            if cached and time.time() - cached.get("saved_at", 0) < PHARMACY_CACHE_TTL:
                cached_payload = cached.get("payload")
                if isinstance(cached_payload, dict):
                    payload = cached_payload
    except Exception:
        cached = None
    
    if payload is None:
        for endpoint in endpoints:
            request = Request(
                endpoint,
                data=urlencode({"data": query}).encode("utf-8"),
                headers={"User-Agent": "MedFinder/1.0 (pharmacy finder)", "Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
                method="POST",
            )
            try:
                with urlopen(request, timeout=35) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                break
            except Exception as exc:
                last_error = str(exc)
    print("OSM last_error:", repr(last_error))

    if payload is None:
        # Если OSM упал, отдаём ранее сохранённые аптеки для близкой области,
        # помечая ответ как кешированный и не выдавая его за свежий.
        try:
            if PHARMACY_CACHE_FILE.exists():
                cache_data = json.loads(PHARMACY_CACHE_FILE.read_text(encoding="utf-8"))
                for entry in cache_data.values():
                    if isinstance(entry.get("payload"), dict):
                        payload = entry["payload"]
                        cache_fallback = True
                        break
        except Exception:
            payload = None
        if payload is None:
            raise HTTPException(status_code=502, detail=f"Сервисы OpenStreetMap временно не отвечают. Попробуйте позже. Последняя ошибка: {last_error}")
    else:
        cache_fallback = False
        try:
            cache_data = {}
            if PHARMACY_CACHE_FILE.exists():
                cache_data = json.loads(PHARMACY_CACHE_FILE.read_text(encoding="utf-8"))
            cache_data[cache_key] = {"saved_at": time.time(), "payload": payload}
            PHARMACY_CACHE_FILE.write_text(json.dumps(cache_data, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
    elements = payload.get("elements", [])
    result = []
    for item in elements:
        tags = item.get("tags") or {}
        item_lat = item.get("lat", (item.get("center") or {}).get("lat"))
        item_lon = item.get("lon", (item.get("center") or {}).get("lon"))
        if item_lat is None or item_lon is None:
            continue
        address_parts = [tags.get("addr:street"), tags.get("addr:housenumber"), tags.get("addr:suburb"), tags.get("addr:city")]
        result.append({
            "name": tags.get("name") or tags.get("brand") or "Аптека",
            "address": ", ".join(str(part) for part in address_parts if part),
            "lat": float(item_lat), "lon": float(item_lon),
            "phone": tags.get("phone") or tags.get("contact:phone") or "",
            "opening_hours": tags.get("opening_hours") or "",
            "osm_id": item.get("id"),
            "source": "OpenStreetMap",
        })
    return {"success": True, "count": len(result), "pharmacies": result, "source": "OpenStreetMap", "cached": bool(cache_fallback), "notice": "Показаны сохранённые данные" if cache_fallback else "Данные получены из OpenStreetMap"}

# Распознавание фото
@app.post("/api/ocr")
async def recognize_medicine(
    file: UploadFile = File(...)
):
    allowed_types = [
        "image/jpeg",
        "image/png",
        "image/webp"
    ]

    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail="Поддерживаются JPG, PNG и WEBP"
        )

    image_bytes = await file.read()

    if not image_bytes or len(image_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail="Пустой файл или размер больше 10 МБ"
        )

    quality_check = await run_in_threadpool(
        validate_photo_with_knn, image_bytes, file.content_type
    )

    result = await run_in_threadpool(
        recognize_image,
        image_bytes
    )

    return {
        "success": True,
        "quality_check": quality_check,
        **result
    }


# Фото лекарства + поиск аптек
@app.post("/api/scan")
async def scan_medicine(
    file: UploadFile = File(...),
    city: str = None,
    max_price: float = None
):
    allowed_types = [
        "image/jpeg",
        "image/png",
        "image/webp"
    ]

    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail="Поддерживаются JPG, PNG и WEBP"
        )

    image_bytes = await file.read()

    if not image_bytes:
        raise HTTPException(
            status_code=400,
            detail="Файл пустой"
        )

    if len(image_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail="Размер изображения больше 10 МБ"
        )

    quality_check = await run_in_threadpool(
        validate_photo_with_knn, image_bytes, file.content_type
    )

    ocr_result = await run_in_threadpool(
        recognize_image,
        image_bytes
    )

    matches = await run_in_threadpool(
        find_from_ocr,
        ocr_result
    )

    results = await run_in_threadpool(
        add_pharmacy_offers,
        matches,
        city,
        max_price
    )

    return {
        "success": True,
        "quality_check": quality_check,
        "recognized_text": ocr_result["full_text"],
        "recognized_lines": ocr_result["lines"],
        "matches_count": len(results),
        "matches": results,
        "notice": (
            "Совпадения предварительные. "
            "Проверьте название, дозировку и форму выпуска."
        )
    }