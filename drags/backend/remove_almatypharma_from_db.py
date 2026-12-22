import sqlite3
from pathlib import Path
from datetime import datetime

DB = Path("medfinder.db")
if not DB.exists():
    print(f"Не найден файл базы: {DB.resolve()}")
    print("Запусти скрипт из папки backend, где лежит medfinder.db.")
    raise SystemExit(1)


backup = DB.with_name(f"medfinder_backup_before_cleanup_{datetime.now():%Y%m%d_%H%M%S}.db")
backup.write_bytes(DB.read_bytes())
print(f"Резервная копия: {backup.name}")

con = sqlite3.connect(DB)
cur = con.cursor()

tables = {row[0] for row in cur.execute(
    "SELECT name FROM sqlite_master WHERE type='table'"
).fetchall()}

if "pharmacy_offers" not in tables:
    print("Таблица pharmacy_offers не найдена. База не изменена.")
    con.close()
    raise SystemExit(0)

cols = {row[1] for row in cur.execute("PRAGMA table_info(pharmacy_offers)").fetchall()}
conditions = []
params = []

if "pharmacy_name" in cols:
    conditions.append("LOWER(COALESCE(pharmacy_name,'')) LIKE ?")
    params.append("%almaty pharma%")
if "source" in cols:
    conditions.append("LOWER(COALESCE(source,'')) LIKE ?")
    params.append("%almatypharma%")
if "address" in cols:
    conditions.append("LOWER(COALESCE(address,'')) LIKE ?")
    params.append("%ер тостык%")

if not conditions:
    print("В таблице не нашлись поля pharmacy_name/source/address для безопасной фильтрации.")
    print("База не изменена. Колонки:", ", ".join(sorted(cols)))
    con.close()
    raise SystemExit(1)

where = " OR ".join(conditions)
count = cur.execute(f"SELECT COUNT(*) FROM pharmacy_offers WHERE {where}", params).fetchone()[0]
print(f"Найдено строк Almaty Pharma для удаления: {count}")

cur.execute(f"DELETE FROM pharmacy_offers WHERE {where}", params)
con.commit()
remaining = cur.execute("SELECT COUNT(*) FROM pharmacy_offers").fetchone()[0]
con.close()

print(f"Удалено строк: {count}")
print(f"Осталось записей pharmacy_offers: {remaining}")
print("Каталог medfinder_aptekasosklada_catalog.csv не удалялся.")
print("Готово. Перезапусти FastAPI, чтобы изменения отобразились.")
