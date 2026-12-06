import random
import string
from datetime import datetime, timedelta
import requests
import json
from config import Config
from db import execute, query

def generate_otp(length=6):
    return ''.join(random.choices(string.digits, k=length))

def generate_ref(length=4):
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=length))

def send_otp_sms(phone):
    """
    Generate OTP and send via SMS KUB API
    """
    # Normalize phone number
    phone = ''.join(filter(str.isdigit, phone))
    if not phone:
        return False, "เบอร์โทรศัพท์ไม่ถูกต้อง"

    otp = generate_otp()
    ref = generate_ref()
    expires_at = datetime.now() + timedelta(minutes=5)

    # Save to database
    execute(
        "INSERT INTO otp_codes (phone, otp, ref, expires_at) VALUES (%s, %s, %s, %s)",
        (phone, otp, ref, expires_at)
    )

    # Call SMS KUB API
    api_key = Config.SMS_KUB_API_KEY
    if not api_key:
        print(f"DEBUG (No API Key): Sending OTP {otp} (Ref {ref}) to {phone}")
        return True, ref # Return success for dev mode if no API key

    api_url = "https://console.sms-kub.com/api/v2/otp/request"
    
    headers = {
        "token": api_key
    }
    
    # Use the existing OTP project template ID: 668cc35202f3a7634f532267
    # Template: Your OTP code is "{otp}" (Referral code : {ref_code})
    payload = {
        "phone": phone,
        "project": "668cc35202f3a7634f532267",
        "otp": otp,
        "ref_code": ref
    }

    try:
        # Note: SMS KUB OTP request expects form-urlencoded, but `data` handles this in requests
        response = requests.post(api_url, headers=headers, data=payload, timeout=10)
        
        if response.status_code in [200, 201]:
            resp_data = response.json()
            if resp_data.get('code') == 200:
                return True, ref
            else:
                return False, f"SMS API Error: {resp_data.get('error', resp_data.get('message', 'Unknown Error'))}"
        else:
            print(f"SMS API Error: {response.status_code} - {response.text}")
            return False, f"SMS API HTTP Error: {response.status_code}"
    except Exception as e:
        print(f"SMS Send Exception: {e}")
        return False, str(e)

def verify_otp_code(phone, otp):
    """
    Verify the OTP for a given phone number
    """
    phone = ''.join(filter(str.isdigit, phone))
    
    # Find latest valid OTP
    record = query(
        "SELECT id, otp, expires_at, is_used FROM otp_codes WHERE phone=%s ORDER BY created_at DESC LIMIT 1",
        (phone,), one=True
    )
    
    if not record:
        return False, "ไม่พบข้อมูลการขอ OTP สำหรับเบอร์นี้"
        
    if record['is_used'] == 1:
        return False, "รหัส OTP นี้ถูกใช้งานไปแล้ว"
        
    if datetime.now() > record['expires_at']:
        return False, "รหัส OTP หมดอายุแล้ว กรุณาขอใหม่"
        
    if record['otp'] != str(otp).strip():
        return False, "รหัส OTP ไม่ถูกต้อง"
        
    # Mark as used
    execute("UPDATE otp_codes SET is_used=1 WHERE id=%s", (record['id'],))
    
    return True, "ยืนยันตัวตนสำเร็จ"
