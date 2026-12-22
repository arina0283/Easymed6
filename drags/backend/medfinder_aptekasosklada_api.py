"""Public catalog + branch-level availability adapter for MedFinder.
Uses observed public endpoints from Apteka So Sklada. Does not order or buy.
Install: py -m pip install requests
"""
import requests
from urllib.parse import quote

BASE = "https://www.aptekasosklada.kz"
TIMEOUT = 25
HEADERS = {"User-Agent": "Mozilla/5.0 MedFinder/1.0", "Accept": "application/json"}

def search_catalog(query: str, city: str = "Алматы", limit: int = 20):
    """Search medicine names in the public catalog and return normalized results."""
    query = (query or "").strip()
    if len(query) < 2:
        return []
    url = f"{BASE}/api/catalog"
    params = {
        "limit": limit, "offset": 0, "prescription": "all",
        "sort": "relevance", "q": query, "relaxed": 1, "facets": 0,
    }
    response = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
    response.raise_for_status()
    payload = response.json()
    products = payload.get("products", [])
    results = []
    for product in products:
        product_id = product.get("id")
        if not product_id:
            continue
        availability = get_product_availability(product_id, city)
        results.append({
            "product_id": product_id,
            "name": product.get("name"),
            "mnn": product.get("mnn"),
            "brand": product.get("brand"),
            "manufacturer": product.get("manufacturer"),
            "price_catalog_tenge": product.get("price"),
            "catalog_in_stock": product.get("inStock"),
            "stock_pharmacies_catalog": product.get("stockPharmacies"),
            "stock_source_date": product.get("stockSourceDate"),
            "stock_stale": product.get("stockStale"),
            "source_url": BASE + "/product/" + product.get("slug", ""),
            "city": availability.get("city", city),
            "branch_count": availability.get("total", 0),
            "branches": availability.get("pharmacies", []),
            "data_source": "Apteka So Sklada public API",
        })
    return results

def get_product_availability(product_id: str, city: str = "Алматы"):
    """Get branch-specific availability and price for a catalog product."""
    url = f"{BASE}/api/availability/{quote(product_id, safe='')}"
    response = requests.get(
        url, params={"city": city}, headers=HEADERS, timeout=TIMEOUT
    )
    response.raise_for_status()
    data = response.json()
    branches = []
    for branch in data.get("pharmacies", []):
        branches.append({
            "pharmacy_name": branch.get("name"),
            "city": branch.get("city"),
            "address": branch.get("address"),
            "latitude": branch.get("lat"),
            "longitude": branch.get("lon"),
            "price_tenge": branch.get("price"),
            "quantity": branch.get("quantity"),
            "hours": branch.get("hours"),
            "payment_on_site": branch.get("paymentOnSite"),
            "payment_by_card": branch.get("paymentByCard"),
            "source_url": BASE + branch.get("path", ""),
        })
    data["pharmacies"] = branches
    return data

if __name__ == "__main__":
    import json
    q = input("Введите название лекарства: ").strip()
    for item in search_catalog(q):
        print(json.dumps(item, ensure_ascii=False, indent=2))
