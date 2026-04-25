"""Run once to populate sample data: python seed.py"""
import sqlite3, uuid, os
from datetime import datetime, timedelta

DB = os.path.join(os.path.dirname(__file__), 'partflow.db')

# Ensure tables exist
conn0 = sqlite3.connect(DB)
conn0.executescript("""
CREATE TABLE IF NOT EXISTS vehicles (
    id TEXT PRIMARY KEY, make TEXT NOT NULL, model TEXT NOT NULL,
    year INTEGER NOT NULL, vin TEXT, intake_date TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending');
CREATE TABLE IF NOT EXISTS parts (
    id TEXT PRIMARY KEY, vehicle_id TEXT, name TEXT NOT NULL, category TEXT NOT NULL,
    condition TEXT NOT NULL DEFAULT 'good', price REAL NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'available', location TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS transactions (
    id TEXT PRIMARY KEY, part_id TEXT NOT NULL, type TEXT NOT NULL, date TEXT NOT NULL,
    amount REAL NOT NULL DEFAULT 0, customer_name TEXT, notes TEXT);
""")
conn0.commit()
conn0.close()

def uid(): return str(uuid.uuid4())[:8]

conn = sqlite3.connect(DB)
c = conn.cursor()

# Vehicles
vehicles = [
    (uid(), 'Toyota', 'Camry',   2015, '1T1YC26V6FU512345', (datetime.utcnow()-timedelta(days=14)).isoformat(), 'extracted'),
    (uid(), 'Honda',  'Civic',   2018, '2HGFC2F50JH567890', (datetime.utcnow()-timedelta(days=7)).isoformat(),  'pending'),
    (uid(), 'Ford',   'F-150',   2017, '1FTPW1E52HF512345', (datetime.utcnow()-timedelta(days=3)).isoformat(),  'pending'),
]
c.executemany("INSERT OR IGNORE INTO vehicles VALUES (?,?,?,?,?,?,?)", vehicles)

# Parts
v1 = vehicles[0][0]
parts = [
    (uid(), v1, 'Alternator',      'Electrical',    'excellent', 120.00, 'available', 'Shelf A-12', (datetime.utcnow()-timedelta(days=13)).isoformat()),
    (uid(), v1, 'Starter Motor',   'Electrical',    'good',       85.00, 'sold',      'Shelf A-14', (datetime.utcnow()-timedelta(days=13)).isoformat()),
    (uid(), v1, 'Front Bumper',    'Body',          'fair',      250.00, 'available', 'Rack 3',     (datetime.utcnow()-timedelta(days=12)).isoformat()),
    (uid(), v1, 'Engine 2.5L',     'Engine',        'good',     1800.00, 'available', 'Sector B',   (datetime.utcnow()-timedelta(days=12)).isoformat()),
    (uid(), v1, 'Radiator',        'Cooling',       'excellent',  95.00, 'available', 'Shelf C-3',  (datetime.utcnow()-timedelta(days=11)).isoformat()),
    (uid(), v1, 'Transmission',    'Transmission',  'good',      650.00, 'available', 'Floor 2',    (datetime.utcnow()-timedelta(days=10)).isoformat()),
]
c.executemany("INSERT OR IGNORE INTO parts VALUES (?,?,?,?,?,?,?,?,?)", parts)

# Transactions
txs = [
    (uid(), parts[0][0], 'IN',  (datetime.utcnow()-timedelta(days=13)).isoformat(), 0,     None,         'Extracted from Toyota Camry'),
    (uid(), parts[1][0], 'IN',  (datetime.utcnow()-timedelta(days=13)).isoformat(), 0,     None,         'Extracted from Toyota Camry'),
    (uid(), parts[1][0], 'OUT', (datetime.utcnow()-timedelta(days=5)).isoformat(),  85.00, 'John Smith', 'Sold at counter'),
    (uid(), parts[2][0], 'IN',  (datetime.utcnow()-timedelta(days=12)).isoformat(), 0,     None,         'Extracted from Toyota Camry'),
    (uid(), parts[3][0], 'IN',  (datetime.utcnow()-timedelta(days=12)).isoformat(), 0,     None,         'Extracted from Toyota Camry'),
]
c.executemany("INSERT OR IGNORE INTO transactions VALUES (?,?,?,?,?,?,?)", txs)

conn.commit()
conn.close()
print("✓ Sample data seeded successfully.")
