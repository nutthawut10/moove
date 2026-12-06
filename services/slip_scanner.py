import os

from typing import Tuple

def verify_slip_image(filepath: str, expected_amount: float) -> Tuple[bool, str]:
    """
    Mock free version of slip verification.
    In a real production environment, this requires a Bank API (e.g., SlipOK).
    Here, we use pyzbar to check if the uploaded image contains a valid banking QR code.
    """
    try:
        from PIL import Image
        from pyzbar.pyzbar import decode
        
        img = Image.open(filepath)
        decoded = decode(img)
        
        if decoded:
            data = decoded[0].data.decode('utf-8')
            
            # Check for EMVCo payload (standard PromptPay QR)
            if data.startswith('000201'):
                idx = 0
                while idx < len(data):
                    tag = data[idx:idx+2]
                    try:
                        length = int(data[idx+2:idx+4])
                    except ValueError:
                        break
                    val = data[idx+4:idx+4+length]
                    if tag == '54':
                        amt = float(val)
                        if abs(amt - expected_amount) < 0.01:
                            return True, "แสกน QR สำเร็จ ยอดเงินถูกต้องตรงกัน"
                        else:
                            return False, f"แสกนพบสลิปโอนเงิน แต่ยอดโอนไม่ตรง (โอนมา {amt:,.2f} ฿, แต่ต้องจ่าย {expected_amount:,.2f} ฿)"
                    idx += 4 + length
                    
            # Check for Mini-QR / e-Slip URLs (usually contains banking URLs)
            if "http" in data.lower() or "bot.or.th" in data.lower() or "mini" in data.lower() or len(data) > 20:
                # Without an API, we assume the QR is a valid slip if it's readable.
                return True, "ตรวจพบ QR ของสลิปโอนเงินธนาคาร (แอดมินสามารถตรวจสอบความถูกต้องอีกครั้งได้)"
                
        return False, "ไม่พบข้อมูล QR Code การโอนเงินในรูปภาพนี้ (อาจไม่ใช่สลิปโอนเงิน หรือภาพเบลอ)"
        
    except ImportError:
        print("[Slip Scanner] Missing pyzbar or Pillow. Cannot auto-verify.")
        return False, "ระบบตรวจอัตโนมัติไม่ทำงาน (ขาดไลบรารีในเซิร์ฟเวอร์)"
    except Exception as e:
        print(f"[Slip Scanner] Error: {e}")
        return False, f"เกิดข้อผิดพลาดในการตรวจสอบ: {str(e)}"
