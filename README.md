<div align="center">
  <img src="static/icons/icon-192x192.png" alt="Moove Logo" width="88" height="88" />
  <h1>Moove — Protein Ordering System</h1>
  <p>ระบบสั่งซื้อเครื่องดื่มโปรตีนออนไลน์ครบวงจร (Protein Water & High Protein Milk) พร้อมระบบจัดการหลังบ้าน, PromptPay QR, AI แชทบอทช่วยสั่งซื้อ และแจ้งเตือนผ่าน LINE Notify</p>
  <p>Full-stack e-commerce web application for protein beverages built with Flask & MySQL — featuring bundle pricing, PromptPay QR checkout, Groq AI shopping assistant, automated LINE Notify alerts, and an interactive admin analytics dashboard.</p>

  <p>
    <img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python" />
    <img src="https://img.shields.io/badge/Flask-3.1-000000?style=flat-square&logo=flask&logoColor=white" alt="Flask" />
    <img src="https://img.shields.io/badge/MySQL-Database-4479A1?style=flat-square&logo=mysql&logoColor=white" alt="MySQL" />
    <img src="https://img.shields.io/badge/Chart.js-Analytics-FF6384?style=flat-square&logo=chartdotjs&logoColor=white" alt="Chart.js" />
    <img src="https://img.shields.io/badge/PWA-Ready-5A0FC8?style=flat-square&logo=pwa&logoColor=white" alt="PWA" />
  </p>

  <p>
    <a href="#-ภาษาไทย-thai">🇹🇭 อ่านภาษาไทย</a> •
    <a href="#-english">🇬🇧 Read in English</a> •
    <a href="#-screenshots">📸 Screenshots</a> •
    <a href="#-installation--setup">🚀 Quick Start</a>
  </p>
</div>

---

## 📸 Screenshots

| Light Mode (หน้าร้านค้า) | Dark Mode (โหมดกลางคืน) |
| :---: | :---: |
| <img src="docs/screenshots/home_light.png" alt="Storefront Light Mode" width="100%" /> | <img src="docs/screenshots/home_dark.png" alt="Storefront Dark Mode" width="100%" /> |

| Product Detail & Nutrition Facts | Admin Analytics Dashboard |
| :---: | :---: |
| <img src="docs/screenshots/product_detail.png" alt="Product Detail Page" width="100%" /> | <img src="docs/screenshots/admin_dashboard.png" alt="Admin Dashboard" width="100%" /> |

---

## 🇹🇭 ภาษาไทย (Thai)

### เกี่ยวกับโปรเจกต์
**Moove** เป็นเว็บแอปพลิเคชันร้านค้าออนไลน์สำหรับสั่งซื้อเครื่องดื่มโปรตีน (Protein Water และ High Protein Milk) ที่ตั้งใจออกแบบให้ใช้งานง่ายทั้งบนมือถือและคอมพิวเตอร์ รองรับการติดตั้งเป็น **PWA (Progressive Web App)** และมีระบบหลังบ้านครบสำหรับเจ้าของร้าน ตั้งแต่จัดการสต็อก ตรวจสลิป ไปจนถึงดูกราฟยอดขายแบบเรียลไทม์

### ฟีเจอร์หลัก

#### 🛒 ฝั่งลูกค้า (Storefront)
- **ระบบจัดเซ็ตโปรโมชั่นอัตโนมัติ** — รองรับโปรโมชั่นคละรสชาติ (เช่น 3 ขวด 100 บาท) คำนวณราคาและตรวจสอบเงื่อนไขในตะกร้าให้ทันที
- **หน้ารายละเอียดสินค้าและข้อมูลโภชนาการ** — แสดงปริมาณโปรตีน แคลอรี่ น้ำตาล รีวิวจากผู้ซื้อจริง พร้อม **Open Graph / SEO Meta Tags** ทำให้เวลาแชร์ลิงก์ลง LINE หรือ Facebook จะขึ้นรูปสินค้าและรายละเอียดสวยๆ อัตโนมัติ
- **Light / Dark Mode & Mobile-first PWA** — สลับธีมสว่าง/มืดได้ทันที พร้อมแถบเมนูด้านล่างสำหรับมือถือ
- **ชำระเงินผ่าน PromptPay QR & อัปโหลดสลิป** — สร้าง QR Code PromptPay ตามยอดสั่งซื้ออัตโนมัติ พร้อมระบบอ่าน QR จากสลิปเบื้องต้น (`pyzbar`) และหน้าติดตามสถานะออเดอร์
- **สั่งซื้อแบบ Guest หรือสมาชิก** — เลือกจัดส่งหรือรับหน้าร้านได้ รองรับคูปองส่วนลด, ยืนยันตัวตนด้วย **SMS OTP (SMS Kub)** และระบบยืนยันอีเมล / รีเซ็ตรหัสผ่าน
- **ผู้ช่วย AI แชทบอท (Groq AI)** — ตอบคำถามเรื่องรสชาติ สต็อกสินค้า และช่วยหยิบสินค้าลงตะกร้าให้ลูกค้าได้จากหน้าแชทโดยตรง

#### 📊 ฝั่งผู้ดูแลระบบ (Admin & Owner Dashboard)
- **แดชบอร์ดสถิติยอดขาย** — กราฟแนวโน้มยอดขายแบบ Smooth Area Chart และสัดส่วนรสชาติยอดนิยม (Chart.js) กรองช่วงเวลาได้ตั้งแต่ วันนี้, 7 วัน, 30 วัน, เดือนนี้, ปีนี้ และทั้งหมด
- **ระบบจัดการออเดอร์ & สต็อกสินค้า** — อัปเดตสถานะออเดอร์ ตรวจสลิปโอนเงิน ตัดสต็อกอัตโนมัติพร้อมเก็บประวัติการเคลื่อนไหว (`stock_logs`)
- **แจ้งเตือนอัตโนมัติผ่าน LINE Notify** — แจ้งเตือนแอดมินทันทีเมื่อมีออเดอร์ใหม่ และ **แจ้งเตือนสต็อกใกล้หมด (Low Stock Alert)** อัตโนมัติเมื่อสินค้าเหลือต่ำกว่าเกณฑ์ที่กำหนด
- **จัดการคูปอง, ผู้ใช้งาน และสิทธิ์การเข้าถึง** — แยกสิทธิ์ `admin` และ `owner` พร้อมหน้ารายงานยอดขายและ QR หน้าร้าน

---

## 🇬🇧 English

### About the Project
**Moove** is a full-stack e-commerce web application built with **Flask** and **MySQL** for selling protein beverages (Protein Water & High Protein Milk). Designed with a mobile-first approach and **PWA** support, it covers the entire ordering workflow—from browsing and AI-assisted cart additions to PromptPay QR payments, automated inventory alerts, and sales analytics.

### Key Features

#### 🛒 Customer Experience
- **Mix & Match Bundle Pricing** — Supports set-based promotions (e.g., 3 bottles for ฿100) with real-time cart calculation.
- **Rich Product Pages & SEO** — Nutrition facts breakdown, verified customer ratings & reviews, and dynamic **Open Graph / Twitter Card** meta tags for clean link previews on LINE, Facebook, and X.
- **Light / Dark Mode & PWA** — Smooth theme toggling (FOUC-free) with Service Worker (`sw.js`) and Web App Manifest support.
- **PromptPay QR Checkout & Slip Verification** — Dynamic PromptPay QR generation per order amount, slip image upload with EMVCo QR scanning (`pyzbar`), coupon support, and order tracking.
- **Flexible Auth & Verification** — Member login with auto-fill checkout, guest ordering, Delivery / Store Pickup options, **SMS OTP** via SMS Kub, and email verification / password reset.
- **AI Shopping Assistant (Groq)** — Built-in chatbot that answers flavor/stock questions and uses tool calling to add items directly to the user's cart.

#### 📊 Admin & Owner Panel
- **Interactive Sales Analytics** — Smooth gradient Area Chart for revenue trends and Doughnut Chart for flavor distribution (Chart.js) with flexible date-range filters.
- **Order & Inventory Management** — Review payment slips, update order statuses, auto-deduct stock on confirmation, and track full stock history (`stock_logs`).
- **Automated LINE Notify Alerts** — Real-time notifications for incoming orders and automatic **Low Stock Alerts** whenever product inventory drops to or below the threshold.
- **Role-Based Access Control** — Separate `admin` and `owner` permissions, coupon management, store QR generator, and configurable system settings.

---

## 🗂️ Project Structure

```text
moove/
├── app.py                  # Flask application entry point & blueprint registration
├── config.py               # Environment-based configuration
├── db.py                   # MySQL connection helper & query utilities
├── init_db.py              # Database schema initialization & seed data
├── requirements.txt        # Python dependencies
├── .env.example            # Sample environment variables
├── blueprints/
│   ├── shop.py             # Catalog, product detail, cart, checkout, payment, tracking
│   ├── auth.py             # Login, register, profile, email verification, password reset
│   ├── admin.py            # Dashboard, sales API, orders, inventory, coupons, reports
│   ├── chatbot.py          # AI assistant endpoint
│   └── otp.py              # SMS OTP request & verification endpoints
├── services/
│   ├── chatbot_service.py  # Groq AI client & tool-calling logic
│   ├── stock_service.py    # Stock deduction, restocking & low-stock alerts
│   ├── promptpay_service.py# PromptPay QR code generator
│   ├── slip_scanner.py     # Payment slip QR verification
│   ├── line_notify_service.py # LINE Notify integration
│   ├── sms_service.py      # SMS Kub OTP integration
│   └── email_service.py    # SMTP email sender
├── templates/              # Jinja2 HTML templates (shop, auth, orders, admin)
└── static/                 # CSS, JS, PWA icons/manifest, product images
```

---

## 🚀 Installation & Setup

### Prerequisites
- Python 3.11+
- MySQL Server (5.7+ or 8.0+)

### 1. Clone the repository
```bash
git clone https://github.com/nutthawut10/moove.git
cd moove
```

### 2. Create a virtual environment & install dependencies
```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 3. Configure environment variables
Copy `.env.example` to `.env` and fill in your credentials:
```bash
cp .env.example .env
```

| Variable | Required | Description |
| :--- | :---: | :--- |
| `SECRET_KEY` | Yes | Flask session secret key |
| `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASS`, `DB_NAME` | Yes | MySQL database connection settings |
| `PROMPTPAY_ID` | Yes | Phone number or Tax ID for PromptPay QR generation |
| `LINE_NOTIFY_TOKEN` | Optional | Admin LINE Notify token (order & low-stock alerts) |
| `GROQ_API_KEY` | Optional | Groq API key for the AI Shopping Assistant |
| `SMS_KUB_API_KEY` | Optional | SMS Kub API key for OTP verification |

### 4. Initialize the database
```bash
python init_db.py
```
> Default seeded admin account: `admin` / `admin123` (please change immediately in production).

### 5. Run the application
```bash
python app.py
```
Open your browser and go to `http://localhost:6500` 🎉

---

## 🛠️ Tech Stack
- **Backend:** Python, Flask, Flask-Login, Flask-WTF, PyMySQL
- **Frontend:** Jinja2, Bootstrap 5, Custom Glassmorphism CSS, Vanilla JS, Chart.js, SweetAlert2
- **Integrations:** Groq API (LLM Chatbot), PromptPay QR (`pypromptpay`), `pyzbar`, LINE Notify, SMS Kub, SMTP

---

## 📄 License
This project is open-source and available under the [MIT License](LICENSE).
