"""Stock management service with auto-deduct and low-stock alerts."""

from db import query, execute


LOW_STOCK_THRESHOLD = 5


def get_all_products(active_only=True):
    """Get all products, optionally only active ones."""
    if active_only:
        return query("SELECT * FROM products WHERE is_active=1 ORDER BY id")
    return query("SELECT * FROM products ORDER BY id")


def get_product(product_id):
    """Get a single product by ID."""
    return query("SELECT * FROM products WHERE id=%s", (product_id,), one=True)


def check_stock(product_id, quantity):
    """Return True if enough stock is available."""
    p = get_product(product_id)
    return p and p['stock_quantity'] >= quantity


def deduct_stock(product_id, quantity, reason='Order confirmed'):
    """Deduct stock and log the change. Returns True on success."""
    p = get_product(product_id)
    if not p or p['stock_quantity'] < quantity:
        return False

    execute(
        "UPDATE products SET stock_quantity = stock_quantity - %s WHERE id=%s",
        (quantity, product_id),
    )
    execute(
        "INSERT INTO stock_logs (product_id, change_qty, reason) VALUES (%s, %s, %s)",
        (product_id, -quantity, reason),
    )
    
    # Low Stock Alert
    new_stock = p['stock_quantity'] - quantity
    if new_stock <= LOW_STOCK_THRESHOLD:
        from services.line_notify_service import send_notify
        send_notify(f"⚠️ สต็อกต่ำ: {p['flavor_name']}\nคงเหลือ: {new_stock} ชิ้น\nกรุณาเติมสต็อก!")
        
    return True


def add_stock(product_id, quantity, reason='Manual restock'):
    """Add stock and log the change."""
    execute(
        "UPDATE products SET stock_quantity = stock_quantity + %s WHERE id=%s",
        (quantity, product_id),
    )
    execute(
        "INSERT INTO stock_logs (product_id, change_qty, reason) VALUES (%s, %s, %s)",
        (product_id, quantity, reason),
    )


def get_low_stock_products():
    """Get products with stock below threshold."""
    return query(
        "SELECT * FROM products WHERE stock_quantity < %s AND is_active=1 ORDER BY stock_quantity",
        (LOW_STOCK_THRESHOLD,),
    )


def update_product(product_id, **kwargs):
    """Update product fields dynamically."""
    allowed = {'flavor_name', 'flavor_name_th', 'price', 'stock_quantity', 'image_url', 'color_hex', 'is_active'}
    fields = {k: v for k, v in kwargs.items() if k in allowed}
    if not fields:
        return

    sets = ', '.join(f"{k}=%s" for k in fields)
    vals = list(fields.values()) + [product_id]
    execute(f"UPDATE products SET {sets} WHERE id=%s", vals)
