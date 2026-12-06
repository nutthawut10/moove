import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'moove-secret-key-change-in-production')

    # MySQL
    DB_HOST = os.getenv('DB_HOST', 'localhost')
    DB_USER = os.getenv('DB_USER', 'root')
    DB_PASS = os.getenv('DB_PASS', '')
    DB_NAME = os.getenv('DB_NAME', 'moove_db')
    DB_PORT = int(os.getenv('DB_PORT', 3306))
    
    # Groq API
    GROQ_API_KEY = os.getenv('GROQ_API_KEY', '')
    
    # SMS Kub API
    SMS_KUB_API_KEY = os.getenv('SMS_KUB_API_KEY', '')

    # PromptPay
    PROMPTPAY_ID = os.getenv('PROMPTPAY_ID', '0812345678')

    # Line Notify
    LINE_NOTIFY_TOKEN = os.getenv('LINE_NOTIFY_TOKEN', '')
    LINE_NOTIFY_CUSTOMER_TOKEN = os.getenv('LINE_NOTIFY_CUSTOMER_TOKEN', '')

    # Upload
    UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'uploads')
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5MB
