import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from db import query
import threading

def get_email_settings():
    try:
        settings = query("SELECT setting_key, setting_value FROM settings WHERE setting_key IN ('smtp_email', 'smtp_password', 'admin_email')")
        config = {}
        for s in settings:
            config[s['setting_key']] = s['setting_value']
        return config
    except Exception:
        return {}

def send_email_async(to_email, subject, body):
    settings = get_email_settings()
    sender_email = settings.get('smtp_email')
    password = settings.get('smtp_password')
    
    if not sender_email or not password:
        print("[Email Service] SMTP credentials not configured.")
        return False
        
    def _get_html_template(content):
        return f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <style>
                body {{ font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif; background-color: #f4f7f6; margin: 0; padding: 0; color: #333333; }}
                .email-wrapper {{ width: 100%; background-color: #f4f7f6; padding: 40px 0; }}
                .container {{ max-width: 600px; margin: 0 auto; background-color: #ffffff; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 15px rgba(0,0,0,0.05); }}
                .header {{ background: #0d6efd; padding: 30px; text-align: center; color: #ffffff; }}
                .header h1 {{ margin: 0; font-size: 28px; font-weight: 700; letter-spacing: 2px; color: #ffffff; }}
                .content {{ padding: 40px 30px; line-height: 1.6; font-size: 16px; color: #444444; }}
                .content h3 {{ color: #1a1a1a; margin-top: 0; font-size: 22px; font-weight: 600; }}
                .footer {{ background-color: #f8f9fa; padding: 20px; text-align: center; font-size: 13px; color: #888888; border-top: 1px solid #eeeeee; }}
                a {{ color: #0d6efd; text-decoration: none; word-break: break-all; font-weight: 500; }}
                .btn {{ display: inline-block; padding: 12px 24px; background-color: #0d6efd; color: #ffffff !important; font-weight: 600; border-radius: 8px; text-decoration: none; margin: 20px 0; text-align: center; }}
                .alert-box {{ background-color: #fff3cd; color: #856404; padding: 15px; border-radius: 8px; border-left: 4px solid #ffeeba; margin-bottom: 20px; }}
            </style>
        </head>
        <body>
            <div class="email-wrapper">
                <div class="container">
                    <div class="header">
                        <h1>MOOVE</h1>
                    </div>
                    <div class="content">
                        {content}
                    </div>
                    <div class="footer">
                        &copy; 2026 Moove Store. All rights reserved.<br>
                        อีเมลฉบับนี้ส่งจากระบบอัตโนมัติ กรุณาอย่าตอบกลับ
                    </div>
                </div>
            </div>
        </body>
        </html>
        """

    def _send():
        try:
            msg = MIMEMultipart()
            msg['From'] = f"Moove Store <{sender_email}>"
            msg['To'] = to_email
            msg['Subject'] = subject
            
            html_body = _get_html_template(body)
            msg.attach(MIMEText(html_body, 'html', 'utf-8'))
            
            server = smtplib.SMTP('smtp.gmail.com', 587)
            server.starttls()
            server.login(sender_email, password)
            server.send_message(msg)
            server.quit()
            print(f"[Email Service] Email sent successfully to {to_email}")
        except Exception as e:
            print(f"[Email Service] Failed to send email to {to_email}: {e}")
            
    # Run in background to avoid blocking the HTTP request
    threading.Thread(target=_send).start()
    return True

def notify_admin_email(subject, body):
    settings = get_email_settings()
    admin_email = settings.get('admin_email')
    
    if not admin_email:
        admin_email = settings.get('smtp_email') # Fallback to sender email
        
    if not admin_email:
        return False
        
    emails = [e.strip() for e in admin_email.split(',')]
    success = True
    for email in emails:
        if email:
            if not send_email_async(email, subject, body):
                success = False
                
    return success

def notify_user_email(user_email, subject, body):
    if not user_email:
        return False
    return send_email_async(user_email, subject, body)
