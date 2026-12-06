from flask import Blueprint, request, jsonify, session
from services.sms_service import send_otp_sms, verify_otp_code

otp_bp = Blueprint('otp', __name__)

@otp_bp.route('/api/otp/request', methods=['POST'])
def request_otp():
    phone = request.json.get('phone', '').strip()
    if not phone:
        return jsonify({'success': False, 'message': 'กรุณาระบุเบอร์โทรศัพท์'})
        
    success, result = send_otp_sms(phone)
    if success:
        return jsonify({'success': True, 'ref': result, 'message': f'รหัสอ้างอิง {result} ถูกส่งไปยังเบอร์ของคุณแล้ว'})
    else:
        return jsonify({'success': False, 'message': result})

@otp_bp.route('/api/otp/verify', methods=['POST'])
def verify_otp():
    phone = request.json.get('phone', '').strip()
    otp = request.json.get('otp', '').strip()
    
    if not phone or not otp:
        return jsonify({'success': False, 'message': 'ข้อมูลไม่ครบถ้วน'})
        
    success, result = verify_otp_code(phone, otp)
    if success:
        session['verified_phone'] = phone
        session.modified = True
        return jsonify({'success': True, 'message': result})
    else:
        return jsonify({'success': False, 'message': result})
