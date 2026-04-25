import os, uuid
from datetime import datetime
from flask import Flask, render_template, request, jsonify, Response
from werkzeug.utils import secure_filename
import pymysql, pymysql.cursors
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
ALLOWED_EXT   = {'jpg', 'jpeg', 'png', 'webp', 'gif'}
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXT

class ScriptNameMiddleware:
    def __init__(self, wsgi_app, script_name):
        self.app = wsgi_app
        self.script_name = script_name
    def __call__(self, environ, start_response):
        environ['SCRIPT_NAME'] = self.script_name
        return self.app(environ, start_response)

app.wsgi_app = ScriptNameMiddleware(app.wsgi_app, '/inventory')

# ── DB ────────────────────────────────────────────────────────────────────────

def get_db():
    return pymysql.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        port=int(os.getenv('DB_PORT', 3306)),
        user=os.getenv('DB_USER', 'root'),
        password=os.getenv('DB_PASSWORD', ''),
        database=os.getenv('DB_NAME', 'garage_inventory'),
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False
    )

def init_db():
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS vehicles (
                    id          VARCHAR(8)   PRIMARY KEY,
                    make        VARCHAR(100) NOT NULL,
                    model       VARCHAR(100) NOT NULL,
                    year        SMALLINT     NOT NULL,
                    vin         VARCHAR(50),
                    intake_date DATETIME     NOT NULL,
                    status      ENUM('pending','extracted','scrapped') NOT NULL DEFAULT 'pending'
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS parts (
                    id          VARCHAR(8)    PRIMARY KEY,
                    vehicle_id  VARCHAR(8),
                    name        VARCHAR(200)  NOT NULL,
                    brand       VARCHAR(100),
                    part_model  VARCHAR(100),
                    category    VARCHAR(100)  NOT NULL,
                    `condition` ENUM('new','excellent','good','fair','for-parts') NOT NULL DEFAULT 'good',
                    price       DECIMAL(10,2) NOT NULL DEFAULT 0,
                    quantity    INT           NOT NULL DEFAULT 0,
                    status      ENUM('available','out_of_stock','damaged') NOT NULL DEFAULT 'available',
                    location    VARCHAR(100),
                    image_path  VARCHAR(255),
                    created_at  DATETIME      NOT NULL,
                    FOREIGN KEY (vehicle_id) REFERENCES vehicles(id) ON DELETE SET NULL
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)
            # Add quantity/status columns safely if upgrading from old schema
            cur.execute("SELECT DATABASE() AS db")
            dbname = cur.fetchone()['db']
            cur.execute("""
                SELECT COUNT(*) AS cnt FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA=%s AND TABLE_NAME='parts' AND COLUMN_NAME='quantity'
            """, (dbname,))
            if cur.fetchone()['cnt'] == 0:
                cur.execute("ALTER TABLE parts ADD COLUMN quantity INT NOT NULL DEFAULT 0 AFTER price")

            cur.execute("ALTER TABLE parts MODIFY COLUMN status ENUM('available','out_of_stock','damaged') NOT NULL DEFAULT 'available'")
            cur.execute("UPDATE parts SET status='out_of_stock', quantity=0 WHERE status NOT IN ('available','out_of_stock','damaged')")

            cur.execute("""
                SELECT COUNT(*) AS cnt FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA=%s AND TABLE_NAME='parts' AND COLUMN_NAME='brand'
            """, (dbname,))
            if cur.fetchone()['cnt'] == 0:
                cur.execute("ALTER TABLE parts ADD COLUMN brand VARCHAR(100) NULL AFTER name")

            cur.execute("""
                SELECT COUNT(*) AS cnt FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA=%s AND TABLE_NAME='parts' AND COLUMN_NAME='part_model'
            """, (dbname,))
            if cur.fetchone()['cnt'] == 0:
                cur.execute("ALTER TABLE parts ADD COLUMN part_model VARCHAR(100) NULL AFTER brand")

            cur.execute("""
                SELECT COUNT(*) AS cnt FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA=%s AND TABLE_NAME='parts' AND COLUMN_NAME='image_path'
            """, (dbname,))
            if cur.fetchone()['cnt'] == 0:
                cur.execute("ALTER TABLE parts ADD COLUMN image_path VARCHAR(255) NULL AFTER location")

            cur.execute("""
                SELECT COUNT(*) AS cnt FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA=%s AND TABLE_NAME='transactions' AND COLUMN_NAME='quantity'
            """, (dbname,))
            if cur.fetchone()['cnt'] == 0:
                cur.execute("ALTER TABLE transactions ADD COLUMN quantity INT NOT NULL DEFAULT 1 AFTER type")
            cur.execute("""
                SELECT COUNT(*) AS cnt FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA=%s AND TABLE_NAME='transactions' AND COLUMN_NAME='invoice_number'
            """, (dbname,))
            if cur.fetchone()['cnt'] == 0:
                cur.execute("ALTER TABLE transactions ADD COLUMN invoice_number VARCHAR(20) NULL AFTER id")

            cur.execute("""
                SELECT COUNT(*) AS cnt FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA=%s AND TABLE_NAME='transactions' AND COLUMN_NAME='contact_number'
            """, (dbname,))
            if cur.fetchone()['cnt'] == 0:
                cur.execute("ALTER TABLE transactions ADD COLUMN contact_number VARCHAR(30) NULL AFTER customer_name")

            cur.execute("""
                CREATE TABLE IF NOT EXISTS transactions (
                    id             VARCHAR(8)    PRIMARY KEY,
                    invoice_number VARCHAR(20),
                    part_id        VARCHAR(8)    NOT NULL,
                    type           ENUM('IN','OUT') NOT NULL,
                    quantity       INT           NOT NULL DEFAULT 1,
                    date           DATETIME      NOT NULL,
                    amount         DECIMAL(10,2) NOT NULL DEFAULT 0,
                    customer_name  VARCHAR(200),
                    contact_number VARCHAR(30),
                    notes          TEXT,
                    FOREIGN KEY (part_id) REFERENCES parts(id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)
        db.commit()
    finally:
        db.close()

init_db()

def rows_to_dicts(rows):
    result = []
    for row in rows:
        d = {}
        for k, v in row.items():
            d[k] = str(v) if hasattr(v, 'strftime') else v
        result.append(d)
    return result

def uid():  return str(uuid.uuid4())[:8]
def now():  return datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')

# ── Pages ─────────────────────────────────────────────────────────────────────

@app.route('/')
def dashboard():
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("""
                SELECT p.*, v.make AS vehicle_make, v.model AS vehicle_model, v.year AS vehicle_year
                FROM parts p
                LEFT JOIN vehicles v ON p.vehicle_id = v.id
            """)
            parts = rows_to_dicts(cur.fetchall())
            cur.execute("SELECT * FROM vehicles ORDER BY intake_date DESC")
            vehicles = rows_to_dicts(cur.fetchall())
            cur.execute("""
                SELECT t.*, p.name AS part_name, p.brand, p.part_model,
                       v.make AS vehicle_make, v.model AS vehicle_model, v.year AS vehicle_year
                FROM transactions t
                LEFT JOIN parts p ON t.part_id = p.id
                LEFT JOIN vehicles v ON p.vehicle_id = v.id
                ORDER BY t.date DESC LIMIT 10
            """)
            transactions = rows_to_dicts(cur.fetchall())
    finally:
        db.close()

    stock_value  = sum(float(p['price']) * int(p['quantity']) for p in parts if p['status'] == 'available')
    total_sales  = sum(float(t['amount']) for t in transactions if t['type'] == 'OUT')
    units_in     = sum(int(p['quantity']) for p in parts if p['status'] == 'available')
    units_sold   = sum(int(t['quantity']) for t in transactions if t['type'] == 'OUT')
    low_stock    = [p for p in parts if p['status'] == 'available' and int(p['quantity']) <= 2]

    chart_data = [
        {"date": t['date'][:10], "amount": float(t['amount'])}
        for t in transactions if t['type'] == 'OUT'
    ][-7:]

    return render_template('dashboard.html',
        parts=parts, vehicles=vehicles, transactions=transactions,
        stock_value=stock_value, total_sales=total_sales,
        units_in=units_in, units_sold=units_sold,
        low_stock=low_stock, chart_data=chart_data,
        vehicle_count=len(vehicles))


@app.route('/inventory')
def inventory():
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("""
                SELECT p.*, v.make AS vehicle_make, v.model AS vehicle_model, v.year AS vehicle_year
                FROM parts p
                LEFT JOIN vehicles v ON p.vehicle_id = v.id
                ORDER BY p.name ASC
            """)
            parts = rows_to_dicts(cur.fetchall())
            cur.execute("SELECT id, make, model, year FROM vehicles ORDER BY intake_date DESC")
            vehicles = rows_to_dicts(cur.fetchall())
    finally:
        db.close()
    categories = sorted(set(p['category'] for p in parts))
    return render_template('inventory.html', parts=parts, vehicles=vehicles, categories=categories)


@app.route('/vehicles')
def vehicles():
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("SELECT * FROM vehicles ORDER BY intake_date DESC")
            vehicles = rows_to_dicts(cur.fetchall())
    finally:
        db.close()
    return render_template('vehicles.html', vehicles=vehicles)


@app.route('/transactions')
def transactions():
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("""
                SELECT t.*, p.name AS part_name, p.brand, p.part_model, p.category, p.location,
                       v.make AS vehicle_make, v.model AS vehicle_model, v.year AS vehicle_year
                FROM transactions t
                LEFT JOIN parts p ON t.part_id = p.id
                LEFT JOIN vehicles v ON p.vehicle_id = v.id
                ORDER BY t.date DESC
            """)
            txs = rows_to_dicts(cur.fetchall())
            cur.execute("SELECT COALESCE(SUM(quantity),0) AS total FROM transactions WHERE type='IN'")
            total_in = cur.fetchone()['total']
            cur.execute("SELECT COALESCE(SUM(quantity),0) AS total FROM transactions WHERE type='OUT'")
            total_out = cur.fetchone()['total']
            cur.execute("SELECT COALESCE(SUM(amount),0) AS total FROM transactions WHERE type='OUT'")
            total_revenue = cur.fetchone()['total']
    finally:
        db.close()
    return render_template('transactions.html', transactions=txs,
                           total_in=total_in, total_out=total_out,
                           total_revenue=float(total_revenue))


@app.route('/api/transactions/<tid>', methods=['GET'])
def api_get_transaction(tid):
    """Get a single transaction with full details for editing. If it has an invoice, get all items."""
    db = get_db()
    try:
        with db.cursor() as cur:
            # Get the transaction
            cur.execute("""
                SELECT t.*, p.name AS part_name, p.brand, p.part_model, p.category, p.location,
                       v.make AS vehicle_make, v.model AS vehicle_model, v.year AS vehicle_year
                FROM transactions t
                LEFT JOIN parts p ON t.part_id = p.id
                LEFT JOIN vehicles v ON p.vehicle_id = v.id
                WHERE t.id = %s
            """, (tid,))
            tx = cur.fetchone()
            if not tx:
                return jsonify({'success': False, 'error': 'Transaction not found'}), 404
            
            # If transaction has an invoice number, get all items in that invoice
            invoice_items = []
            if tx['invoice_number']:
                cur.execute("""
                    SELECT t.*, p.name AS part_name, p.brand, p.part_model, p.category, p.location, p.quantity as available_qty,
                           v.make AS vehicle_make, v.model AS vehicle_model, v.year AS vehicle_year
                    FROM transactions t
                    LEFT JOIN parts p ON t.part_id = p.id
                    LEFT JOIN vehicles v ON p.vehicle_id = v.id
                    WHERE t.invoice_number = %s
                    ORDER BY t.date ASC
                """, (tx['invoice_number'],))
                invoice_items = [dict(row) for row in cur.fetchall()]
            
            result = {
                'success': True,
                'transaction': dict(tx),
                'invoice_items': invoice_items,
                'has_invoice': bool(tx['invoice_number'])
            }
    finally:
        db.close()
    return jsonify(result)


@app.route('/api/transactions/invoice/<invoice_number>', methods=['PUT'])
def api_update_invoice(invoice_number):
    """Update an entire invoice - add/remove/modify items."""
    d = request.json or {}
    items = d.get('items', [])
    customer_name = d.get('customer_name', '')
    contact_number = d.get('contact_number', '')
    notes = d.get('notes', '')
    
    if not items:
        return jsonify({'success': False, 'error': 'No items provided'}), 400
    
    db = get_db()
    try:
        with db.cursor() as cur:
            # Get existing transactions for this invoice
            cur.execute("SELECT id, part_id, quantity FROM transactions WHERE invoice_number=%s", (invoice_number,))
            existing_txs = {row['id']: row for row in cur.fetchall()}
            
            # Track which transaction IDs we're keeping
            kept_tx_ids = set()
            
            # Process each item
            for item in items:
                tx_id = item.get('id')
                part_id = item['part_id']
                new_qty = int(item['quantity'])
                amount = float(item['amount'])
                
                if tx_id and tx_id in existing_txs:
                    # Update existing transaction
                    old_tx = existing_txs[tx_id]
                    old_qty = int(old_tx['quantity'])
                    qty_diff = new_qty - old_qty
                    
                    # Adjust inventory
                    if qty_diff != 0:
                        cur.execute("UPDATE parts SET quantity = quantity - %s WHERE id=%s", (qty_diff, part_id))
                        # Update status
                        cur.execute("SELECT quantity FROM parts WHERE id=%s", (part_id,))
                        part = cur.fetchone()
                        if part:
                            new_status = 'available' if int(part['quantity']) > 0 else 'out_of_stock'
                            cur.execute("UPDATE parts SET status=%s WHERE id=%s", (new_status, part_id))
                    
                    # Update transaction
                    cur.execute("""
                        UPDATE transactions 
                        SET quantity=%s, amount=%s, customer_name=%s, contact_number=%s, notes=%s
                        WHERE id=%s
                    """, (new_qty, amount, customer_name, contact_number, notes, tx_id))
                    
                    kept_tx_ids.add(tx_id)
                else:
                    # New item - create transaction
                    new_tx_id = uid()
                    
                    # Check stock availability
                    cur.execute("SELECT quantity FROM parts WHERE id=%s", (part_id,))
                    part = cur.fetchone()
                    if not part or int(part['quantity']) < new_qty:
                        return jsonify({'success': False, 'error': f'Insufficient stock for part {part_id}'}), 400
                    
                    # Deduct from inventory
                    cur.execute("UPDATE parts SET quantity = quantity - %s WHERE id=%s", (new_qty, part_id))
                    
                    # Update status
                    cur.execute("SELECT quantity FROM parts WHERE id=%s", (part_id,))
                    part = cur.fetchone()
                    if part:
                        new_status = 'available' if int(part['quantity']) > 0 else 'out_of_stock'
                        cur.execute("UPDATE parts SET status=%s WHERE id=%s", (new_status, part_id))
                    
                    # Create transaction
                    cur.execute("""
                        INSERT INTO transactions 
                        (id, invoice_number, part_id, type, quantity, date, amount, customer_name, contact_number, notes)
                        VALUES (%s, %s, %s, 'OUT', %s, %s, %s, %s, %s, %s)
                    """, (new_tx_id, invoice_number, part_id, new_qty, now(), amount, 
                          customer_name, contact_number, notes))
            
            # Delete removed transactions
            removed_tx_ids = set(existing_txs.keys()) - kept_tx_ids
            for tx_id in removed_tx_ids:
                old_tx = existing_txs[tx_id]
                # Restore inventory
                cur.execute("UPDATE parts SET quantity = quantity + %s WHERE id=%s", 
                           (old_tx['quantity'], old_tx['part_id']))
                # Update status
                cur.execute("SELECT quantity FROM parts WHERE id=%s", (old_tx['part_id'],))
                part = cur.fetchone()
                if part:
                    new_status = 'available' if int(part['quantity']) > 0 else 'out_of_stock'
                    cur.execute("UPDATE parts SET status=%s WHERE id=%s", (new_status, old_tx['part_id']))
                # Delete transaction
                cur.execute("DELETE FROM transactions WHERE id=%s", (tx_id,))
        
        db.commit()
    finally:
        db.close()
    
    return jsonify({'success': True})


@app.route('/api/transactions/<tid>', methods=['PUT'])
def api_update_transaction(tid):
    """Update a transaction (quantity, amount, customer info, notes)."""
    d = request.json or {}
    db = get_db()
    try:
        with db.cursor() as cur:
            # Get current transaction
            cur.execute("SELECT * FROM transactions WHERE id=%s", (tid,))
            old_tx = cur.fetchone()
            if not old_tx:
                return jsonify({'success': False, 'error': 'Transaction not found'}), 404
            
            old_qty = int(old_tx['quantity'])
            new_qty = int(d.get('quantity', old_qty))
            qty_diff = new_qty - old_qty
            
            # Update part quantity if quantity changed
            if qty_diff != 0:
                part_id = old_tx['part_id']
                if old_tx['type'] == 'OUT':
                    # If OUT transaction: increasing qty means we sold more (decrease stock)
                    # decreasing qty means we sold less (increase stock)
                    cur.execute("UPDATE parts SET quantity = quantity - %s WHERE id=%s", (qty_diff, part_id))
                else:  # IN transaction
                    # If IN transaction: increasing qty means we received more (increase stock)
                    cur.execute("UPDATE parts SET quantity = quantity + %s WHERE id=%s", (qty_diff, part_id))
                
                # Update part status
                cur.execute("SELECT quantity FROM parts WHERE id=%s", (part_id,))
                part = cur.fetchone()
                if part:
                    new_status = 'available' if int(part['quantity']) > 0 else 'out_of_stock'
                    cur.execute("UPDATE parts SET status=%s WHERE id=%s", (new_status, part_id))
            
            # Update transaction
            cur.execute("""
                UPDATE transactions 
                SET quantity=%s, amount=%s, customer_name=%s, contact_number=%s, notes=%s
                WHERE id=%s
            """, (new_qty, float(d.get('amount', old_tx['amount'])),
                  d.get('customer_name', old_tx['customer_name']),
                  d.get('contact_number', old_tx['contact_number']),
                  d.get('notes', old_tx['notes']), tid))
        db.commit()
    finally:
        db.close()
    return jsonify({'success': True})


@app.route('/api/transactions/<tid>', methods=['DELETE'])
def api_delete_transaction(tid):
    """Delete a transaction and restore inventory."""
    db = get_db()
    try:
        with db.cursor() as cur:
            # Get transaction details
            cur.execute("SELECT * FROM transactions WHERE id=%s", (tid,))
            tx = cur.fetchone()
            if not tx:
                return jsonify({'success': False, 'error': 'Transaction not found'}), 404
            
            # Restore inventory
            part_id = tx['part_id']
            qty = int(tx['quantity'])
            
            if tx['type'] == 'OUT':
                # Restore stock (add back)
                cur.execute("UPDATE parts SET quantity = quantity + %s WHERE id=%s", (qty, part_id))
            else:  # IN
                # Remove stock (subtract)
                cur.execute("UPDATE parts SET quantity = quantity - %s WHERE id=%s", (qty, part_id))
            
            # Update part status
            cur.execute("SELECT quantity FROM parts WHERE id=%s", (part_id,))
            part = cur.fetchone()
            if part:
                new_status = 'available' if int(part['quantity']) > 0 else 'out_of_stock'
                cur.execute("UPDATE parts SET status=%s WHERE id=%s", (new_status, part_id))
            
            # Delete transaction
            cur.execute("DELETE FROM transactions WHERE id=%s", (tid,))
        db.commit()
    finally:
        db.close()
    return jsonify({'success': True})


@app.route('/api/transactions/<tid>/print')
def api_print_transaction(tid):
    """Get transaction details formatted for printing. Groups by invoice number."""
    db = get_db()
    try:
        with db.cursor() as cur:
            # First get the transaction to find its invoice number
            cur.execute("SELECT invoice_number FROM transactions WHERE id = %s", (tid,))
            tx = cur.fetchone()
            if not tx:
                return jsonify({'success': False, 'error': 'Transaction not found'}), 404
            
            invoice_number = tx['invoice_number']
            
            if invoice_number:
                # Get ALL transactions with the same invoice number
                cur.execute("""
                    SELECT t.*, p.name AS part_name, p.brand, p.part_model, p.category, p.location,
                           v.make AS vehicle_make, v.model AS vehicle_model, v.year AS vehicle_year
                    FROM transactions t
                    LEFT JOIN parts p ON t.part_id = p.id
                    LEFT JOIN vehicles v ON p.vehicle_id = v.id
                    WHERE t.invoice_number = %s
                    ORDER BY t.date ASC
                """, (invoice_number,))
                transactions = cur.fetchall()
            else:
                # Single transaction without invoice number
                cur.execute("""
                    SELECT t.*, p.name AS part_name, p.brand, p.part_model, p.category, p.location,
                           v.make AS vehicle_make, v.model AS vehicle_model, v.year AS vehicle_year
                    FROM transactions t
                    LEFT JOIN parts p ON t.part_id = p.id
                    LEFT JOIN vehicles v ON p.vehicle_id = v.id
                    WHERE t.id = %s
                """, (tid,))
                transactions = [cur.fetchone()]
            
            if not transactions or not transactions[0]:
                return jsonify({'success': False, 'error': 'Transaction not found'}), 404
            
            # Use first transaction for common info
            first_tx = transactions[0]
            
            # Build items list
            items = []
            grand_total = 0
            for tx in transactions:
                items.append({
                    'name': tx['part_name'],
                    'brand': tx['brand'] or '',
                    'part_model': tx['part_model'] or '',
                    'location': tx['location'] or '',
                    'quantity': int(tx['quantity']),
                    'unit_price': float(tx['amount']) / int(tx['quantity']) if int(tx['quantity']) > 0 else 0,
                    'amount': float(tx['amount'])
                })
                grand_total += float(tx['amount'])
            
            # Format as invoice data
            invoice_data = {
                'invoice_number': invoice_number or f"TXN-{first_tx['id']}",
                'date': first_tx['date'],
                'customer_name': first_tx['customer_name'] or '',
                'contact_number': first_tx['contact_number'] or '',
                'notes': first_tx['notes'] or '',
                'items': items,
                'grand_total': grand_total,
                'type': first_tx['type']
            }
    finally:
        db.close()
    return jsonify({'success': True, 'invoice': invoice_data})


# ── API: Search (cascading) ───────────────────────────────────────────────────

@app.route('/api/search/options')
def api_search_options():
    """
    Returns cascading dropdown options + popular suggestions.
    Query params: company, vehicle_name, category, part_model
    Each param filters the next level down.
    """
    company      = request.args.get('company', '').strip()
    vehicle_name = request.args.get('vehicle_name', '').strip()
    category     = request.args.get('category', '').strip()
    part_model   = request.args.get('part_model', '').strip()

    db = get_db()
    try:
        with db.cursor() as cur:

            # ── Level 1: distinct companies (vehicle makes) ───────────────────
            cur.execute("""
                SELECT DISTINCT v.make AS value, COUNT(p.id) AS part_count
                FROM vehicles v
                JOIN parts p ON p.vehicle_id = v.id
                GROUP BY v.make ORDER BY part_count DESC
            """)
            companies = cur.fetchall()

            # ── Level 2: vehicle names (models) filtered by company ───────────
            q2 = "SELECT DISTINCT v.model AS value, v.year, COUNT(p.id) AS part_count FROM vehicles v JOIN parts p ON p.vehicle_id=v.id"
            p2 = []
            if company:
                q2 += " WHERE v.make=%s"
                p2.append(company)
            q2 += " GROUP BY v.model, v.year ORDER BY part_count DESC"
            cur.execute(q2, p2)
            vehicle_names = cur.fetchall()

            # ── Level 3: categories filtered by company + vehicle ─────────────
            q3 = """SELECT DISTINCT p.category AS value, COUNT(p.id) AS part_count
                    FROM parts p JOIN vehicles v ON p.vehicle_id=v.id WHERE 1=1"""
            p3 = []
            if company:      q3 += " AND v.make=%s";  p3.append(company)
            if vehicle_name: q3 += " AND v.model=%s"; p3.append(vehicle_name)
            q3 += " GROUP BY p.category ORDER BY part_count DESC"
            cur.execute(q3, p3)
            categories = cur.fetchall()

            # ── Level 4: part models filtered by company+vehicle+category ─────
            q4 = """SELECT DISTINCT p.part_model AS value, p.brand, COUNT(p.id) AS part_count
                    FROM parts p JOIN vehicles v ON p.vehicle_id=v.id
                    WHERE p.part_model IS NOT NULL"""
            p4 = []
            if company:      q4 += " AND v.make=%s";      p4.append(company)
            if vehicle_name: q4 += " AND v.model=%s";     p4.append(vehicle_name)
            if category:     q4 += " AND p.category=%s";  p4.append(category)
            q4 += " GROUP BY p.part_model, p.brand ORDER BY part_count DESC"
            cur.execute(q4, p4)
            part_models = cur.fetchall()

            # ── Level 5: part names filtered by all above ─────────────────────
            q5 = """SELECT DISTINCT p.name AS value, p.brand, p.part_model,
                           p.quantity, p.price, p.status, p.id
                    FROM parts p JOIN vehicles v ON p.vehicle_id=v.id WHERE 1=1"""
            p5 = []
            if company:      q5 += " AND v.make=%s";          p5.append(company)
            if vehicle_name: q5 += " AND v.model=%s";         p5.append(vehicle_name)
            if category:     q5 += " AND p.category=%s";      p5.append(category)
            if part_model:   q5 += " AND p.part_model=%s";    p5.append(part_model)
            q5 += " ORDER BY p.name ASC"
            cur.execute(q5, p5)
            part_names = cur.fetchall()

            # ── Popular suggestions (top 6 by transaction count) ──────────────
            cur.execute("""
                SELECT p.name, p.brand, p.part_model, p.category,
                       v.make AS company, v.model AS vehicle_name,
                       COUNT(t.id) AS tx_count, p.quantity, p.price, p.status, p.id
                FROM transactions t
                JOIN parts p ON t.part_id = p.id
                JOIN vehicles v ON p.vehicle_id = v.id
                WHERE t.type='OUT'
                GROUP BY p.id ORDER BY tx_count DESC LIMIT 6
            """)
            popular = cur.fetchall()

    finally:
        db.close()

    return jsonify({
        'companies':    [dict(r) for r in companies],
        'vehicle_names':[dict(r) for r in vehicle_names],
        'categories':   [dict(r) for r in categories],
        'part_models':  [dict(r) for r in part_models],
        'part_names':   [dict(r) for r in part_names],
        'popular':      [dict(r) for r in popular],
    })


@app.route('/api/search/parts')
def api_search_parts():
    """Full filtered parts list for the inventory table."""
    company      = request.args.get('company', '').strip()
    vehicle_name = request.args.get('vehicle_name', '').strip()
    category     = request.args.get('category', '').strip()
    part_model   = request.args.get('part_model', '').strip()
    part_name    = request.args.get('part_name', '').strip()
    keyword      = request.args.get('q', '').strip()

    q = """SELECT p.*, v.make AS vehicle_make, v.model AS vehicle_model, v.year AS vehicle_year
           FROM parts p LEFT JOIN vehicles v ON p.vehicle_id=v.id WHERE 1=1"""
    params = []
    if company:      q += " AND v.make=%s";                    params.append(company)
    if vehicle_name: q += " AND v.model=%s";                   params.append(vehicle_name)
    if category:     q += " AND p.category=%s";                params.append(category)
    if part_model:   q += " AND p.part_model=%s";              params.append(part_model)
    if part_name:    q += " AND p.name=%s";                    params.append(part_name)
    if keyword:
        q += " AND (p.name LIKE %s OR p.brand LIKE %s OR p.part_model LIKE %s)"
        params += [f'%{keyword}%', f'%{keyword}%', f'%{keyword}%']
    q += " ORDER BY p.name ASC"

    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute(q, params)
            parts = rows_to_dicts(cur.fetchall())
    finally:
        db.close()
    return jsonify(parts)

# ── API: Parts ────────────────────────────────────────────────────────────────

@app.route('/api/parts', methods=['POST'])
def api_add_part():
    """Add stock IN — creates new part row or increments qty on existing."""
    d   = request.json
    qty = max(1, int(d.get('quantity', 1)))
    ts  = now()
    db  = get_db()
    try:
        with db.cursor() as cur:
            # Check if same part name + category already exists
            cur.execute(
                "SELECT id, quantity FROM parts WHERE name=%s AND category=%s LIMIT 1",
                (d['name'], d['category'])
            )
            existing = cur.fetchone()

            if existing and d.get('restock'):
                # Restock existing part
                pid = existing['id']
                new_qty = int(existing['quantity']) + qty
                cur.execute(
                    "UPDATE parts SET quantity=%s, status='available', price=%s WHERE id=%s",
                    (new_qty, float(d.get('price', 0)) or existing.get('price', 0), pid)
                )
            else:
                # New part entry
                pid = uid()
                cur.execute("""
                    INSERT INTO parts (id, vehicle_id, name, brand, part_model, category, `condition`, price, quantity, status, location, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'available', %s, %s)
                """, (pid, d.get('vehicle_id') or None, d['name'],
                      d.get('brand') or None, d.get('part_model') or None,
                      d['category'], d.get('condition', 'good'),
                      float(d.get('price', 0)), qty, d.get('location', ''), ts))

            # Log IN transaction
            cur.execute("""
                INSERT INTO transactions (id, part_id, type, quantity, date, amount, notes)
                VALUES (%s, %s, 'IN', %s, %s, 0, %s)
            """, (uid(), pid, qty, ts, d.get('notes', 'Stock received')))
        db.commit()
    finally:
        db.close()
    return jsonify({'success': True, 'id': pid})


@app.route('/api/parts/<pid>/sell', methods=['POST'])
def api_sell_part(pid):
    """Stock OUT — deduct qty, log transaction, set out_of_stock if qty hits 0."""
    d   = request.json or {}
    qty = max(1, int(d.get('quantity', 1)))
    ts  = now()
    db  = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("SELECT * FROM parts WHERE id=%s", (pid,))
            part = cur.fetchone()
            if not part:
                return jsonify({'success': False, 'error': 'Part not found'}), 404
            current_qty = int(part['quantity'])
            if qty > current_qty:
                return jsonify({'success': False, 'error': f'Only {current_qty} in stock'}), 400

            new_qty    = current_qty - qty
            new_status = 'available' if new_qty > 0 else 'out_of_stock'

            # Use custom amount if provided, otherwise calculate from unit price × qty
            if d.get('amount') not in (None, '', '0', 0):
                total_amt = float(d['amount'])
            else:
                total_amt = float(part['price']) * qty

            cur.execute(
                "UPDATE parts SET quantity=%s, status=%s WHERE id=%s",
                (new_qty, new_status, pid)
            )
            cur.execute("""
                INSERT INTO transactions (id, part_id, type, quantity, date, amount, customer_name, contact_number, notes)
                VALUES (%s, %s, 'OUT', %s, %s, %s, %s, %s, %s)
            """, (uid(), pid, qty, ts, total_amt,
                  d.get('customer_name', ''),
                  d.get('contact_number', ''),
                  d.get('notes', 'Sold at counter')))
        db.commit()
    finally:
        db.close()
    return jsonify({'success': True, 'new_qty': new_qty, 'new_status': new_status})


@app.route('/api/sell/bulk', methods=['POST'])
def api_sell_bulk():
    """
    Sell multiple parts in one transaction (cart checkout).
    Body: {
      customer_name, contact_number, notes,
      items: [ {part_id, quantity, amount}, ... ]
    }
    Returns invoice_number + full invoice data for printing.
    """
    d    = request.json or {}
    ts   = now()
    db   = get_db()

    # Generate invoice number: INV-YYYYMMDD-XXXX
    inv_date   = datetime.utcnow().strftime('%Y%m%d')
    inv_suffix = str(uuid.uuid4())[:4].upper()
    invoice_no = f"INV-{inv_date}-{inv_suffix}"

    customer_name  = d.get('customer_name', '')
    contact_number = d.get('contact_number', '')
    notes          = d.get('notes', 'Sold at counter')
    items          = d.get('items', [])

    if not items:
        return jsonify({'success': False, 'error': 'No items in cart'}), 400

    invoice_items = []
    errors        = []

    try:
        with db.cursor() as cur:
            for item in items:
                pid = item.get('part_id')
                qty = max(1, int(item.get('quantity', 1)))

                cur.execute("SELECT * FROM parts WHERE id=%s", (pid,))
                part = cur.fetchone()
                if not part:
                    errors.append(f"Part {pid} not found")
                    continue

                current_qty = int(part['quantity'])
                if qty > current_qty:
                    errors.append(f"'{part['name']}': only {current_qty} in stock, requested {qty}")
                    continue

                new_qty    = current_qty - qty
                new_status = 'available' if new_qty > 0 else 'out_of_stock'

                # Use provided amount or calculate
                if item.get('amount') not in (None, '', 0):
                    total_amt = float(item['amount'])
                else:
                    total_amt = float(part['price']) * qty

                cur.execute(
                    "UPDATE parts SET quantity=%s, status=%s WHERE id=%s",
                    (new_qty, new_status, pid)
                )
                cur.execute("""
                    INSERT INTO transactions
                      (id, invoice_number, part_id, type, quantity, date, amount, customer_name, contact_number, notes)
                    VALUES (%s,%s,%s,'OUT',%s,%s,%s,%s,%s,%s)
                """, (uid(), invoice_no, pid, qty, ts, total_amt,
                      customer_name, contact_number, notes))

                invoice_items.append({
                    'part_id':    pid,
                    'name':       part['name'],
                    'brand':      part.get('brand') or '',
                    'part_model': part.get('part_model') or '',
                    'location':   part.get('location') or '',
                    'quantity':   qty,
                    'unit_price': float(part['price']),
                    'amount':     total_amt,
                })

            if errors:
                db.rollback()
                return jsonify({'success': False, 'error': '; '.join(errors)}), 400

        db.commit()
    finally:
        db.close()

    grand_total = sum(i['amount'] for i in invoice_items)

    return jsonify({
        'success':        True,
        'invoice_number': invoice_no,
        'date':           ts,
        'customer_name':  customer_name,
        'contact_number': contact_number,
        'notes':          notes,
        'items':          invoice_items,
        'grand_total':    grand_total,
    })


@app.route('/api/parts/<pid>/restock', methods=['POST'])
def api_restock_part(pid):
    """Quick restock — add qty to existing part."""
    d   = request.json or {}
    qty = max(1, int(d.get('quantity', 1)))
    ts  = now()
    db  = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("SELECT * FROM parts WHERE id=%s", (pid,))
            part = cur.fetchone()
            if not part:
                return jsonify({'success': False, 'error': 'Part not found'}), 404
            new_qty = int(part['quantity']) + qty
            cur.execute(
                "UPDATE parts SET quantity=%s, status='available' WHERE id=%s",
                (new_qty, pid)
            )
            cur.execute("""
                INSERT INTO transactions (id, part_id, type, quantity, date, amount, notes)
                VALUES (%s, %s, 'IN', %s, %s, 0, %s)
            """, (uid(), pid, qty, ts, d.get('notes', 'Restock')))
        db.commit()
    finally:
        db.close()
    return jsonify({'success': True, 'new_qty': new_qty})


@app.route('/api/parts/<pid>', methods=['DELETE'])
def api_delete_part(pid):
    db = get_db()
    try:
        with db.cursor() as cur:
            # Remove image file if exists
            cur.execute("SELECT image_path FROM parts WHERE id=%s", (pid,))
            row = cur.fetchone()
            if row and row.get('image_path'):
                fpath = os.path.join(UPLOAD_FOLDER, row['image_path'])
                if os.path.exists(fpath):
                    os.remove(fpath)
            cur.execute("DELETE FROM transactions WHERE part_id=%s", (pid,))
            cur.execute("DELETE FROM parts WHERE id=%s", (pid,))
        db.commit()
    finally:
        db.close()
    return jsonify({'success': True})


@app.route('/api/parts/<pid>/image', methods=['POST'])
def api_upload_image(pid):
    """Upload or replace the image for a part."""
    if 'image' not in request.files:
        return jsonify({'success': False, 'error': 'No file provided'}), 400
    f = request.files['image']
    if not f or not allowed_file(f.filename):
        return jsonify({'success': False, 'error': 'Invalid file type. Use jpg/png/webp/gif'}), 400

    ext      = f.filename.rsplit('.', 1)[1].lower()
    filename = f'part_{pid}.{ext}'
    f.save(os.path.join(UPLOAD_FOLDER, filename))

    db = get_db()
    try:
        with db.cursor() as cur:
            # Remove old image file if different extension
            cur.execute("SELECT image_path FROM parts WHERE id=%s", (pid,))
            row = cur.fetchone()
            if row and row.get('image_path') and row['image_path'] != filename:
                old = os.path.join(UPLOAD_FOLDER, row['image_path'])
                if os.path.exists(old):
                    os.remove(old)
            cur.execute("UPDATE parts SET image_path=%s WHERE id=%s", (filename, pid))
        db.commit()
    finally:
        db.close()
    return jsonify({'success': True, 'filename': filename})

# ── API: Vehicles ─────────────────────────────────────────────────────────────

@app.route('/api/vehicles', methods=['POST'])
def api_add_vehicle():
    d   = request.json
    vid = uid()
    db  = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("""
                INSERT INTO vehicles (id, make, model, year, vin, intake_date, status)
                VALUES (%s, %s, %s, %s, %s, %s, 'pending')
            """, (vid, d['make'], d['model'], int(d['year']), d.get('vin', ''), now()))
        db.commit()
    finally:
        db.close()
    return jsonify({'success': True, 'id': vid})


@app.route('/api/vehicles/<vid>/extract', methods=['POST'])
def api_extract(vid):
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("UPDATE vehicles SET status='extracted' WHERE id=%s", (vid,))
        db.commit()
    finally:
        db.close()
    return jsonify({'success': True})


@app.route('/api/vehicles/<vid>', methods=['DELETE'])
def api_delete_vehicle(vid):
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("DELETE FROM vehicles WHERE id=%s", (vid,))
        db.commit()
    finally:
        db.close()
    return jsonify({'success': True})

# ── Export CSV ────────────────────────────────────────────────────────────────

@app.route('/api/transactions/export')
def export_csv():
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("""
                SELECT t.id, t.type, t.date, p.name AS part, p.brand, p.part_model,
                       v.make AS vehicle_make, v.model AS vehicle_model, v.year AS vehicle_year,
                       t.quantity, t.amount, t.customer_name, t.contact_number, t.notes
                FROM transactions t
                LEFT JOIN parts p ON t.part_id = p.id
                LEFT JOIN vehicles v ON p.vehicle_id = v.id
                ORDER BY t.date DESC
            """)
            rows = cur.fetchall()
    finally:
        db.close()
    lines = ['ID,Type,Date,Part,Brand,Part Model,Vehicle Make,Vehicle Model,Vehicle Year,Qty,Amount,Customer,Contact,Notes']
    for r in rows:
        lines.append(','.join(
            '"' + str(r[k] or '').replace('"', '""') + '"'
            for k in ['id','type','date','part','brand','part_model',
                      'vehicle_make','vehicle_model','vehicle_year',
                      'quantity','amount','customer_name','contact_number','notes']
        ))
    return Response('\n'.join(lines), mimetype='text/csv',
                    headers={'Content-Disposition': 'attachment;filename=transactions.csv'})

if __name__ == '__main__':
    app.run(debug=True, port=5000)
