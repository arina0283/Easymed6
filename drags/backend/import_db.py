import csv
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CSV_FILE = BASE_DIR / "data" / "medfinder_medicines_clean.csv"
DB_FILE = BASE_DIR / "medfinder.db"

if not CSV_FILE.exists():
    raise FileNotFoundError(
        f"Не найден файл: {CSV_FILE}"
    )

connection = sqlite3.connect(DB_FILE)
cursor = connection.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS medicines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    registration_number TEXT,
    trade_name TEXT,
    registration_date TEXT,
    expiry_date TEXT,
    manufacturer TEXT,
    country TEXT,
    inn TEXT,
    dosage_form TEXT,
    dispensing_form TEXT,
    atc_code TEXT,
    atc_name TEXT,
    drug_document TEXT,
    document_address TEXT
)
""")

cursor.execute("DELETE FROM medicines")

with open(
    CSV_FILE,
    "r",
    encoding="utf-8-sig",
    newline=""
) as file:

    reader = csv.DictReader(file)

    for row in reader:
        cursor.execute("""
        INSERT INTO medicines (
            registration_number,
            trade_name,
            registration_date,
            expiry_date,
            manufacturer,
            country,
            inn,
            dosage_form,
            dispensing_form,
            atc_code,
            atc_name,
            drug_document,
            document_address
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            row.get("Рег. номер", ""),
            row.get("Торговое название", ""),
            row.get("Дата регистрации", ""),
            row.get("Дата истечение", ""),
            row.get("Производитель", ""),
            row.get("Страна", ""),
            row.get("МНН", ""),
            row.get("Лек. форма", ""),
            row.get("Формы отпуска", ""),
            row.get("Код АТХ", ""),
            row.get("Наименование кода АТХ", ""),
            row.get("ДРУ", ""),
            row.get("Адрес ДРУ", "")
        ))

connection.commit()

cursor.execute("SELECT COUNT(*) FROM medicines")
count = cursor.fetchone()[0]

connection.close()

print("Импорт завершён!")
print(f"Загружено записей: {count}")
print(f"База данных: {DB_FILE}")
