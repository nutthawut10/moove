"""Initialise the Moove database — run once to create tables and seed data."""

import pymysql
from config import Config

conn = pymysql.connect(
    host=Config.DB_HOST,
    port=Config.DB_PORT,
    user=Config.DB_USER,
    password=Config.DB_PASS,
    charset='utf8mb4',
    autocommit=True,
)

cur = conn.cursor()

# ── Create database ──────────────────────────────────────────────
cur.execute("CREATE DATABASE IF NOT EXISTS moove_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
cur.execute("USE moove_db")

# ── Users ────────────────────────────────────────────────────────
cur.execute("""
CREATE TABLE IF NOT EXISTS users (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    username      VARCHAR(50)  UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    email         VARCHAR(100),
    full_name     VARCHAR(100),
    phone         VARCHAR(20),
    address       TEXT,
    role          ENUM('customer','admin') DEFAULT 'customer',
    created_at    DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
""")

# ── Products ─────────────────────────────────────────────────────
cur.execute("""
CREATE TABLE IF NOT EXISTS products (
    id             INT AUTO_INCREMENT PRIMARY KEY,
    flavor_name    VARCHAR(50)   NOT NULL,
    flavor_name_th VARCHAR(50),
    price          DECIMAL(10,2) NOT NULL,
    stock_quantity INT           DEFAULT 0,
    image_url      VARCHAR(255),
    color_hex      VARCHAR(7),
    is_active      BOOLEAN       DEFAULT TRUE,
    updated_at     DATETIME      DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
""")

# ── Orders ───────────────────────────────────────────────────────
cur.execute("""
CREATE TABLE IF NOT EXISTS orders (
    id               INT AUTO_INCREMENT PRIMARY KEY,
    user_id          INT NULL,
    guest_name       VARCHAR(100),
    guest_phone      VARCHAR(20),
    total_price      DECIMAL(10,2) NOT NULL,
    status           ENUM('pending','paid','confirmed','shipped','completed','cancelled') DEFAULT 'pending',
    payment_slip_url VARCHAR(255),
    shipping_address TEXT,
    note             TEXT,
    created_at       DATETIME DEFAULT CURRENT_TIMESTAMP,
    confirmed_at     DATETIME,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
""")

# ── Order items ──────────────────────────────────────────────────
cur.execute("""
CREATE TABLE IF NOT EXISTS order_items (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    order_id   INT NOT NULL,
    product_id INT NOT NULL,
    quantity   INT NOT NULL,
    unit_price DECIMAL(10,2) NOT NULL,
    FOREIGN KEY (order_id)   REFERENCES orders(id)   ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id)  ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
""")

# ── Stock logs ───────────────────────────────────────────────────
cur.execute("""
CREATE TABLE IF NOT EXISTS stock_logs (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT NOT NULL,
    change_qty INT NOT NULL,
    reason     VARCHAR(100),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
""")

# ── Notifications ────────────────────────────────────────────────
cur.execute("""
CREATE TABLE IF NOT EXISTS notifications (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    type       VARCHAR(50),
    message    VARCHAR(255),
    link_url   VARCHAR(255),
    is_read    BOOLEAN DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
""")

# ── Settings ─────────────────────────────────────────────────────
cur.execute("""
CREATE TABLE IF NOT EXISTS settings (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    setting_key   VARCHAR(50) UNIQUE NOT NULL,
    setting_value TEXT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
""")

# ── Seed products (7 flavors) ────────────────────────────────────
flavors = [
    ('Protein Water: Lemon Splash',   'เวย์โปรตีนใส เลมอนสแปลช (20g)',   33.33, 50, '/static/images/lemonsplash.png',   '#E5D43B'),
    ('Protein Water: Mix Berry',      'เวย์โปรตีนใส มิกซ์เบอร์รี (20g)', 33.33, 50, '/static/images/mixberry.png',      '#993366'),
    ('High Protein: Plain',           'นมโปรตีนสูง จืด (30g)',          33.33, 50, '/static/images/hpmplain.png',      '#E6F0F9'),
    ('High Protein: Chocolate',       'นมโปรตีนสูง ช็อกโกแลต (30g)',     33.33, 50, '/static/images/hpmchoc.png',       '#4A3018'),
    ('High Protein: Strawberry',      'นมโปรตีนสูง สตรอว์เบอร์รี (30g)',  33.33, 50, '/static/images/hpmstraw.png',      '#E9829A'),
    ('High Protein: Thai Tea',        'นมโปรตีนสูง ชาไทย (30g)',        33.33, 50, '/static/images/hpmthaitea.png',    '#DD7333'),
    ('High Protein: Coffee',          'นมโปรตีนสูง กาแฟ (30g)',         33.33, 50, '/static/images/hpmcoffee.png',     '#3B2F2F'),
]

# Insert only if table is empty
cur.execute("SELECT COUNT(*) AS cnt FROM products")
row = cur.fetchone()
if row[0] == 0:
    cur.executemany(
        "INSERT INTO products (flavor_name, flavor_name_th, price, stock_quantity, image_url, color_hex) VALUES (%s,%s,%s,%s,%s,%s)",
        flavors,
    )
    print(f"  [OK] Seeded {len(flavors)} products")

# Seed admin user (password: admin123)
from werkzeug.security import generate_password_hash
cur.execute("SELECT COUNT(*) AS cnt FROM users WHERE role='admin'")
row = cur.fetchone()
if row[0] == 0:
    cur.execute(
        "INSERT INTO users (username, password_hash, full_name, role) VALUES (%s,%s,%s,%s)",
        ('admin', generate_password_hash('admin123'), 'Administrator', 'admin'),
    )
    print("  [OK] Created admin user (admin / admin123)")

cur.close()
conn.close()
print("\n[OK] Database initialised successfully!")
