"""Shop blueprint — Product catalog, cart, checkout."""

import os
import uuid
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify
from flask_login import login_required, current_user
from config import Config
from db import query, execute
from services.stock_service import get_all_products, get_product, check_stock, deduct_stock
from services.promptpay_service import generate_qr_base64
from services.line_notify_service import notify_new_order
from services.notification_service import create_notification

shop_bp = Blueprint('shop', __name__)


@shop_bp.route('/api/check_guest_phone', methods=['POST'])
def check_guest_phone():
    phone = request.json.get('phone', '').strip()
    if not phone:
        return jsonify({'needs_otp': False})
        
    existing_user = query("SELECT id, full_name, email, address FROM users WHERE phone=%s", (phone,), one=True)
    if existing_user:
        addr = existing_user.get('address', '')
        default_addr = query("SELECT address_text FROM user_addresses WHERE user_id=%s AND is_default=1", (existing_user['id'],), one=True)
        if default_addr:
            addr = default_addr['address_text']
            
        return jsonify({
            'needs_otp': False, 
            'is_member': True,
            'auto_fill': {
                'name': existing_user.get('full_name', ''),
                'email': existing_user.get('email', ''),
                'address': addr or ''
            }
        })
        
    previous_orders = query("SELECT id FROM orders WHERE guest_phone=%s LIMIT 1", (phone,))
    if previous_orders:
        return jsonify({'needs_otp': False, 'is_member': False})
        
    if session.get('verified_phone') == phone:
        return jsonify({'needs_otp': False, 'is_member': False, 'verified': True})
        
    return jsonify({'needs_otp': True, 'is_member': False})


# ── Product Catalog ──────────────────────────────────────────────
@shop_bp.route('/')
def catalog():
    products = get_all_products()
    return render_template('shop/catalog.html', products=products)


@shop_bp.route('/product/<int:product_id>')
def product_detail(product_id):
    product = get_product(product_id)
    if not product:
        flash('ไม่พบสินค้า', 'danger')
        return redirect(url_for('shop.catalog'))
        
    reviews = query("""
        SELECT r.*, COALESCE(u.full_name, u.username, r.guest_name, 'Guest') as reviewer_name
        FROM reviews r LEFT JOIN users u ON r.user_id=u.id
        WHERE r.product_id=%s ORDER BY r.created_at DESC
    """, (product_id,))
    
    avg = query("SELECT AVG(rating) as avg_rating, COUNT(*) as cnt FROM reviews WHERE product_id=%s", (product_id,), one=True)
    avg_rating = round(avg['avg_rating'], 1) if avg['avg_rating'] else 0
    review_count = avg['cnt']

    return render_template('shop/product_detail.html', p=product, reviews=reviews, avg_rating=avg_rating, review_count=review_count)

@shop_bp.route('/product/<int:product_id>/review', methods=['POST'])
def add_review(product_id):
    rating = int(request.form.get('rating', 5))
    comment = request.form.get('comment', '').strip()
    guest_name = request.form.get('guest_name', '').strip()
    
    user_id = current_user.id if current_user.is_authenticated else None
    
    execute(
        "INSERT INTO reviews (product_id, user_id, guest_name, rating, comment) VALUES (%s, %s, %s, %s, %s)",
        (product_id, user_id, guest_name, rating, comment)
    )
    flash('ขอบคุณสำหรับรีวิวของคุณ!', 'success')
    return redirect(url_for('shop.product_detail', product_id=product_id))

@shop_bp.route('/review/<int:review_id>/edit', methods=['POST'])
@login_required
def edit_review(review_id):
    review = query("SELECT * FROM reviews WHERE id=%s", (review_id,), one=True)
    if not review:
        flash('ไม่พบรีวิวที่ต้องการแก้ไข', 'danger')
        return redirect(request.referrer or url_for('shop.index'))
        
    if current_user.role != 'admin' and review['user_id'] != current_user.id:
        flash('คุณไม่มีสิทธิ์แก้ไขรีวิวนี้', 'danger')
        return redirect(request.referrer or url_for('shop.index'))
        
    rating = int(request.form.get('rating', review['rating']))
    comment = request.form.get('comment', '').strip()
    
    execute("UPDATE reviews SET rating=%s, comment=%s WHERE id=%s", (rating, comment, review_id))
    flash('แก้ไขรีวิวสำเร็จ', 'success')
    return redirect(url_for('shop.product_detail', product_id=review['product_id']))



# ── Cart helpers ─────────────────────────────────────────────────
def _get_cart():
    return session.get('cart', {})


def _save_cart(cart):
    session['cart'] = cart
    session.modified = True


@shop_bp.route('/cart/add', methods=['POST'])
def cart_add():
    pid = str(request.form.get('product_id', ''))
    qty = int(request.form.get('quantity', 1))
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.headers.get('Accept') == 'application/json'

    if qty <= 0:
        if is_ajax: return jsonify({'success': False, 'message': 'จำนวนไม่ถูกต้อง'})
        flash('จำนวนไม่ถูกต้อง', 'warning')
        return redirect(url_for('shop.catalog'))

    product = get_product(int(pid))
    if not product:
        if is_ajax: return jsonify({'success': False, 'message': 'ไม่พบสินค้า'})
        flash('ไม่พบสินค้า', 'danger')
        return redirect(url_for('shop.catalog'))

    cart = _get_cart()
    current_qty = cart.get(pid, 0)
    new_qty = current_qty + qty

    if new_qty > product['stock_quantity']:
        if is_ajax: return jsonify({'success': False, 'message': f'สต็อกไม่เพียงพอ (เหลือ {product["stock_quantity"]} ชิ้น)'})
        flash(f'สต็อกไม่เพียงพอ (เหลือ {product["stock_quantity"]} ชิ้น)', 'warning')
        return redirect(url_for('shop.catalog'))

    cart[pid] = new_qty
    _save_cart(cart)
    
    if is_ajax:
        return jsonify({'success': True, 'cart_count': sum(cart.values())})

    flash(f'เพิ่ม {product["flavor_name"]} ลงตะกร้าแล้ว ({qty} ขวด)', 'success')
    return redirect(url_for('shop.catalog'))

@shop_bp.route('/api/cart/offcanvas')
def api_cart_offcanvas():
    cart = _get_cart()
    items = []
    total = 0
    for pid, qty in cart.items():
        p = get_product(int(pid))
        if p:
            subtotal = (qty * 100.0) / 3.0
            items.append({**p, 'qty': qty, 'subtotal': subtotal})
    total_qty = sum(cart.values())
    total = (total_qty // 3) * 100.0 if total_qty % 3 == 0 else sum(item['subtotal'] for item in items)
    return render_template('shop/partials/cart_offcanvas.html', items=items, total=total, total_qty=total_qty)

@shop_bp.route('/api/cart/remove', methods=['POST'])
def api_cart_remove():
    pid = str(request.form.get('product_id', ''))
    cart = _get_cart()
    if pid in cart:
        del cart[pid]
        _save_cart(cart)
    return jsonify({'success': True, 'cart_count': sum(cart.values())})

@shop_bp.route('/api/cart/update', methods=['POST'])
def api_cart_update():
    pid = str(request.form.get('product_id', ''))
    qty = int(request.form.get('quantity', 0))
    cart = _get_cart()
    
    if pid in cart:
        if qty <= 0:
            del cart[pid]
        elif qty > 0:
            product = get_product(int(pid))
            if product and qty <= product['stock_quantity']:
                cart[pid] = qty
            else:
                return jsonify({'success': False, 'message': 'สต็อกไม่เพียงพอ'})
            
    _save_cart(cart)
    return jsonify({'success': True, 'cart_count': sum(cart.values())})


@shop_bp.route('/cart/update', methods=['POST'])
def cart_update():
    pid = str(request.form.get('product_id', ''))
    qty = int(request.form.get('quantity', 0))
    cart = _get_cart()
    
    if qty <= 0:
        cart.pop(pid, None)
    elif qty > 0:
        cart[pid] = qty
        
    _save_cart(cart)
    return redirect(url_for('shop.cart_view'))


@shop_bp.route('/cart/remove/<pid>')
def cart_remove(pid):
    cart = _get_cart()
    cart.pop(str(pid), None)
    _save_cart(cart)
    flash('ลบสินค้าออกจากตะกร้าแล้ว', 'info')
    return redirect(url_for('shop.cart_view'))


@shop_bp.route('/product-info')
def product_info():
    return render_template('shop/product_info.html')

@shop_bp.route('/cart')
def cart_view():
    cart = _get_cart()
    items = []
    total = 0
    for pid, qty in cart.items():
        p = get_product(int(pid))
        if p:
            subtotal = (qty * 100.0) / 3.0
            items.append({**p, 'qty': qty, 'subtotal': subtotal})
    total_qty = sum(cart.values())
    subtotal = (total_qty // 3) * 100.0 if total_qty % 3 == 0 else sum(item['subtotal'] for item in items)
    
    # Apply coupon
    discount = 0
    coupon = session.get('coupon')
    if coupon:
        if subtotal >= coupon.get('min_purchase', 0):
            if coupon['discount_type'] == 'fixed':
                discount = float(coupon['discount_value'])
            else:
                discount = subtotal * (float(coupon['discount_value']) / 100.0)
                if coupon.get('max_discount') and discount > float(coupon['max_discount']):
                    discount = float(coupon['max_discount'])
        else:
            session.pop('coupon', None) # Invalidated because cart total dropped below min
            
    total = max(0, subtotal - discount)

    return render_template('shop/cart.html', items=items, subtotal=subtotal, discount=discount, total=total, total_qty=total_qty, coupon=coupon)


# ── Cart count API ───────────────────────────────────────────────
@shop_bp.route('/cart/count')
def cart_count():
    cart = _get_cart()
    count = sum(cart.values())
    return jsonify({'count': count})

@shop_bp.route('/api/cart/apply-coupon', methods=['POST'])
def apply_coupon():
    code = request.form.get('code', '').strip().upper()
    if not code:
        session.pop('coupon', None)
        return jsonify({'success': True, 'message': 'ยกเลิกคูปองแล้ว'})
        
    c = query("SELECT * FROM coupons WHERE code=%s AND is_active=1", (code,), one=True)
    if not c:
        return jsonify({'success': False, 'message': 'คูปองไม่ถูกต้อง หรือหมดอายุ'})
        
    if c['expires_at'] and c['expires_at'] < datetime.now():
        return jsonify({'success': False, 'message': 'คูปองหมดอายุแล้ว'})
        
    if c['usage_limit'] and c['used_count'] >= c['usage_limit']:
        return jsonify({'success': False, 'message': 'คูปองนี้ถูกใช้ครบสิทธิ์แล้ว'})
        
    cart = _get_cart()
    total_qty = sum(cart.values())
    subtotal = (total_qty // 3) * 100.0 if total_qty % 3 == 0 else sum((qty * 100.0)/3.0 for pid,qty in cart.items())
    
    if float(c['min_purchase'] or 0) > subtotal:
        return jsonify({'success': False, 'message': f'ต้องมียอดซื้อขั้นต่ำ ฿{c["min_purchase"]} เพิ่อใช้คูปองนี้'})
        
    # Store coupon in session
    session['coupon'] = {
        'id': c['id'],
        'code': c['code'],
        'discount_type': c['discount_type'],
        'discount_value': float(c['discount_value']),
        'min_purchase': float(c['min_purchase'] or 0),
        'max_discount': float(c['max_discount'] or 0) if c['max_discount'] else None
    }
    
    return jsonify({'success': True, 'message': 'ใช้คูปองสำเร็จ'})


# ── Checkout ─────────────────────────────────────────────────────
@shop_bp.route('/checkout', methods=['GET', 'POST'])
def checkout():
    cart = _get_cart()
    if not cart:
        flash('ตะกร้าสินค้าว่างเปล่า', 'warning')
        return redirect(url_for('shop.catalog'))

    # Build items list
    items = []
    total = 0
    for pid, qty in cart.items():
        p = get_product(int(pid))
        if p:
            subtotal = (qty * 100.0) / 3.0
            items.append({**p, 'qty': qty, 'subtotal': subtotal})
    total_qty = sum(cart.values())
    subtotal = (total_qty // 3) * 100.0 if total_qty % 3 == 0 else sum(item['subtotal'] for item in items)
    
    discount = 0
    coupon = session.get('coupon')
    if coupon:
        if subtotal >= coupon.get('min_purchase', 0):
            if coupon['discount_type'] == 'fixed':
                discount = float(coupon['discount_value'])
            else:
                discount = subtotal * (float(coupon['discount_value']) / 100.0)
                if coupon.get('max_discount') and discount > float(coupon['max_discount']):
                    discount = float(coupon['max_discount'])
        else:
            session.pop('coupon', None)
            coupon = None
            
    total = max(0, subtotal - discount)

    if request.method == 'POST':
        if total_qty % 3 != 0:
            flash('จำนวนสินค้ารวมต้องหาร 3 ลงตัว (เช่น 3, 6, 9 ขวด)', 'warning')
            return redirect(url_for('shop.cart_view'))
        address = request.form.get('address', '').strip()
        note = request.form.get('note', '').strip()

        if not address:
            flash('กรุณากรอกที่อยู่จัดส่ง', 'danger')
            return render_template('shop/checkout.html', items=items, total=total, guest_info=session.get('chatbot_customer', {}))

        user_id = current_user.id if current_user.is_authenticated else None
        guest_name = None
        guest_phone = None

        if not user_id:
            guest_name = request.form.get('guest_name', '').strip()
            guest_phone = request.form.get('guest_phone', '').strip()
            if not guest_name or not guest_phone:
                flash('กรุณากรอกชื่อและเบอร์โทรศัพท์', 'danger')
                return render_template('shop/checkout.html', items=items, total=total)
            existing_user = query("SELECT id FROM users WHERE phone=%s", (guest_phone,), one=True)
            if existing_user:
                user_id = existing_user['id']
            else:
                # Check if this is a new number
                previous_orders = query("SELECT id FROM orders WHERE guest_phone=%s LIMIT 1", (guest_phone,))
                if not previous_orders:
                    if session.get('verified_phone') != guest_phone:
                        flash('กรุณายืนยันเบอร์โทรศัพท์ด้วย OTP สำหรับเบอร์ใหม่', 'warning')
                        return render_template('shop/checkout.html', items=items, total=total, guest_info={'guest_name': guest_name, 'guest_phone': guest_phone}, require_otp=True)

        # Verify stock one more time
        for item in items:
            if not check_stock(item['id'], item['qty']):
                flash(f'{item["flavor_name"]} สต็อกไม่เพียงพอ', 'danger')
                return redirect(url_for('shop.cart_view'))

        # Create order
        guest_email = request.form.get('guest_email', '').strip() if not user_id else None
        coupon_code = coupon['code'] if coupon else None
        
        order_id = execute(
            "INSERT INTO orders (user_id, guest_name, guest_phone, guest_email, total_price, shipping_address, note, coupon_code, discount_amount) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (user_id, guest_name, guest_phone, guest_email, total, address, note, coupon_code, discount),
        )
        
        # Update coupon usage count
        if coupon:
            execute("UPDATE coupons SET used_count = used_count + 1 WHERE id=%s", (coupon['id'],))

        # Create order items
        for item in items:
            unit_price = item['subtotal'] / item['qty'] if item['qty'] > 0 else item['price']
            execute(
                "INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (%s,%s,%s,%s)",
                (order_id, item['id'], item['qty'], unit_price),
            )

        # Clear cart and coupon
        _save_cart({})
        session.pop('coupon', None)

        # Send Line Notify & In-App Notification
        items_text = ', '.join(f"{i['flavor_name']} x{i['qty']}" for i in items)
        customer_name = current_user.full_name or current_user.username if current_user.is_authenticated else guest_name
        notify_new_order(order_id, items_text, total, customer_name)
        create_notification('new_order', f"ออเดอร์ใหม่ #{order_id} จาก {customer_name}", f"/admin/orders/{order_id}")
        
        # Send Email Notification
        from services.email_service import notify_admin_email, notify_user_email
        admin_url = url_for('admin.order_detail', order_id=order_id, _external=True)
        admin_subject = f"🔔 มีคำสั่งซื้อใหม่! ออเดอร์ #{order_id} จาก {customer_name}"
        admin_body = f"<h3>มีคำสั่งซื้อใหม่ #{order_id}</h3><p><strong>ลูกค้า:</strong> {customer_name}</p><p><strong>รายการ:</strong> {items_text}</p><p><strong>ยอดรวม:</strong> {total:,.2f} บาท</p><p><strong>ที่อยู่:</strong> {address}</p><div style='text-align:center;'><a href='{admin_url}' class='btn'>ตรวจสอบคำสั่งซื้อ</a></div>"
        notify_admin_email(admin_subject, admin_body)
        
        user_email = current_user.email if current_user.is_authenticated else request.form.get('guest_email', '').strip()
        if user_email:
            user_url = url_for('shop.order_payment', order_id=order_id, _external=True)
            user_subject = f"✅ Moove - สรุปคำสั่งซื้อ #{order_id}"
            user_body = f"<h3>ขอบคุณที่สั่งซื้อสินค้ากับ Moove!</h3><p>ออเดอร์หมายเลข <strong>#{order_id}</strong> ได้รับการบันทึกแล้ว กรุณาชำระเงินและอัปโหลดสลิปที่เว็บไซต์</p><p><strong>ยอดรวม:</strong> {total:,.2f} บาท</p><p><strong>รายการ:</strong><br>{items_text}</p><div style='text-align:center;'><a href='{user_url}' class='btn'>ชำระเงิน / อัปโหลดสลิป</a></div>"
            notify_user_email(user_email, user_subject, user_body)

        # Save phone to session for guest tracking
        if not user_id:
            session['guest_phone'] = guest_phone
            session.modified = True

        return redirect(url_for('shop.order_payment', order_id=order_id))
        
    qr_base64 = generate_qr_base64(Config.PROMPTPAY_ID, total)

    guest_info = {}
    addresses = []
    if current_user.is_authenticated:
        addresses = query("SELECT * FROM user_addresses WHERE user_id=%s ORDER BY is_default DESC, created_at DESC", (current_user.id,))
    else:
        if 'chatbot_customer' in session:
            chatbot_info = session['chatbot_customer']
            guest_info = {
                'guest_name': chatbot_info.get('name', ''),
                'guest_phone': chatbot_info.get('phone', ''),
                'shipping_address': chatbot_info.get('address', '')
            }
        elif 'guest_phone' in session:
            last_order = query("SELECT guest_name, guest_phone, shipping_address FROM orders WHERE guest_phone=%s AND user_id IS NULL ORDER BY created_at DESC LIMIT 1", (session['guest_phone'],), one=True)
            if last_order:
                guest_info = last_order

    return render_template('shop/checkout.html', items=items, total=total, qr_base64=qr_base64, guest_info=guest_info, addresses=addresses)


# ── Payment page ─────────────────────────────────────────────────
@shop_bp.route('/order/<int:order_id>/payment')
def order_payment(order_id):
    if current_user.is_authenticated:
        order = query("SELECT * FROM orders WHERE id=%s AND user_id=%s", (order_id, current_user.id), one=True)
    else:
        guest_phone = session.get('guest_phone')
        if guest_phone:
            order = query("SELECT * FROM orders WHERE id=%s AND guest_phone=%s AND user_id IS NULL", (order_id, guest_phone), one=True)
        else:
            order = None

    if not order:
        flash('ไม่พบคำสั่งซื้อ หรือคุณไม่มีสิทธิ์เข้าถึง', 'danger')
        return redirect(url_for('shop.catalog'))

    items = query("""
        SELECT oi.*, p.flavor_name, p.flavor_name_th, p.color_hex
        FROM order_items oi JOIN products p ON oi.product_id=p.id
        WHERE oi.order_id=%s
    """, (order_id,))

    pp_row = query("SELECT setting_value FROM settings WHERE setting_key='promptpay_id'", one=True)
    promptpay_id = pp_row['setting_value'] if pp_row and pp_row['setting_value'] else Config.PROMPTPAY_ID
    
    qr_base64 = generate_qr_base64(promptpay_id, float(order['total_price']))

    return render_template('shop/payment.html', order=order, items=items, qr_base64=qr_base64)


# ── Upload slip ──────────────────────────────────────────────────
@shop_bp.route('/order/<int:order_id>/upload-slip', methods=['POST'])
def upload_slip(order_id):
    if current_user.is_authenticated:
        order = query("SELECT * FROM orders WHERE id=%s AND user_id=%s", (order_id, current_user.id), one=True)
    else:
        guest_phone = session.get('guest_phone')
        if guest_phone:
            order = query("SELECT * FROM orders WHERE id=%s AND guest_phone=%s AND user_id IS NULL", (order_id, guest_phone), one=True)
        else:
            order = None

    if not order:
        flash('ไม่พบคำสั่งซื้อ หรือคุณไม่มีสิทธิ์เข้าถึง', 'danger')
        return redirect(url_for('shop.catalog'))

    file = request.files.get('slip')
    if not file or file.filename == '':
        flash('กรุณาอัปโหลดสลิปการโอนเงิน', 'danger')
        return redirect(url_for('shop.order_payment', order_id=order_id))

    # Save file
    ext = file.filename.rsplit('.', 1)[-1].lower()
    if ext not in ('jpg', 'jpeg', 'png', 'webp'):
        flash('รองรับเฉพาะไฟล์ภาพ (jpg, png, webp)', 'danger')
        return redirect(url_for('shop.order_payment', order_id=order_id))

    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
    filename = f"slip_{order_id}_{uuid.uuid4().hex[:8]}.{ext}"
    filepath = os.path.join(Config.UPLOAD_FOLDER, filename)
    file.save(filepath)

    from services.slip_scanner import verify_slip_image
    is_valid, reason = verify_slip_image(filepath, float(order['total_price']))
    customer_name = current_user.full_name or current_user.username if current_user.is_authenticated else order.get('guest_name', 'Guest')

    if is_valid:
        execute(
            "UPDATE orders SET payment_slip_url=%s, status='confirmed', confirmed_at=NOW(), verify_reason=%s WHERE id=%s",
            (f'/static/uploads/{filename}', reason, order_id),
        )
        notify_new_order(order_id, f'อัปโหลดและตรวจสอบสลิปอัตโนมัติสำเร็จ ({reason})', float(order['total_price']), customer_name)
        create_notification('slip_verified', f"ตรวจสอบสลิปอัตโนมัติ: ออเดอร์ #{order_id}", f"/admin/orders/{order_id}")
        flash('อัปโหลดและตรวจสอบสลิปอัตโนมัติสำเร็จ! ออเดอร์ของคุณยืนยันแล้ว', 'success')
    else:
        execute(
            "UPDATE orders SET payment_slip_url=%s, status='paid', verify_reason=%s WHERE id=%s",
            (f'/static/uploads/{filename}', reason, order_id),
        )
        
        # Admin Notifications for Failed Auto-Verification
        notify_new_order(order_id, f'อัปโหลดสลิปแล้ว ⚠️ แสกนสลิปไม่ผ่าน ({reason}) กรุณาตรวจสอบด้วยตนเอง', float(order['total_price']), customer_name)
        create_notification('slip_uploaded', f"⚠️ ออเดอร์ #{order_id} อัปโหลดสลิป (ต้องตรวจสอบด้วยตา)", f"/admin/orders/{order_id}")
        
        from services.email_service import notify_admin_email
        admin_url = url_for('admin.order_detail', order_id=order_id, _external=True)
        admin_subject = f"⚠️ ออเดอร์ #{order_id} ตรวจสอบสลิปอัตโนมัติไม่ผ่าน"
        admin_body = f"<h3>ออเดอร์ #{order_id} อัปโหลดรูปภาพแล้ว แต่ตรวจสอบไม่ผ่าน</h3><p><strong>ลูกค้า:</strong> {customer_name}</p><div class='alert-box'><strong>เหตุผล:</strong> {reason}</div><p>กรุณาตรวจสอบสลิปด้วยตนเองในระบบแอดมิน</p><div style='text-align:center;'><a href='{admin_url}' class='btn'>ตรวจสอบสลิปการโอนเงิน</a></div>"
        notify_admin_email(admin_subject, admin_body)

        flash('อัปโหลดสลิปสำเร็จ! ระบบรับเรื่องแล้ว รอแอดมินตรวจสอบ', 'success')

    return redirect(url_for('shop.order_detail', order_id=order_id))


# ── Order history ────────────────────────────────────────────────
@shop_bp.route('/orders', methods=['GET', 'POST'])
def order_history():
    if current_user.is_authenticated:
        orders = query(
            "SELECT * FROM orders WHERE user_id=%s ORDER BY created_at DESC",
            (current_user.id,),
        )
        return render_template('orders/history.html', orders=orders)
        
    if request.method == 'POST':
        phone = request.form.get('phone', '').strip()
        if phone:
            session['guest_phone'] = phone
            session.modified = True
            return redirect(url_for('shop.order_history'))
            
    if request.method == 'GET' and request.args.get('clear') == '1':
        session.pop('guest_phone', None)
        session.modified = True
        return redirect(url_for('shop.order_history'))
            
    phone = session.get('guest_phone')
    if phone:
        orders = query("SELECT * FROM orders WHERE guest_phone=%s AND user_id IS NULL ORDER BY created_at DESC", (phone,))
        return render_template('orders/history.html', orders=orders, phone=phone)
        
    return render_template('orders/history.html', need_phone=True)


@shop_bp.route('/order/<int:order_id>')
def order_detail(order_id):
    if current_user.is_authenticated:
        order = query("SELECT * FROM orders WHERE id=%s AND user_id=%s", (order_id, current_user.id), one=True)
    else:
        guest_phone = session.get('guest_phone')
        if guest_phone:
            order = query("SELECT * FROM orders WHERE id=%s AND guest_phone=%s AND user_id IS NULL", (order_id, guest_phone), one=True)
        else:
            order = None

    if not order:
        flash('ไม่พบคำสั่งซื้อ หรือคุณไม่มีสิทธิ์เข้าถึง', 'danger')
        return redirect(url_for('shop.catalog'))

    items = query("""
        SELECT oi.*, p.flavor_name, p.flavor_name_th, p.color_hex, p.image_url
        FROM order_items oi JOIN products p ON oi.product_id=p.id
        WHERE oi.order_id=%s
    """, (order_id,))

    return render_template('orders/detail.html', order=order, items=items)
