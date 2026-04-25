"""Migrate data from partflow.db (SQLite) → garage_inventory (MySQL). Run once."""
import sqlite3, pymysql, os

SQ = os.path.join(os.path.dirname(__file__), 'partflow.db')
if not os.path.exists(SQ):
    print("No SQLite DB found, nothing to migrate.")
    exit()

sq = sqlite3.connect(SQ)
sq.row_factory = sqlite3.Row

my = pymysql.connect(host='localhost', user='root', password='',
                     database='garage_inventory',
                     cursorclass=pymysql.cursors.DictCursor)

with my.cursor() as cur:
    # vehicles
    rows = sq.execute("SELECT * FROM vehicles").fetchall()
    for r in rows:
        cur.execute("""
            INSERT IGNORE INTO vehicles (id,make,model,year,vin,intake_date,status)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
        """, (r['id'],r['make'],r['model'],r['year'],r['vin'],
              r['intake_date'][:19],r['status']))
    print(f"Vehicles migrated: {len(rows)}")

    # parts
    rows = sq.execute("SELECT * FROM parts").fetchall()
    for r in rows:
        cur.execute("""
            INSERT IGNORE INTO parts (id,vehicle_id,name,category,`condition`,price,status,location,created_at)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (r['id'],r['vehicle_id'],r['name'],r['category'],r['condition'],
              r['price'],r['status'],r['location'],r['created_at'][:19]))
    print(f"Parts migrated: {len(rows)}")

    # transactions
    rows = sq.execute("SELECT * FROM transactions").fetchall()
    for r in rows:
        cur.execute("""
            INSERT IGNORE INTO transactions (id,part_id,type,date,amount,customer_name,notes)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
        """, (r['id'],r['part_id'],r['type'],r['date'][:19],
              r['amount'],r['customer_name'],r['notes']))
    print(f"Transactions migrated: {len(rows)}")

my.commit()
my.close()
sq.close()
print("Migration complete.")
