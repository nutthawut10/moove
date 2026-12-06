"""Authentication blueprint — Register / Login / Logout."""

from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from flask_login import login_user, logout_user, login_required, current_user, UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from db import query, execute

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')


# ── User model (Flask-Login) ────────────────────────────────────
class User(UserMixin):
    def __init__(self, row):
        self.id = row['id']
        self.username = row['username']
        self.full_name = row.get('full_name', '')
        self.email = row.get('email', '')
        self.phone = row.get('phone', '')
        self.address = row.get('address', '')
        self.role = row.get('role', 'customer')
        self.is_verified = bool(row.get('is_verified', 1))

    @property
    def is_admin(self):
        return self.role in ['admin', 'staff', 'owner']

    @property
    def is_owner(self):
        return self.role in ['admin', 'owner']

    @staticmethod
    def get(user_id):
        row = query("SELECT * FROM users WHERE id=%s", (user_id,), one=True)
        return User(row) if row else None


# ── Routes ───────────────────────────────────────────────────────
@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('shop.catalog'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        row = query("SELECT * FROM users WHERE username=%s", (username,), one=True)
        if row and check_password_hash(row['password_hash'], password):
            if not row.get('is_verified', 1):
                flash('กรุณายืนยันอีเมลของคุณก่อนเข้าสู่ระบบ', 'warning')
                return render_template('auth/login.html')
                
            login_user(User(row), remember=True)
            flash('เข้าสู่ระบบสำเร็จ!', 'success')
            nxt = request.args.get('next', '')
            return redirect(nxt or url_for('shop.catalog'))
        flash('ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง', 'danger')

    return render_template('auth/login.html')


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('shop.catalog'))

    if request.method == 'POST':
        username  = request.form.get('username', '').strip()
        password  = request.form.get('password', '')
        confirm   = request.form.get('confirm', '')
        full_name = request.form.get('full_name', '').strip()
        email     = request.form.get('email', '').strip()
        phone     = request.form.get('phone', '').strip()

        errors = []
        if len(username) < 3:
            errors.append('ชื่อผู้ใช้ต้องมีอย่างน้อย 3 ตัวอักษร')
        if len(password) < 6:
            errors.append('รหัสผ่านต้องมีอย่างน้อย 6 ตัวอักษร')
        if password != confirm:
            errors.append('รหัสผ่านไม่ตรงกัน')
        if not email or '@' not in email:
            errors.append('กรุณากรอกอีเมลที่ถูกต้อง')
        if not phone:
            errors.append('กรุณากรอกเบอร์โทรศัพท์')
        elif session.get('verified_phone') != phone:
            errors.append('กรุณายืนยันเบอร์โทรศัพท์ด้วย OTP')

        existing = query("SELECT id FROM users WHERE username=%s", (username,), one=True)
        if existing:
            errors.append('ชื่อผู้ใช้นี้ถูกใช้งานแล้ว')

        existing_phone = query("SELECT id FROM users WHERE phone=%s", (phone,), one=True)
        if existing_phone:
            errors.append('เบอร์โทรศัพท์นี้ถูกใช้งานแล้ว')

        if errors:
            for e in errors:
                flash(e, 'danger')
            return render_template('auth/register.html')

        import secrets
        from services.email_service import notify_user_email
        
        token = secrets.token_urlsafe(32)
        
        execute(
            "INSERT INTO users (username, password_hash, full_name, email, phone, verification_token, is_verified) VALUES (%s,%s,%s,%s,%s,%s,0)",
            (username, generate_password_hash(password), full_name, email, phone, token),
        )
        
        verify_url = url_for('auth.verify_email', token=token, _external=True)
        email_body = f"""
        <h3>ยินดีต้อนรับสู่ Moove!</h3>
        <p>เราดีใจมากที่คุณร่วมเป็นส่วนหนึ่งกับเรา กรุณาคลิกที่ปุ่มด้านล่างเพื่อยืนยันที่อยู่อีเมลของคุณ:</p>
        <div style="text-align: center;">
            <a href="{verify_url}" class="btn">ยืนยันอีเมลของฉัน</a>
        </div>
        <p style="font-size: 14px; color: #666; margin-top: 30px;">
            หากปุ่มไม่ทำงาน คุณสามารถคัดลอกลิงก์ด้านล่างไปวางในเบราว์เซอร์ของคุณได้:<br>
            <a href="{verify_url}" style="font-size: 13px;">{verify_url}</a>
        </p>
        <p style="font-size: 13px; color: #999; margin-top: 20px;">หากคุณไม่ได้ทำการสมัครสมาชิก กรุณาละเว้นอีเมลฉบับนี้</p>
        """
        notify_user_email(email, "ยืนยันอีเมลของคุณ - Moove", email_body)
        
        flash('สมัครสมาชิกสำเร็จ! กรุณาตรวจสอบอีเมลของคุณเพื่อยืนยันบัญชี', 'success')
        return redirect(url_for('auth.login'))

    return render_template('auth/register.html')

@auth_bp.route('/verify-email/<token>')
def verify_email(token):
    user = query("SELECT id FROM users WHERE verification_token=%s AND is_verified=0", (token,), one=True)
    if user:
        execute("UPDATE users SET is_verified=1, verification_token=NULL WHERE id=%s", (user['id'],))
        flash('ยืนยันอีเมลสำเร็จ! คุณสามารถเข้าสู่ระบบได้ทันที', 'success')
    else:
        flash('ลิงก์ยืนยันไม่ถูกต้อง หรืออีเมลถูกยืนยันไปแล้ว', 'danger')
    return redirect(url_for('auth.login'))

from datetime import datetime, timedelta

@auth_bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        user = query("SELECT id, username FROM users WHERE email=%s", (email,), one=True)
        if user:
            import secrets
            from services.email_service import notify_user_email
            
            token = secrets.token_urlsafe(32)
            expires = datetime.now() + timedelta(hours=1)
            execute("UPDATE users SET reset_token=%s, reset_token_expires=%s WHERE id=%s", (token, expires, user['id']))
            
            reset_url = url_for('auth.reset_password', token=token, _external=True)
            email_body = f"""
            <h3>รีเซ็ตรหัสผ่าน - Moove</h3>
            <p>สวัสดี <strong>{user['username']}</strong>,</p>
            <p>เราได้รับการแจ้งเตือนว่าคุณต้องการรีเซ็ตรหัสผ่าน กรุณาคลิกที่ปุ่มด้านล่างเพื่อตั้งรหัสผ่านใหม่:</p>
            <div style="text-align: center;">
                <a href="{reset_url}" class="btn">ตั้งรหัสผ่านใหม่</a>
            </div>
            <p style="font-size: 14px; color: #666; margin-top: 30px;">
                หากปุ่มไม่ทำงาน คุณสามารถคัดลอกลิงก์ด้านล่างไปวางในเบราว์เซอร์ของคุณได้:<br>
                <a href="{reset_url}" style="font-size: 13px;">{reset_url}</a>
            </p>
            <div class="alert-box mt-3" style="margin-top: 20px;">
                <strong>หมายเหตุ:</strong> ลิงก์นี้จะหมดอายุภายใน 1 ชั่วโมงเพื่อความปลอดภัย
            </div>
            <p style="font-size: 13px; color: #999; margin-top: 20px;">หากคุณไม่ได้ขอรีเซ็ตรหัสผ่าน กรุณาละเว้นอีเมลฉบับนี้ บัญชีของคุณจะปลอดภัยเหมือนเดิม</p>
            """
            notify_user_email(email, "รีเซ็ตรหัสผ่าน - Moove", email_body)
            
        # Always show success message for security reasons
        flash('หากอีเมลนี้อยู่ในระบบ เราได้ส่งลิงก์รีเซ็ตรหัสผ่านไปให้แล้ว', 'info')
        return redirect(url_for('auth.login'))
        
    return render_template('auth/forgot_password.html')

@auth_bp.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    user = query("SELECT id FROM users WHERE reset_token=%s AND reset_token_expires > NOW()", (token,), one=True)
    if not user:
        flash('ลิงก์รีเซ็ตรหัสผ่านไม่ถูกต้องหรือหมดอายุแล้ว', 'danger')
        return redirect(url_for('auth.forgot_password'))
        
    if request.method == 'POST':
        password = request.form.get('password', '')
        confirm = request.form.get('confirm', '')
        
        if len(password) < 6:
            flash('รหัสผ่านต้องมีอย่างน้อย 6 ตัวอักษร', 'danger')
        elif password != confirm:
            flash('รหัสผ่านไม่ตรงกัน', 'danger')
        else:
            execute("UPDATE users SET password_hash=%s, reset_token=NULL, reset_token_expires=NULL WHERE id=%s", 
                   (generate_password_hash(password), user['id']))
            flash('รีเซ็ตรหัสผ่านสำเร็จ! คุณสามารถเข้าสู่ระบบด้วยรหัสผ่านใหม่', 'success')
            return redirect(url_for('auth.login'))
            
    return render_template('auth/reset_password.html', token=token)


@auth_bp.route('/logout')
@login_required
def logout():
    session.clear()
    logout_user()
    flash('ออกจากระบบแล้ว', 'info')
    return redirect(url_for('auth.login'))

@auth_bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    user = query("SELECT * FROM users WHERE id=%s", (current_user.id,), one=True)
    addresses = query("SELECT * FROM user_addresses WHERE user_id=%s ORDER BY is_default DESC, created_at DESC", (current_user.id,))
    
    if request.method == 'POST':
        action = request.form.get('action')
        
        if action == 'update_info':
            full_name = request.form.get('full_name', '').strip()
            address = request.form.get('address', '').strip()
            execute("UPDATE users SET full_name=%s, address=%s WHERE id=%s", (full_name, address, current_user.id))
            flash('อัปเดตข้อมูลส่วนตัวเรียบร้อยแล้ว', 'success')
            return redirect(url_for('auth.profile'))
            
        elif action == 'change_password':
            current_pass = request.form.get('current_password', '')
            new_pass = request.form.get('new_password', '')
            confirm_pass = request.form.get('confirm_password', '')
            
            if not check_password_hash(user['password_hash'], current_pass):
                flash('รหัสผ่านปัจจุบันไม่ถูกต้อง', 'danger')
            elif len(new_pass) < 6:
                flash('รหัสผ่านใหม่ต้องมีอย่างน้อย 6 ตัวอักษร', 'danger')
            elif new_pass != confirm_pass:
                flash('รหัสผ่านใหม่ไม่ตรงกัน', 'danger')
            else:
                execute("UPDATE users SET password_hash=%s WHERE id=%s", (generate_password_hash(new_pass), current_user.id))
                flash('เปลี่ยนรหัสผ่านสำเร็จ', 'success')
            return redirect(url_for('auth.profile'))
            
        elif action == 'verify_phone':
            otp = request.form.get('otp', '').strip()
            from services.sms_service import verify_otp_code
            success, msg = verify_otp_code(user['phone'], otp)
            if success:
                execute("UPDATE users SET is_phone_verified=1 WHERE id=%s", (current_user.id,))
                flash('ยืนยันเบอร์โทรศัพท์สำเร็จ!', 'success')
            else:
                flash(f'การยืนยันไม่สำเร็จ: {msg}', 'danger')
            return redirect(url_for('auth.profile'))
            
        elif action == 'add_address':
            label = request.form.get('label', 'บ้าน').strip()
            address_text = request.form.get('address_text', '').strip()
            if address_text:
                # If no addresses exist, make it default
                existing = query("SELECT id FROM user_addresses WHERE user_id=%s", (current_user.id,))
                is_default = 1 if not existing else 0
                execute("INSERT INTO user_addresses (user_id, label, address_text, is_default) VALUES (%s, %s, %s, %s)", 
                        (current_user.id, label, address_text, is_default))
                flash('เพิ่มที่อยู่สำเร็จ', 'success')
            return redirect(url_for('auth.profile'))
            
        elif action == 'delete_address':
            address_id = request.form.get('address_id')
            if address_id:
                execute("DELETE FROM user_addresses WHERE id=%s AND user_id=%s", (address_id, current_user.id))
                # Ensure one default remains if any exist
                remains = query("SELECT id FROM user_addresses WHERE user_id=%s AND is_default=1", (current_user.id,))
                if not remains:
                    first = query("SELECT id FROM user_addresses WHERE user_id=%s LIMIT 1", (current_user.id,), one=True)
                    if first:
                        execute("UPDATE user_addresses SET is_default=1 WHERE id=%s", (first['id'],))
                flash('ลบที่อยู่สำเร็จ', 'success')
            return redirect(url_for('auth.profile'))
            
        elif action == 'set_default_address':
            address_id = request.form.get('address_id')
            if address_id:
                execute("UPDATE user_addresses SET is_default=0 WHERE user_id=%s", (current_user.id,))
                execute("UPDATE user_addresses SET is_default=1 WHERE id=%s AND user_id=%s", (address_id, current_user.id))
                flash('ตั้งเป็นที่อยู่เริ่มต้นสำเร็จ', 'success')
            return redirect(url_for('auth.profile'))
            
        elif action == 'resend_email':
            import secrets
            from services.email_service import notify_user_email
            
            token = secrets.token_urlsafe(32)
            execute("UPDATE users SET verification_token=%s WHERE id=%s", (token, current_user.id))
            
            verify_url = url_for('auth.verify_email', token=token, _external=True)
            email_body = f"""
            <h3>ยืนยันที่อยู่อีเมล - Moove</h3>
            <p>กรุณาคลิกที่ปุ่มด้านล่างเพื่อยืนยันที่อยู่อีเมลของคุณ:</p>
            <div style="text-align: center;">
                <a href="{verify_url}" class="btn">ยืนยันอีเมลของฉัน</a>
            </div>
            """
            notify_user_email(user['email'], "ยืนยันที่อยู่อีเมล - Moove", email_body)
            flash('ส่งลิงก์ยืนยันตัวตนไปยังอีเมลของคุณแล้ว', 'info')
            return redirect(url_for('auth.profile'))
            
    return render_template('auth/profile.html', user=user, addresses=addresses)
