"""Database helper — thin wrapper around PyMySQL with retry logic."""

import time
import pymysql
from config import Config

MAX_RETRIES = 3
RETRY_DELAY = 0.5


def get_db():
    """Return a new database connection with retry logic."""
    last_err = None
    for attempt in range(MAX_RETRIES):
        try:
            return pymysql.connect(
                host=Config.DB_HOST,
                port=Config.DB_PORT,
                user=Config.DB_USER,
                password=Config.DB_PASS,
                database=Config.DB_NAME,
                charset='utf8mb4',
                cursorclass=pymysql.cursors.DictCursor,
                autocommit=True,
                connect_timeout=10,
                read_timeout=10,
            )
        except Exception as e:
            last_err = e
            if attempt < MAX_RETRIES - 1:
                time.sleep(RETRY_DELAY)
    raise last_err


def query(sql, args=None, one=False):
    """Execute a SELECT and return rows."""
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, args or ())
            return cur.fetchone() if one else cur.fetchall()
    finally:
        conn.close()


def execute(sql, args=None):
    """Execute INSERT / UPDATE / DELETE and return lastrowid."""
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, args or ())
            conn.commit()
            return cur.lastrowid
    finally:
        conn.close()
