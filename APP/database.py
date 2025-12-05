import sqlite3
from sqlite3 import Connection
from datetime import datetime
import csv
import os

DB_PATH = "pharmacy.db"

# ---------------- DB Helpers ----------------
def _get_conn() -> Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def _init_db():
    conn = _get_conn()
    c = conn.cursor()

    # Users
    c.execute("""CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        password TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'user'
    )""")

    # Suppliers
    c.execute("""CREATE TABLE IF NOT EXISTS suppliers(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        phone TEXT,
        email TEXT,
        address TEXT
    )""")

    # Customers
    c.execute("""CREATE TABLE IF NOT EXISTS customers(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        phone TEXT,
        address TEXT
    )""")

    # Medicines (new schema)
    c.execute("""CREATE TABLE IF NOT EXISTS medicines(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        company_name TEXT NOT NULL,
        generic_name TEXT NOT NULL,
        type TEXT NOT NULL,
        expiry TEXT NOT NULL,
        quantity INTEGER NOT NULL DEFAULT 0,
        purchase_price REAL NOT NULL DEFAULT 0,
        selling_price REAL NOT NULL DEFAULT 0,
        reorder_point INTEGER NOT NULL DEFAULT 0,
        supplier_id INTEGER,
        FOREIGN KEY(supplier_id) REFERENCES suppliers(id)
    )""")

    # Sales
    c.execute("""CREATE TABLE IF NOT EXISTS sales(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        medicine_id INTEGER NOT NULL,
        qty INTEGER NOT NULL,
        subtotal REAL NOT NULL,
        discount_pct REAL NOT NULL DEFAULT 0,
        discount_amt REAL NOT NULL DEFAULT 0,
        tax_pct REAL NOT NULL DEFAULT 0,
        tax_amt REAL NOT NULL DEFAULT 0,
        net_total REAL NOT NULL,
        profit REAL NOT NULL,
        sale_date TEXT NOT NULL,
        sale_type TEXT NOT NULL DEFAULT 'sale',
        FOREIGN KEY(medicine_id) REFERENCES medicines(id)
    )""")

    # Check if admin user exists, if not, create it
    admin_exists = c.execute("SELECT id FROM users WHERE username=?", ("admin",)).fetchone()
    if not admin_exists:
        c.execute("INSERT INTO users(username, password, role) VALUES(?,?,?)", ("admin", "admin", "admin"))
        
    conn.commit()
    conn.close()

# ---------------- Medicines ----------------
def add_medicine(company, generic, mtype, expiry, quantity, purchase_price, selling_price, reorder_point, supplier_id):
    conn = _get_conn(); c = conn.cursor()
    c.execute("""
        INSERT INTO medicines(company_name, generic_name, type, expiry, quantity, purchase_price, selling_price, reorder_point, supplier_id)
        VALUES(?,?,?,?,?,?,?,?,?)
    """, (company, generic, mtype, expiry, quantity, purchase_price, selling_price, reorder_point, supplier_id))
    conn.commit(); conn.close()

def update_medicine(med_id, company, generic, mtype, expiry, quantity, purchase_price, selling_price, reorder_point, supplier_id):
    conn = _get_conn(); c = conn.cursor()
    c.execute("""
        UPDATE medicines SET
            company_name=?, generic_name=?, type=?, expiry=?, quantity=?,
            purchase_price=?, selling_price=?, reorder_point=?, supplier_id=?
        WHERE id=?
    """, (company, generic, mtype, expiry, quantity, purchase_price, selling_price, reorder_point, supplier_id, med_id))
    conn.commit(); conn.close()

def update_medicine_quantity(med_id, qty_change):
    conn = _get_conn(); c = conn.cursor()
    c.execute("UPDATE medicines SET quantity = quantity + ? WHERE id=?", (qty_change, med_id))
    conn.commit(); conn.close()

def delete_medicine(med_id):
    conn = _get_conn(); c = conn.cursor()
    c.execute("DELETE FROM medicines WHERE id=?", (med_id,))
    conn.commit(); conn.close()

def get_all_medicines():
    conn = _get_conn(); c = conn.cursor()
    # Explicitly use m.id for ordering
    rows = c.execute("""
        SELECT m.id, company_name, generic_name, type, expiry, quantity, reorder_point, purchase_price, selling_price, s.name as supplier 
        FROM medicines m LEFT JOIN suppliers s ON m.supplier_id = s.id
        ORDER BY m.id DESC LIMIT 300
    """).fetchall()
    conn.close(); return [tuple(r) for r in rows]

def get_medicine_for_sale_by_name(name):
    conn = _get_conn(); c = conn.cursor()
    row = c.execute("""
        SELECT id, company_name, generic_name, type, expiry, quantity, purchase_price, selling_price, reorder_point 
        FROM medicines
        WHERE company_name || ' (' || generic_name || ')' = ?
    """, (name,)).fetchone()
    conn.close(); return tuple(row) if row else None

def search_medicines(term):
    conn = _get_conn(); c = conn.cursor()
    # Explicitly use m.id for ordering
    rows = c.execute("""
        SELECT m.id, company_name, generic_name, type, expiry, quantity, reorder_point, purchase_price, selling_price, s.name as supplier
        FROM medicines m LEFT JOIN suppliers s ON m.supplier_id = s.id
        WHERE generic_name LIKE ? OR company_name LIKE ?
        ORDER BY m.id DESC LIMIT 300
    """, (f"%{term}%", f"%{term}%")).fetchall()
    conn.close(); return [tuple(r) for r in rows]

def search_medicine_names(term):
    conn = _get_conn(); c = conn.cursor()
    rows = c.execute("""
        SELECT company_name || ' (' || generic_name || ')' as full_name
        FROM medicines
        WHERE generic_name LIKE ? OR company_name LIKE ?
        LIMIT 20
    """, (f"%{term}%", f"%{term}%")).fetchall()
    conn.close(); return [row[0] for row in rows]

def export_medicines_to_csv(filepath):
    conn = _get_conn(); c = conn.cursor()
    rows = c.execute("SELECT * FROM medicines").fetchall()
    conn.close()
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "company_name", "generic_name", "type", "expiry", "quantity", "purchase_price", "selling_price", "reorder_point", "supplier_id"])
        writer.writerows(rows)

def import_medicines_from_csv(filepath):
    conn = _get_conn(); c = conn.cursor()
    inserted_count, updated_count = 0, 0
    with open(filepath, "r", newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)
        for row in reader:
            data = dict(zip(header, row))
            try:
                # Check if medicine with same company and generic name exists
                existing = c.execute("SELECT id FROM medicines WHERE company_name=? AND generic_name=?", (data["company_name"], data["generic_name"])).fetchone()
                if existing:
                    c.execute("UPDATE medicines SET type=?, expiry=?, quantity=?, purchase_price=?, selling_price=?, reorder_point=? WHERE id=?",
                              (data["type"], data["expiry"], data["quantity"], data["purchase_price"], data["selling_price"], data["reorder_point"], existing["id"]))
                    updated_count += 1
                else:
                    c.execute("INSERT INTO medicines(company_name, generic_name, type, expiry, quantity, purchase_price, selling_price, reorder_point, supplier_id) VALUES(?,?,?,?,?,?,?,?,?)",
                              (data["company_name"], data["generic_name"], data["type"], data["expiry"], data["quantity"], data["purchase_price"], data["selling_price"], data["reorder_point"], data.get("supplier_id")))
                    inserted_count += 1
            except (sqlite3.OperationalError, KeyError) as e:
                print(f"Skipping row due to error: {e}, data: {data}")
    conn.commit(); conn.close()
    return inserted_count, updated_count

def get_total_stock():
    conn = _get_conn(); c = conn.cursor()
    total = c.execute("SELECT SUM(quantity) FROM medicines").fetchone()[0]
    conn.close(); return total or 0

def get_total_stock_value():
    conn = _get_conn(); c = conn.cursor()
    total = c.execute("SELECT SUM(quantity * purchase_price) FROM medicines").fetchone()[0]
    conn.close(); return total or 0

def get_low_stock(reorder_point=None):
    conn = _get_conn(); c = conn.cursor()
    # Added a default reorder point check
    rows = c.execute("""
        SELECT id, company_name || ' (' || generic_name || ')', quantity, reorder_point
        FROM medicines
        WHERE quantity <= reorder_point
        ORDER BY quantity ASC
    """).fetchall()
    conn.close(); return [tuple(r) for r in rows]

def get_expiring_soon(days=90, details=False):
    conn = _get_conn(); c = conn.cursor()
    today = datetime.now().date()
    # Explicitly casting expiry to date and calculating difference
    rows = c.execute("""
        SELECT
            id,
            company_name || ' (' || generic_name || ')',
            expiry,
            JULIANDAY(expiry) - JULIANDAY('now') AS days_left
        FROM medicines
        WHERE days_left <= ?
        ORDER BY days_left ASC
    """, (days,)).fetchall()
    conn.close()
    return [tuple(r) for r in rows]

# ---------------- Sales ----------------
def record_sale(med_id, qty, subtotal, discount_pct, discount_amt, tax_pct, tax_amt, net_total, profit, sale_date, sale_type):
    conn = _get_conn(); c = conn.cursor()
    c.execute("""
        INSERT INTO sales(medicine_id, qty, subtotal, discount_pct, discount_amt, tax_pct, tax_amt, net_total, profit, sale_date, sale_type)
        VALUES(?,?,?,?,?,?,?,?,?,?,?)
    """, (med_id, qty, subtotal, discount_pct, discount_amt, tax_pct, tax_amt, net_total, profit, sale_date, sale_type))
    sale_id = c.lastrowid
    conn.commit(); conn.close()
    return sale_id

def get_all_sales():
    conn = _get_conn(); c = conn.cursor()
    rows = c.execute("""
        SELECT
            s.id,
            m.company_name || ' (' || m.generic_name || ')' as medicine_name,
            s.qty,
            s.net_total,
            s.profit,
            s.sale_date,
            s.sale_type
        FROM sales s
        JOIN medicines m ON s.medicine_id = m.id
        ORDER BY s.id DESC
    """).fetchall()
    conn.close(); return [tuple(r) for r in rows]

def get_trending_stock(limit=5):
    conn = _get_conn(); c = conn.cursor()
    rows = c.execute("""
        SELECT m.company_name || ' (' || m.generic_name || ')' as medicine_name, ABS(SUM(s.qty)) as total_sold
        FROM sales s
        JOIN medicines m ON s.medicine_id = m.id
        WHERE s.sale_type = 'sale'
        GROUP BY medicine_name
        ORDER BY total_sold DESC
        LIMIT ?
    """, (limit,)).fetchall()
    conn.close(); return [tuple(r) for r in rows]

def get_sales_report():
    conn = _get_conn(); c = conn.cursor()
    rows = c.execute("""
        SELECT SUBSTR(sale_date, 1, 10), SUM(net_total)
        FROM sales
        GROUP BY SUBSTR(sale_date, 1, 10)
        ORDER BY SUBSTR(sale_date, 1, 10) DESC
    """).fetchall()
    conn.close(); return [tuple(r) for r in rows]

def get_sale_details(sale_id):
    conn = _get_conn(); c = conn.cursor()
    row = c.execute("""
        SELECT s.id, m.company_name || ' (' || m.generic_name || ')', m.type, s.qty, m.selling_price, s.subtotal,
        s.discount_pct, s.discount_amt, s.tax_pct, s.tax_amt, s.net_total, s.sale_date
        FROM sales s JOIN medicines m ON s.medicine_id = m.id
        WHERE s.id = ?
    """, (sale_id,)).fetchone()
    conn.close(); return tuple(row) if row else None

# ---------------- Customers ----------------
def add_customer(name, phone, address):
    conn = _get_conn(); c = conn.cursor()
    c.execute("INSERT INTO customers(name, phone, address) VALUES(?,?,?)", (name, phone, address))
    conn.commit(); conn.close()

def delete_customer(customer_id):
    conn = _get_conn(); c = conn.cursor()
    c.execute("DELETE FROM customers WHERE id=?", (customer_id,)); conn.commit(); conn.close()

def get_all_customers():
    conn = _get_conn(); c = conn.cursor()
    rows = c.execute("SELECT id, name, phone, address FROM customers ORDER BY id DESC LIMIT 300").fetchall()
    conn.close(); return [tuple(r) for r in rows]

# ---------------- Suppliers ----------------
def add_supplier(name, phone, email, address):
    conn = _get_conn(); c = conn.cursor()
    c.execute("INSERT INTO suppliers(name, phone, email, address) VALUES(?,?,?,?)", (name, phone, email, address))
    conn.commit(); conn.close()

def delete_supplier(supplier_id):
    conn = _get_conn(); c = conn.cursor()
    c.execute("DELETE FROM suppliers WHERE id=?", (supplier_id,))
    conn.commit()
    conn.close()

def get_all_suppliers():
    conn = _get_conn(); c = conn.cursor()
    rows = c.execute("SELECT id, name, phone, email, address FROM suppliers ORDER BY id DESC LIMIT 300").fetchall()
    conn.close(); return [tuple(r) for r in rows]

# ---------------- Users ----------------
def check_credentials(username, password):
    conn = _get_conn(); c = conn.cursor()
    r = c.execute("SELECT role FROM users WHERE username=? AND password=?", (username, password)).fetchone()
    conn.close()
    return (True, r["role"]) if r else (False, None)

def add_user(username, password, role="user"):
    conn = _get_conn(); c = conn.cursor()
    c.execute("INSERT INTO users(username, password, role) VALUES(?,?,?)", (username, password, role)); conn.commit(); conn.close()

def update_password(username, new_password):
    conn = _get_conn(); c = conn.cursor()
    c.execute("UPDATE users SET password=? WHERE username=?", (new_password, username)); conn.commit(); conn.close()

def get_all_users():
    conn = _get_conn(); c = conn.cursor()
    rows = c.execute("SELECT id, username, role FROM users ORDER BY id DESC").fetchall()
    conn.close()
    return [tuple(r) for r in rows]

def delete_user(user_id):
    conn = _get_conn(); c = conn.cursor()
    c.execute("DELETE FROM users WHERE id=?", (user_id,))
    conn.commit()
    conn.close()

_init_db()