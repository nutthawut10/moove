"""Admin blueprint — Dashboard, orders, inventory, settings."""

from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from functools import wraps
from db import query, execute
from services.stock_service import (
    get_all_products, get_product, deduct_stock, add_stock, update_product, get_low_stock_products,
)
from services.notification_service import get_unread_notifications, mark_notification_read, mark_all_notifications_read
from services.line_notify_service import notify_order_confirmed
import qrcode
from io import BytesIO, StringIO
import base64
import csv

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


def admin_required(f):
    @wraps(f)
    @login_required
    def decorated(*args, **kwargs):
        if not current_user.is_admin:
            flash('คุณไม่มีสิทธิ์เข้าถึงหน้านี้', 'danger')
            return redirect(url_for('shop.catalog'))
        return f(*args, **kwargs)
    return decorated

def owner_required(f):
    @wraps(f)
    @login_required
    def decorated(*args, **kwargs):
        if getattr(current_user, 'is_owner', False) is False:
            flash('ต้องเป็นระดับ Owner หรือ Admin ขึ้นไป', 'danger')
            return redirect(url_for('admin.dashboard'))
        return f(*args, **kwargs)
    return decorated


# ── Dashboard ────────────────────────────────────────────────────
@admin_bp.route('/')
@admin_required
def dashboard():
    # Summary stats
    total_orders = query("SELECT COUNT(*) as cnt FROM orders", one=True)['cnt']
    total_revenue = query("SELECT COALESCE(SUM(total_price),0) as total FROM orders WHERE status IN ('confirmed','shipped','completed')", one=True)['total']
    pending_orders = query("SELECT COUNT(*) as cnt FROM orders WHERE status IN ('pending','paid')", one=True)['cnt']
    low_stock = get_low_stock_products()

    # Sales last 7 days
    sales_7d = query("""
        SELECT DATE(created_at) as day, SUM(total_price) as total, COUNT(*) as cnt
        FROM orders WHERE status IN ('confirmed','shipped','completed')
          AND created_at >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)
        GROUP BY DATE(created_at) ORDER BY day
    """)

    # Sales by flavor
    flavor_sales = query("""
        SELECT p.flavor_name, p.color_hex, SUM(oi.quantity) as total_qty
        FROM order_items oi
        JOIN products p ON oi.product_id=p.id
        JOIN orders o ON oi.order_id=o.id
        WHERE o.status IN ('confirmed','shipped','completed')
        GROUP BY p.id ORDER BY total_qty DESC
    """)

    return render_template('admin/dashboard.html',
                           total_orders=total_orders,
                           total_revenue=float(total_revenue),
                           pending_orders=pending_orders,
                           low_stock=low_stock,
                           sales_7d=sales_7d,
                           flavor_sales=flavor_sales)


# ── Orders management ───────────────────────────────────────────
@admin_bp.route('/orders')
@admin_required
def orders():
    status_filter = request.args.get('status', '')
    if status_filter:
        rows = query("""
            SELECT o.*, u.username, u.full_name
            FROM orders o LEFT JOIN users u ON o.user_id=u.id
            WHERE o.status=%s ORDER BY o.created_at DESC
        """, (status_filter,))
    else:
        rows = query("""
            SELECT o.*, u.username, u.full_name
            FROM orders o LEFT JOIN users u ON o.user_id=u.id
            ORDER BY o.created_at DESC
        """)
    return render_template('admin/orders.html', orders=rows, status_filter=status_filter)


@admin_bp.route('/orders/<int:order_id>')
@admin_required
def order_detail(order_id):
    order = query("""
        SELECT o.*, u.username, u.full_name, u.phone, u.email
        FROM orders o LEFT JOIN users u ON o.user_id=u.id WHERE o.id=%s
    """, (order_id,), one=True)
    if not order:
        flash('ไม่พบคำสั่งซื้อ', 'danger')
        return redirect(url_for('admin.orders'))

    items = query("""
        SELECT oi.*, p.flavor_name, p.flavor_name_th, p.color_hex
        FROM order_items oi JOIN products p ON oi.product_id=p.id
        WHERE oi.order_id=%s
    """, (order_id,))

    return render_template('admin/order_detail.html', order=order, items=items)


@admin_bp.route('/orders/<int:order_id>/confirm', methods=['POST'])
@admin_required
def confirm_order(order_id):
    order = query("SELECT * FROM orders WHERE id=%s", (order_id,), one=True)
    if not order:
        flash('ไม่พบคำสั่งซื้อ', 'danger')
        return redirect(url_for('admin.orders'))

    # Auto-deduct stock
    items = query("SELECT * FROM order_items WHERE order_id=%s", (order_id,))
    for item in items:
        success = deduct_stock(item['product_id'], item['quantity'], f'Order #{order_id} confirmed')
        if not success:
            flash(f'สต็อกไม่เพียงพอสำหรับสินค้า ID {item["product_id"]}', 'danger')
            return redirect(url_for('admin.order_detail', order_id=order_id))

    execute(
        "UPDATE orders SET status='confirmed', confirmed_at=NOW() WHERE id=%s",
        (order_id,),
    )

    # Notify
    user = query("SELECT * FROM users WHERE id=%s", (order['user_id'],), one=True) if order['user_id'] else None
    notify_order_confirmed(order_id, user['full_name'] if user else order.get('guest_name', 'Guest'))
    
    user_email = user['email'] if user else order.get('guest_email', '')
    if user_email:
        from services.email_service import notify_user_email
        user_url = url_for('shop.order_payment', order_id=order_id, _external=True)
        subject = f"✅ Moove - ออเดอร์ #{order_id} ยืนยันการชำระเงินแล้ว"
        body = f"<h3>เรียนคุณ <strong>{user['full_name'] if user else order.get('guest_name', 'ลูกค้า')}</strong></h3><p>ระบบได้ตรวจสอบและ <strong>ยืนยันการชำระเงิน</strong> สำหรับออเดอร์ <strong>#{order_id}</strong> เรียบร้อยแล้ว</p><p>สินค้าจะถูกจัดส่งในเร็วๆ นี้ คุณสามารถติดตามสถานะได้จากปุ่มด้านล่าง:</p><div style='text-align:center;'><a href='{user_url}' class='btn'>ติดตามสถานะคำสั่งซื้อ</a></div>"
        notify_user_email(user_email, subject, body)

    flash(f'ยืนยันคำสั่งซื้อ #{order_id} สำเร็จ — สต็อกถูกตัดอัตโนมัติ', 'success')
    return redirect(url_for('admin.orders'))


@admin_bp.route('/orders/<int:order_id>/status', methods=['POST'])
@admin_required
def update_order_status(order_id):
    new_status = request.form.get('status', '')
    if new_status not in ('pending', 'paid', 'confirmed', 'shipped', 'completed', 'cancelled'):
        flash('สถานะไม่ถูกต้อง', 'danger')
        return redirect(url_for('admin.order_detail', order_id=order_id))

    execute("UPDATE orders SET status=%s WHERE id=%s", (new_status, order_id))
    
    order = query("SELECT o.guest_name, o.guest_email, u.email, u.full_name FROM orders o LEFT JOIN users u ON o.user_id = u.id WHERE o.id=%s", (order_id,), one=True)
    if order:
        user_email = order['email'] or order['guest_email']
        if user_email:
            from services.email_service import notify_user_email
            user_url = url_for('shop.order_payment', order_id=order_id, _external=True)
            status_map = {'pending': 'รอชำระเงิน', 'paid': 'รอตรวจสอบสลิป', 'confirmed': 'ยืนยันแล้ว', 'shipped': 'จัดส่งแล้ว', 'completed': 'เสร็จสิ้น', 'cancelled': 'ยกเลิก'}
            status_th = status_map.get(new_status, new_status)
            subject = f"📦 Moove - อัปเดตสถานะออเดอร์ #{order_id}"
            body = f"<h3>เรียนคุณ <strong>{order['full_name'] or order['guest_name'] or 'ลูกค้า'}</strong></h3><p>สถานะออเดอร์ <strong>#{order_id}</strong> ของคุณถูกเปลี่ยนเป็น: <strong>{status_th}</strong></p><p>ขอบคุณที่ใช้บริการ Moove คุณสามารถตรวจสอบรายละเอียดได้จากปุ่มด้านล่าง:</p><div style='text-align:center;'><a href='{user_url}' class='btn'>ตรวจสอบคำสั่งซื้อ</a></div>"
            notify_user_email(user_email, subject, body)
            
    flash(f'อัปเดตสถานะเป็น {new_status} แล้ว', 'success')
    return redirect(url_for('admin.order_detail', order_id=order_id))


# ── Inventory ────────────────────────────────────────────────────
@admin_bp.route('/inventory')
@admin_required
def inventory():
    products = get_all_products(active_only=False)
    return render_template('admin/inventory.html', products=products)


@admin_bp.route('/inventory/bulk-update', methods=['POST'])
@admin_required
def inventory_bulk_update():
    products = query("SELECT id FROM products")
    updates = 0
    for p in products:
        val = request.form.get(f"add_stock_{p['id']}")
        if val and int(val) > 0:
            execute("UPDATE products SET stock_quantity = stock_quantity + %s WHERE id = %s", (int(val), p['id']))
            updates += 1
            
    if updates > 0:
        flash(f'เพิ่มสต็อกสินค้าสำเร็จ {updates} รายการ', 'success')
    return redirect(url_for('admin.inventory'))

@admin_bp.route('/inventory/<int:product_id>/update', methods=['POST'])
@admin_required
def update_inventory(product_id):
    action = request.form.get('action', '')
    qty = int(request.form.get('quantity', 0))

    if action == 'add' and qty > 0:
        add_stock(product_id, qty, 'Admin restock')
        flash(f'เพิ่มสต็อก {qty} ชิ้น สำเร็จ', 'success')
    elif action == 'set':
        update_product(product_id, stock_quantity=qty)
        flash(f'ตั้งค่าสต็อกเป็น {qty} ชิ้น', 'success')

    return redirect(url_for('admin.inventory'))


@admin_bp.route('/inventory/<int:product_id>/edit', methods=['POST'])
@admin_required
def edit_product(product_id):
    price = request.form.get('price', type=float)
    flavor_name = request.form.get('flavor_name', '').strip()
    flavor_name_th = request.form.get('flavor_name_th', '').strip()
    is_active = request.form.get('is_active') == '1'
    color_hex = request.form.get('color_hex', '#cccccc').strip()

    kwargs = {}
    if price is not None:
        kwargs['price'] = price
    if flavor_name:
        kwargs['flavor_name'] = flavor_name
    if flavor_name_th:
        kwargs['flavor_name_th'] = flavor_name_th
    kwargs['is_active'] = is_active
    
    image_file = request.files.get('image_file')
    if image_file and image_file.filename:
        ext = image_file.filename.rsplit('.', 1)[-1].lower()
        if ext in ('jpg', 'jpeg', 'png', 'webp'):
            os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
            filename = f"prod_{product_id}_{uuid.uuid4().hex[:6]}.{ext}"
            filepath = os.path.join(Config.UPLOAD_FOLDER, filename)
            image_file.save(filepath)
            kwargs['image_url'] = f'/static/uploads/{filename}'
            
    if color_hex:
        kwargs['color_hex'] = color_hex

    update_product(product_id, **kwargs)
    flash('อัปเดตข้อมูลสินค้าสำเร็จ', 'success')
    return redirect(url_for('admin.inventory'))


@admin_bp.route('/inventory/create', methods=['POST'])
@admin_required
def inventory_create():
    name_en = request.form.get('flavor_name', '')
    name_th = request.form.get('flavor_name_th', '')
    price = float(request.form.get('price', 33.33))
    stock = int(request.form.get('stock_quantity', 0))
    color_hex = request.form.get('color_hex', '#cccccc')
    is_active = 1 if request.form.get('is_active') else 0
    
    image_url = ''
    image_file = request.files.get('image_file')
    if image_file and image_file.filename:
        ext = image_file.filename.rsplit('.', 1)[-1].lower()
        if ext in ('jpg', 'jpeg', 'png', 'webp'):
            os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
            filename = f"prod_new_{uuid.uuid4().hex[:6]}.{ext}"
            filepath = os.path.join(Config.UPLOAD_FOLDER, filename)
            image_file.save(filepath)
            image_url = f'/static/uploads/{filename}'
    
    execute(
        "INSERT INTO products (flavor_name, flavor_name_th, price, stock_quantity, image_url, color_hex, is_active) VALUES (%s, %s, %s, %s, %s, %s, %s)",
        (name_en, name_th, price, stock, image_url, color_hex, is_active)
    )
    flash('เพิ่มสินค้าใหม่เรียบร้อยแล้ว', 'success')
    return redirect(url_for('admin.inventory'))


@admin_bp.route('/inventory/<int:product_id>/delete', methods=['POST'])
@admin_required
def inventory_delete(product_id):
    # Check if there are orders for this product
    orders_count = query("SELECT COUNT(*) AS cnt FROM order_items WHERE product_id=%s", (product_id,), one=True)['cnt']
    if orders_count > 0:
        # Soft delete
        execute("UPDATE products SET is_active=0 WHERE id=%s", (product_id,))
        flash('สินค้านี้มีประวัติการสั่งซื้อ ระบบจึงทำการซ่อน (Soft Delete) แทนการลบถาวร', 'info')
    else:
        # Hard delete
        execute("DELETE FROM products WHERE id=%s", (product_id,))
        flash('ลบสินค้าเรียบร้อยแล้ว', 'success')
    return redirect(url_for('admin.inventory'))


# ── Member Management ──────────────────────────────────────────────
@admin_bp.route('/users')
@admin_required
def users():
    rows = query("""
        SELECT u.*, 
               COUNT(o.id) as total_orders, 
               COALESCE(SUM(o.total_price), 0) as total_spent
        FROM users u
        LEFT JOIN orders o ON u.id = o.user_id AND o.status IN ('confirmed', 'shipped', 'completed')
        GROUP BY u.id
        ORDER BY u.created_at DESC
    """)
    return render_template('admin/users.html', users=rows)


@admin_bp.route('/users/<int:user_id>/edit', methods=['POST'])
@admin_required
def edit_user(user_id):
    # Cannot edit super admin (user_id 1) role from here to prevent locking out
    if user_id == 1 and current_user.id != 1:
        flash('ไม่สามารถแก้ไขสิทธิ์ของ Super Admin ได้', 'danger')
        return redirect(url_for('admin.users'))

    full_name = request.form.get('full_name', '').strip()
    email = request.form.get('email', '').strip()
    phone = request.form.get('phone', '').strip()
    role = request.form.get('role', 'customer')

    if role not in ('admin', 'customer'):
        role = 'customer'

    execute("""
        UPDATE users 
        SET full_name=%s, email=%s, phone=%s, role=%s
        WHERE id=%s
    """, (full_name, email, phone, role, user_id))

    flash('อัปเดตข้อมูลสมาชิกสำเร็จ', 'success')
    return redirect(url_for('admin.users'))


# ── Sales Analytics API ──────────────────────────────────────────
@admin_bp.route('/api/sales-data')
@admin_required
def sales_data():
    period = request.args.get('period', '7d')
    if period == '30d':
        days = 30
    elif period == '90d':
        days = 90
    else:
        days = 7

    daily = query("""
        SELECT DATE(created_at) as day, SUM(total_price) as total, COUNT(*) as cnt
        FROM orders WHERE status IN ('confirmed','shipped','completed')
          AND created_at >= DATE_SUB(CURDATE(), INTERVAL %s DAY)
        GROUP BY DATE(created_at) ORDER BY day
    """, (days,))

    flavors = query("""
        SELECT p.flavor_name, p.color_hex, SUM(oi.quantity) as total_qty,
               SUM(oi.quantity * oi.unit_price) as revenue
        FROM order_items oi
        JOIN products p ON oi.product_id=p.id
        JOIN orders o ON oi.order_id=o.id
        WHERE o.status IN ('confirmed','shipped','completed')
        GROUP BY p.id ORDER BY total_qty DESC
    """)

    return jsonify({
        'daily': [{'day': str(r['day']), 'total': float(r['total']), 'count': r['cnt']} for r in daily],
        'flavors': [{'name': r['flavor_name'], 'color': r['color_hex'],
                     'qty': r['total_qty'], 'revenue': float(r['revenue'])} for r in flavors],
    })


# ── Store QR Code ────────────────────────────────────────────────
@admin_bp.route('/store-qr')
@admin_required
def store_qr():
    url = request.host_url
    img = qrcode.make(url)
    buf = BytesIO()
    img.save(buf, format='PNG')
    qr_b64 = base64.b64encode(buf.getvalue()).decode('utf-8')
    return render_template('admin/store_qr.html', qr_base64=qr_b64, url=url)


# ── Stock Tracking & Reports ─────────────────────────────────────
@admin_bp.route('/reports')
@owner_required
def reports():
    period = request.args.get('period', 'monthly')
    
    if period == 'daily':
        date_filter = "DATE(o.created_at) = CURDATE()"
    elif period == 'yearly':
        date_filter = "YEAR(o.created_at) = YEAR(CURDATE())"
    elif period == 'all':
        date_filter = "1=1"
    else: # monthly
        date_filter = "YEAR(o.created_at) = YEAR(CURDATE()) AND MONTH(o.created_at) = MONTH(CURDATE())"
        
    sql_summary = f"""
        SELECT p.id, p.flavor_name, p.flavor_name_th, p.stock_quantity, p.color_hex, p.image_url,
               COALESCE(SUM(oi.quantity), 0) as total_sold,
               COALESCE(SUM(oi.quantity * oi.unit_price), 0) as total_revenue
        FROM products p
        LEFT JOIN order_items oi ON p.id = oi.product_id
        LEFT JOIN orders o ON oi.order_id = o.id AND o.status IN ('confirmed','shipped','completed') AND {date_filter}
        GROUP BY p.id
        ORDER BY total_sold DESC
    """
    summary = query(sql_summary)
    
    sql_details = f"""
        SELECT o.id as order_id, o.created_at, o.status,
               COALESCE(u.full_name, u.username, o.guest_name, 'Guest') as customer_name,
               p.flavor_name, p.color_hex, p.image_url, oi.quantity, (oi.quantity * oi.unit_price) as subtotal,
               o.coupon_code, o.discount_amount
        FROM order_items oi
        JOIN orders o ON oi.order_id = o.id
        JOIN products p ON oi.product_id = p.id
        LEFT JOIN users u ON o.user_id = u.id
        WHERE o.status IN ('confirmed','shipped','completed') AND {date_filter}
        ORDER BY o.created_at DESC
    """
    details = query(sql_details)
    
    return render_template('admin/reports.html', summary=summary, details=details, period=period)

# ── Coupons Management ───────────────────────────────────────────
@admin_bp.route('/coupons')
@admin_required
def coupons():
    rows = query("SELECT * FROM coupons ORDER BY created_at DESC")
    return render_template('admin/coupons.html', coupons=rows)

@admin_bp.route('/coupons/create', methods=['POST'])
@admin_required
def create_coupon():
    code = request.form.get('code', '').strip().upper()
    discount_type = request.form.get('discount_type')
    discount_value = request.form.get('discount_value', type=float)
    min_purchase = request.form.get('min_purchase', type=float) or 0
    max_discount = request.form.get('max_discount', type=float) or None
    usage_limit = request.form.get('usage_limit', type=int) or None
    is_active = 1 if request.form.get('is_active') else 0
    
    # Handle expires_at
    expires_at_str = request.form.get('expires_at')
    expires_at = None
    if expires_at_str:
        expires_at = datetime.strptime(expires_at_str, '%Y-%m-%dT%H:%M')

    if not code or not discount_value:
        flash('กรุณากรอกรหัสคูปองและมูลค่าส่วนลด', 'danger')
        return redirect(url_for('admin.coupons'))

    try:
        execute("""
            INSERT INTO coupons (code, discount_type, discount_value, min_purchase, max_discount, usage_limit, is_active, expires_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (code, discount_type, discount_value, min_purchase, max_discount, usage_limit, is_active, expires_at))
        flash('สร้างคูปองเรียบร้อยแล้ว', 'success')
    except Exception as e:
        flash(f'เกิดข้อผิดพลาด หรือรหัสคูปองนี้มีอยู่แล้ว ({str(e)})', 'danger')
        
    return redirect(url_for('admin.coupons'))

@admin_bp.route('/coupons/<int:coupon_id>/toggle', methods=['POST'])
@admin_required
def toggle_coupon(coupon_id):
    execute("UPDATE coupons SET is_active = NOT is_active WHERE id=%s", (coupon_id,))
    flash('อัปเดตสถานะคูปองแล้ว', 'success')
    return redirect(url_for('admin.coupons'))

@admin_bp.route('/coupons/<int:coupon_id>/delete', methods=['POST'])
@admin_required
def delete_coupon(coupon_id):
    # Check if used in orders before deleting
    used_count = query("SELECT used_count FROM coupons WHERE id=%s", (coupon_id,), one=True)
    if used_count and used_count['used_count'] > 0:
        # Soft delete or just deactivate
        execute("UPDATE coupons SET is_active=0 WHERE id=%s", (coupon_id,))
        flash('คูปองนี้ถูกใช้งานไปแล้ว ระบบจะทำการปิดการใช้งานแทนการลบถาวร', 'info')
    else:
        execute("DELETE FROM coupons WHERE id=%s", (coupon_id,))
        flash('ลบคูปองสำเร็จ', 'success')
    return redirect(url_for('admin.coupons'))


# ── Notifications API ────────────────────────────────────────────
@admin_bp.route('/api/notifications')
def api_notifications():
    notifs = get_unread_notifications()
    return jsonify(notifs)

@admin_bp.route('/api/notifications/read/<int:notif_id>', methods=['POST'])
def api_read_notification(notif_id):
    mark_notification_read(notif_id)
    return jsonify({'success': True})

@admin_bp.route('/api/notifications/read_all', methods=['POST'])
def api_read_all_notifications():
    mark_all_notifications_read()
    return jsonify({'success': True})

@admin_bp.route('/api/sales-data')
@admin_required
def api_sales_data():
    period = request.args.get('period', '7d')
    
    if period == 'today':
        date_filter = "DATE(o.created_at) = CURDATE()"
        group_by = "DATE_FORMAT(o.created_at, '%H:00')"
    elif period == '7d':
        date_filter = "o.created_at >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)"
        group_by = "DATE(o.created_at)"
    elif period == '30d':
        date_filter = "o.created_at >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)"
        group_by = "DATE(o.created_at)"
    elif period == 'this_month':
        date_filter = "YEAR(o.created_at) = YEAR(CURDATE()) AND MONTH(o.created_at) = MONTH(CURDATE())"
        group_by = "DATE(o.created_at)"
    elif period == 'this_year':
        date_filter = "YEAR(o.created_at) = YEAR(CURDATE())"
        group_by = "MONTH(o.created_at)"
    else: # all
        date_filter = "1=1"
        group_by = "DATE_FORMAT(o.created_at, '%Y-%m')"
        
    daily = query(f"""
        SELECT {group_by} as day, SUM(o.total_price) as total
        FROM orders o
        WHERE o.status IN ('confirmed','shipped','completed') AND {{date_filter}}
        GROUP BY {group_by}
        ORDER BY MIN(o.created_at)
    """.replace('{date_filter}', date_filter))
    
    flavors = query(f"""
        SELECT p.flavor_name as name, p.color_hex as color, SUM(oi.quantity) as qty
        FROM order_items oi
        JOIN products p ON oi.product_id=p.id
        JOIN orders o ON oi.order_id=o.id
        WHERE o.status IN ('confirmed','shipped','completed') AND {{date_filter}}
        GROUP BY p.id ORDER BY qty DESC
    """.replace('{date_filter}', date_filter))
    
    kpi_orders = query(f"SELECT COUNT(*) as cnt FROM orders o WHERE {{date_filter}}".replace('{date_filter}', date_filter), one=True)['cnt']
    kpi_revenue = query(f"SELECT COALESCE(SUM(total_price),0) as total FROM orders o WHERE status IN ('confirmed','shipped','completed') AND {{date_filter}}".replace('{date_filter}', date_filter), one=True)['total']
    
    kpi_aov = float(kpi_revenue) / kpi_orders if kpi_orders > 0 else 0

    return jsonify({
        'daily': daily,
        'flavors': flavors,
        'kpis': {
            'orders': kpi_orders,
            'revenue': float(kpi_revenue),
            'aov': kpi_aov
        }
    })

@admin_bp.route('/api/export-sales')
@owner_required
def export_sales():
    period = request.args.get('period', 'all')
    if period == 'daily':
        date_filter = "DATE(o.created_at) = CURDATE()"
    elif period == 'monthly':
        date_filter = "YEAR(o.created_at) = YEAR(CURDATE()) AND MONTH(o.created_at) = MONTH(CURDATE())"
    elif period == 'yearly':
        date_filter = "YEAR(o.created_at) = YEAR(CURDATE())"
    else:
        date_filter = "1=1"

    sql = f"""
        SELECT o.id, o.created_at, o.status, 
               COALESCE(u.full_name, u.username, o.guest_name, 'Guest') as customer,
               p.flavor_name, oi.quantity, oi.unit_price, (oi.quantity * oi.unit_price) as subtotal,
               o.coupon_code, o.discount_amount, o.total_price
        FROM order_items oi
        JOIN orders o ON oi.order_id = o.id
        JOIN products p ON oi.product_id = p.id
        LEFT JOIN users u ON o.user_id = u.id
        WHERE o.status IN ('confirmed','shipped','completed') AND {{date_filter}}
        ORDER BY o.created_at DESC
    """.replace('{date_filter}', date_filter)
    
    rows = query(sql)

    output = StringIO()
    output.write('\ufeff') # BOM for Excel UTF-8
    writer = csv.writer(output)
    writer.writerow(['Order ID', 'Date', 'Status', 'Customer', 'Product', 'Quantity', 'Unit Price', 'Subtotal', 'Coupon', 'Discount', 'Total Price'])
    
    for r in rows:
        dt = r['created_at'].strftime('%Y-%m-%d %H:%M:%S') if r['created_at'] else ''
        writer.writerow([r['id'], dt, r['status'], r['customer'], r['flavor_name'], r['quantity'], r['unit_price'], r['subtotal'], r['coupon_code'] or '', r['discount_amount'] or 0, r['total_price']])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-disposition": f"attachment; filename=sales_report_{period}.csv"}
    )

@admin_bp.route('/settings', methods=['GET', 'POST'])
@owner_required
def settings():
    if request.method == 'POST':
        promptpay_id = request.form.get('promptpay_id', '')
        line_notify_token = request.form.get('line_notify_token', '')
        smtp_email = request.form.get('smtp_email', '')
        smtp_password = request.form.get('smtp_password', '')
        admin_email = request.form.get('admin_email', '')
        
        execute("INSERT INTO settings (setting_key, setting_value) VALUES ('promptpay_id', %s) ON DUPLICATE KEY UPDATE setting_value=%s", (promptpay_id, promptpay_id))
        execute("INSERT INTO settings (setting_key, setting_value) VALUES ('line_notify_token', %s) ON DUPLICATE KEY UPDATE setting_value=%s", (line_notify_token, line_notify_token))
        execute("INSERT INTO settings (setting_key, setting_value) VALUES ('smtp_email', %s) ON DUPLICATE KEY UPDATE setting_value=%s", (smtp_email, smtp_email))
        execute("INSERT INTO settings (setting_key, setting_value) VALUES ('smtp_password', %s) ON DUPLICATE KEY UPDATE setting_value=%s", (smtp_password, smtp_password))
        execute("INSERT INTO settings (setting_key, setting_value) VALUES ('admin_email', %s) ON DUPLICATE KEY UPDATE setting_value=%s", (admin_email, admin_email))
        
        flash('บันทึกการตั้งค่าระบบเรียบร้อยแล้ว', 'success')
        return redirect(url_for('admin.settings'))
        
    settings_db = query("SELECT * FROM settings")
    config_dict = {s['setting_key']: s['setting_value'] for s in settings_db}
    return render_template('admin/settings.html', settings=config_dict)

