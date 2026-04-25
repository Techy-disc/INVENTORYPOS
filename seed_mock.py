"""
Seed garage_inventory with realistic mock data.
Run: python seed_mock.py
"""
import pymysql, uuid, random
from datetime import datetime, timedelta

db = pymysql.connect(host='localhost', user='root', password='',
                     database='garage_inventory',
                     cursorclass=pymysql.cursors.DictCursor)
cur = db.cursor()

def uid():  return str(uuid.uuid4())[:8]
def ts(days_ago=0, jitter=0):
    d = datetime.now() - timedelta(days=days_ago) - timedelta(hours=random.randint(0, jitter*24 if jitter else 0))
    return d.strftime('%Y-%m-%d %H:%M:%S')

# ── Clear existing data ───────────────────────────────────────────────────────
cur.execute("SET FOREIGN_KEY_CHECKS=0")
cur.execute("TRUNCATE TABLE transactions")
cur.execute("TRUNCATE TABLE parts")
cur.execute("TRUNCATE TABLE vehicles")
cur.execute("SET FOREIGN_KEY_CHECKS=1")
print("Cleared existing data.")

# ── Vehicles ──────────────────────────────────────────────────────────────────
vehicles_data = [
    ("Toyota",   "Camry",      2015, "1T1YC26V6FU512345", 90,  "extracted"),
    ("Honda",    "Civic",      2018, "2HGFC2F50JH567890", 75,  "extracted"),
    ("Ford",     "F-150",      2017, "1FTPW1E52HF512345", 60,  "extracted"),
    ("Nissan",   "Altima",     2016, "1N4AL3AP0GC123456", 50,  "extracted"),
    ("Chevrolet","Malibu",     2014, "1G1ZC5ST4EF234567", 45,  "extracted"),
    ("BMW",      "3 Series",   2013, "WBA3A5C50DF345678", 40,  "extracted"),
    ("Toyota",   "Corolla",    2019, "2T1BURHE0JC456789", 30,  "extracted"),
    ("Honda",    "Accord",     2016, "1HGCR2F30GA567890", 25,  "extracted"),
    ("Ford",     "Mustang",    2015, "1FA6P8TH0F5678901", 20,  "pending"),
    ("Hyundai",  "Elantra",    2017, "5NPD84LF3HH789012", 15,  "pending"),
    ("Kia",      "Optima",     2018, "5XXGT4L30JG890123", 10,  "pending"),
    ("Mazda",    "CX-5",       2016, "JM3KE4DY0G0901234", 8,   "pending"),
]

vehicle_ids = []
for make, model, year, vin, days_ago, status in vehicles_data:
    vid = uid()
    vehicle_ids.append((vid, make, model, year))
    cur.execute("""
        INSERT INTO vehicles (id, make, model, year, vin, intake_date, status)
        VALUES (%s,%s,%s,%s,%s,%s,%s)
    """, (vid, make, model, year, vin, ts(days_ago), status))

print(f"Inserted {len(vehicles_data)} vehicles.")

# ── Parts catalogue ───────────────────────────────────────────────────────────
# (name, brand, part_model, category, condition, price_range, location_prefix)
parts_catalogue = [
    ("Alternator",           "Bosch",      "AL-0124-325-014", "Electrical",    "excellent", (80,  150), "Shelf A"),
    ("Starter Motor",        "Denso",      "DSN-1280",        "Electrical",    "good",      (60,  120), "Shelf A"),
    ("Radiator",             "Nissens",    "NIS-62785A",      "Cooling",       "good",      (70,  130), "Shelf C"),
    ("Water Pump",           "Gates",      "GWP-1045",        "Cooling",       "excellent", (40,   90), "Shelf C"),
    ("Thermostat",           "Wahler",     "WH-3.1234",       "Cooling",       "good",      (15,   35), "Shelf C"),
    ("Engine 2.5L",          "OEM",        "ENG-2500-V4",     "Engine",        "good",      (900,1800), "Sector B"),
    ("Engine 1.8L",          "OEM",        "ENG-1800-V4",     "Engine",        "fair",      (600,1200), "Sector B"),
    ("Cylinder Head",        "OEM",        "CYL-HEAD-4CYL",   "Engine",        "good",      (200, 500), "Sector B"),
    ("Timing Belt Kit",      "Gates",      "TCK-376",         "Engine",        "excellent", (50,  120), "Shelf B"),
    ("Oil Pan",              "OEM",        "OP-2345",         "Engine",        "good",      (40,   80), "Shelf B"),
    ("Transmission Auto",    "ZF",         "ZF-6HP19",        "Transmission",  "good",      (400, 900), "Floor 1"),
    ("Transmission Manual",  "Getrag",     "GTG-285",         "Transmission",  "fair",      (300, 700), "Floor 1"),
    ("Gearbox",              "Aisin",      "AIS-AW55",        "Transmission",  "good",      (250, 600), "Floor 1"),
    ("Clutch Kit",           "LuK",        "LUK-624-3222",    "Transmission",  "excellent", (80,  180), "Shelf D"),
    ("Drive Shaft",          "GKN",        "GKN-DS-4521",     "Transmission",  "good",      (90,  200), "Shelf D"),
    ("Front Bumper",         "OEM",        "FB-TOY-CAM-15",   "Body",          "fair",      (100, 300), "Rack 1"),
    ("Rear Bumper",          "OEM",        "RB-HON-CIV-18",   "Body",          "fair",      (80,  250), "Rack 1"),
    ("Hood",                 "OEM",        "HD-FOR-F15-17",   "Body",          "good",      (120, 350), "Rack 2"),
    ("Front Door Left",      "OEM",        "FDL-NIS-ALT-16",  "Body",          "good",      (150, 400), "Rack 2"),
    ("Front Door Right",     "OEM",        "FDR-CHV-MAL-14",  "Body",          "good",      (150, 400), "Rack 2"),
    ("Rear Door Left",       "OEM",        "RDL-BMW-3S-13",   "Body",          "fair",      (120, 350), "Rack 3"),
    ("Rear Door Right",      "OEM",        "RDR-TOY-COR-19",  "Body",          "fair",      (120, 350), "Rack 3"),
    ("Fender Left",          "OEM",        "FNL-HON-ACC-16",  "Body",          "good",      (80,  200), "Rack 3"),
    ("Fender Right",         "OEM",        "FNR-FOR-MUS-15",  "Body",          "good",      (80,  200), "Rack 3"),
    ("Trunk Lid",            "OEM",        "TL-HYU-ELA-17",   "Body",          "good",      (100, 280), "Rack 4"),
    ("Front Strut Left",     "KYB",        "KYB-334816",      "Suspension",    "good",      (60,  150), "Shelf E"),
    ("Front Strut Right",    "KYB",        "KYB-334817",      "Suspension",    "good",      (60,  150), "Shelf E"),
    ("Rear Shock Left",      "Monroe",     "MON-E4516",       "Suspension",    "fair",      (40,  100), "Shelf E"),
    ("Rear Shock Right",     "Monroe",     "MON-E4517",       "Suspension",    "fair",      (40,  100), "Shelf E"),
    ("Control Arm",          "Moog",       "MOOG-RK621595",   "Suspension",    "good",      (50,  130), "Shelf E"),
    ("Brake Caliper Front",  "Brembo",     "BRE-F-85123",     "Brakes",        "excellent", (50,  120), "Shelf F"),
    ("Brake Caliper Rear",   "Brembo",     "BRE-R-85124",     "Brakes",        "good",      (40,  100), "Shelf F"),
    ("Brake Disc Front",     "Brembo",     "BRE-D-09A559-11", "Brakes",        "good",      (30,   80), "Shelf F"),
    ("Brake Disc Rear",      "Brembo",     "BRE-D-09A560-11", "Brakes",        "good",      (25,   70), "Shelf F"),
    ("ABS Module",           "Bosch",      "BSH-0265-800-591","Brakes",        "excellent", (80,  200), "Shelf F"),
    ("ECU / Engine Control", "Bosch",      "BSH-ECU-0261",    "Electrical",    "excellent", (150, 400), "Shelf A"),
    ("Fuse Box",             "OEM",        "FB-INT-2345",     "Electrical",    "good",      (40,  100), "Shelf A"),
    ("Headlight Left",       "Hella",      "HEL-1EL-008-228", "Electrical",    "good",      (60,  180), "Shelf G"),
    ("Headlight Right",      "Hella",      "HEL-1EL-008-229", "Electrical",    "good",      (60,  180), "Shelf G"),
    ("Tail Light Left",      "Valeo",      "VAL-TL-44123",    "Electrical",    "fair",      (40,  120), "Shelf G"),
    ("Tail Light Right",     "Valeo",      "VAL-TL-44124",    "Electrical",    "fair",      (40,  120), "Shelf G"),
    ("Power Window Motor",   "Bosch",      "BSH-0130-821-791","Electrical",    "good",      (30,   80), "Shelf G"),
    ("AC Compressor",        "Sanden",     "SAN-SD7H15",      "Cooling",       "good",      (120, 280), "Shelf C"),
    ("Condenser",            "Nissens",    "NIS-94813",       "Cooling",       "good",      (80,  180), "Shelf C"),
    ("Dashboard Assembly",   "OEM",        "DASH-INT-2016",   "Interior",      "good",      (150, 400), "Shelf H"),
    ("Seat Front Left",      "OEM",        "SEAT-FL-2015",    "Interior",      "good",      (100, 300), "Shelf H"),
    ("Seat Front Right",     "OEM",        "SEAT-FR-2015",    "Interior",      "good",      (100, 300), "Shelf H"),
    ("Steering Wheel",       "OEM",        "SW-MOMO-2016",    "Interior",      "excellent", (60,  180), "Shelf H"),
    ("Exhaust Manifold",     "OEM",        "EM-4CYL-2015",    "Exhaust",       "fair",      (60,  150), "Shelf I"),
    ("Catalytic Converter",  "Walker",     "WAL-16496",       "Exhaust",       "good",      (100, 350), "Shelf I"),
]

# ── Insert parts with realistic quantities ────────────────────────────────────
part_ids = []   # (pid, name, price)
extracted_vids = [v[0] for v in vehicle_ids if v[0] in
                  [vid for vid, *_ in vehicle_ids[:8]]]  # first 8 are extracted

for i, (name, brand, part_model, category, condition, price_range, loc_prefix) in enumerate(parts_catalogue):
    pid      = uid()
    price    = round(random.uniform(*price_range), 2)
    qty      = random.randint(1, 12)
    location = f"{loc_prefix}-{random.randint(1,20):02d}"
    vid      = random.choice(extracted_vids)
    created  = ts(random.randint(5, 85))
    status   = 'available' if qty > 0 else 'out_of_stock'

    cur.execute("""
        INSERT INTO parts (id, vehicle_id, name, brand, part_model, category, `condition`, price, quantity, status, location, created_at)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """, (pid, vid, name, brand, part_model, category, condition, price, qty, status, location, created))
    part_ids.append((pid, name, price, qty, created))

print(f"Inserted {len(parts_catalogue)} parts.")

# ── Transactions ──────────────────────────────────────────────────────────────
customers = [
    "Ahmed Khan", "Sara Ali", "Muhammad Raza", "Fatima Malik",
    "Usman Tariq", "Ayesha Siddiqui", "Bilal Hassan", "Zara Qureshi",
    "Imran Sheikh", "Nadia Hussain", "Kamran Baig", "Sana Mirza",
    "Asif Javed", "Hina Nawaz", "Tariq Mehmood",
]

tx_rows = []

for pid, name, price, qty, created_str in part_ids:
    created_dt = datetime.strptime(created_str, '%Y-%m-%d %H:%M:%S')

    # ── Stock IN transaction (when part was received) ─────────────────────────
    in_qty = qty + random.randint(0, 5)   # original stock received
    tx_rows.append((uid(), pid, 'IN', in_qty,
                    created_str, 0, None,
                    f'Stock received — {name}'))

    # ── Stock OUT transactions (sales over time) ──────────────────────────────
    sold_so_far = in_qty - qty             # how many have been sold
    remaining   = sold_so_far
    sale_day    = created_dt

    while remaining > 0:
        sell_qty = min(remaining, random.randint(1, 3))
        remaining -= sell_qty
        sale_day  += timedelta(days=random.randint(1, 7),
                               hours=random.randint(8, 18))
        if sale_day > datetime.now():
            break
        total = round(price * sell_qty, 2)
        tx_rows.append((uid(), pid, 'OUT', sell_qty,
                        sale_day.strftime('%Y-%m-%d %H:%M:%S'),
                        total, random.choice(customers),
                        'Sold at counter'))

random.shuffle(tx_rows)

for row in tx_rows:
    cur.execute("""
        INSERT INTO transactions (id, part_id, type, quantity, date, amount, customer_name, notes)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
    """, row)

print(f"Inserted {len(tx_rows)} transactions ({sum(1 for r in tx_rows if r[2]=='IN')} IN, {sum(1 for r in tx_rows if r[2]=='OUT')} OUT).")

db.commit()
db.close()

print("\n✓ Mock data seeded successfully.")
print(f"  Vehicles   : {len(vehicles_data)}")
print(f"  Parts      : {len(parts_catalogue)}")
print(f"  Transactions: {len(tx_rows)}")
