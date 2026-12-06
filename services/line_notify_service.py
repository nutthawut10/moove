"""Line Notify integration service."""

import requests
from config import Config


def send_notify(message: str, token: str = None):
    """Send a Line Notify message. Returns True on success."""
    t = token
    if not t:
        try:
            from db import query
            row = query("SELECT setting_value FROM settings WHERE setting_key='line_notify_token'", one=True)
            if row and row['setting_value']:
                t = row['setting_value']
        except Exception:
            pass
            
    if not t:
        t = Config.LINE_NOTIFY_TOKEN
        
    if not t:
        print("[Line Notify] No token configured — skipping")
        return False

    url = "https://notify-api.line.me/api/notify"
    headers = {"Authorization": f"Bearer {t}"}
    payload = {"message": message}

    try:
        r = requests.post(url, headers=headers, data=payload, timeout=10)
        return r.status_code == 200
    except Exception as e:
        print(f"[Line Notify] Error: {e}")
        return False


def notify_new_order(order_id, items_text, total, customer_name=''):
    """Notify admin group about a new order."""
    msg = (
        f"\n🛒 คำสั่งซื้อใหม่ #{order_id}"
        f"\n👤 {customer_name}"
        f"\n📦 {items_text}"
        f"\n💰 ยอดรวม {total:,.2f} บาท"
        f"\n⏳ รอตรวจสอบการชำระเงิน"
    )
    return send_notify(msg)


def notify_order_confirmed(order_id, customer_name=''):
    """Notify that payment has been confirmed."""
    msg = (
        f"\n✅ ยืนยันชำระเงินแล้ว"
        f"\n📋 คำสั่งซื้อ #{order_id}"
        f"\n👤 {customer_name}"
        f"\nสินค้าจะถูกจัดส่งเร็วๆ นี้"
    )
    return send_notify(msg)


def notify_customer(token, order_id, items_text, total):
    """Send confirmation to customer's Line."""
    msg = (
        f"\n🥤 Moove — ยืนยันคำสั่งซื้อ"
        f"\n📋 หมายเลข #{order_id}"
        f"\n📦 {items_text}"
        f"\n💰 ยอดรวม {total:,.2f} บาท"
        f"\nกรุณาตรวจสอบความถูกต้อง"
    )
    return send_notify(msg, token=token)
