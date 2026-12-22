
from pathlib import Path
import sqlite3

BASE_DIR = Path(__file__).resolve().parent
DB_FILE = BASE_DIR / "medfinder.db"

connection = sqlite3.connect(DB_FILE)
cursor = connection.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS pharmacy_offers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    medicine_name TEXT NOT NULL,
    registration_number TEXT,

    pharmacy_name TEXT NOT NULL,
    city TEXT NOT NULL,
    address TEXT,

    latitude REAL,
    longitude REAL,

    price_tenge REAL,
    availability TEXT DEFAULT 'unknown',

    source TEXT,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
)
""")

cursor.execute("""
CREATE INDEX IF NOT EXISTS idx_pharmacy_medicine
ON pharmacy_offers(medicine_name)
""")

cursor.execute("""
CREATE INDEX IF NOT EXISTS idx_pharmacy_city
ON pharmacy_offers(city)
""")

connection.commit()
connection.close()

print("Таблица аптечных предложений создана!")
print(f"База данных: {DB_FILE}")
