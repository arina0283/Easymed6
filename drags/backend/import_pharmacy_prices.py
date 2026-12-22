
import csv
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

DB_FILE = BASE_DIR / "medfinder.db"
CSV_FILE = BASE_DIR / "pharmacy_prices.csv"


def import_prices():
    if not CSV_FILE.exists():
        print("CSV-файл не найден:", CSV_FILE)
        return

    connection = sqlite3.connect(DB_FILE)
    cursor = connection.cursor()

    imported = 0
    updated = 0
    skipped = 0

    try:
        with open(
            CSV_FILE,
            "r",
            encoding="utf-8-sig",
            newline=""
        ) as file:

            reader = csv.DictReader(file)

            if not reader.fieldnames:
                print("CSV-файл пустой или отсутствует заголовок")
                return

            reader.fieldnames = [
                name.strip() for name in reader.fieldnames
            ]

            for row in reader:

                medicine_name = (
                    row.get("medicine_name") or ""
                ).strip()

                pharmacy_name = (
                    row.get("pharmacy_name") or ""
                ).strip()

                city = (row.get("city") or "").strip()
                address = (row.get("address") or "").strip()

                price_text = (
                    row.get("price_tenge") or ""
                ).strip()

                availability = (
                    row.get("availability") or "unknown"
                ).strip()

                source = (row.get("source") or "").strip()

                if not medicine_name or not pharmacy_name:
                    skipped += 1
                    continue

                # Поддержка чисел с запятой
                price_text = price_text.replace(",", ".")

                try:
                    price = float(price_text)
                except (ValueError, TypeError):
                    skipped += 1
                    continue

                # 1 тенге часто используется как заглушка
                if price <= 1:
                    print(
                        "Пропущена подозрительная цена:",
                        medicine_name,
                        price
                    )
                    skipped += 1
                    continue

                # Проверяем запись с учётом адреса
                cursor.execute("""
                    SELECT id
                    FROM pharmacy_offers
                    WHERE medicine_name = ?
                    AND pharmacy_name = ?
                    AND address = ?
                    AND source = ?
                    LIMIT 1
                """, (
                    medicine_name,
                    pharmacy_name,
                    address,
                    source
                ))

                existing = cursor.fetchone()

                if existing:

                    cursor.execute("""
                        UPDATE pharmacy_offers
                        SET city = ?,
                            price_tenge = ?,
                            availability = ?,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE id = ?
                    """, (
                        city,
                        price,
                        availability,
                        existing[0]
                    ))

                    updated += 1

                else:

                    cursor.execute("""
                        INSERT INTO pharmacy_offers (
                            medicine_name,
                            pharmacy_name,
                            city,
                            address,
                            price_tenge,
                            availability,
                            source
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (
                        medicine_name,
                        pharmacy_name,
                        city,
                        address,
                        price,
                        availability,
                        source
                    ))

                    imported += 1

        connection.commit()

        print("\nИмпорт завершён!")
        print("Добавлено:", imported)
        print("Обновлено:", updated)
        print("Пропущено:", skipped)

        cursor.execute(
            "SELECT COUNT(*) FROM pharmacy_offers"
        )

        print(
            "Всего предложений в базе:",
            cursor.fetchone()[0]
        )

    except Exception as error:
        connection.rollback()
        print("Ошибка импорта:", error)

    finally:
        connection.close()


if __name__ == "__main__":
    import_prices()
