"""Moove — Protein Ordering System."""

import os
from flask import Flask
from flask_login import LoginManager
from config import Config

app = Flask(__name__)
app.config.from_object(Config)
app.config['SESSION_TYPE'] = 'filesystem'

# Ensure upload directory exists
os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)

# ── Flask-Login ──────────────────────────────────────────────────
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'auth.login'
login_manager.login_message = 'กรุณาเข้าสู่ระบบก่อน'
login_manager.login_message_category = 'warning'


@login_manager.user_loader
def load_user(user_id):
    from blueprints.auth import User
    return User.get(int(user_id))


# ── Register Blueprints ─────────────────────────────────────────
from blueprints.auth import auth_bp
from blueprints.shop import shop_bp
from blueprints.admin import admin_bp
from blueprints.chatbot import chatbot_bp
from blueprints.otp import otp_bp

app.register_blueprint(auth_bp)
app.register_blueprint(shop_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(chatbot_bp)
app.register_blueprint(otp_bp)

from flask import send_from_directory

@app.route('/sw.js')
def serve_sw():
    return send_from_directory('static', 'sw.js', mimetype='application/javascript')

@app.route('/manifest.json')
def serve_manifest():
    return send_from_directory('static', 'manifest.json', mimetype='application/manifest+json')


# ── Template context ─────────────────────────────────────────────
@app.context_processor
def inject_globals():
    return {'app_name': 'Moove', 'year': 2026}


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=6500)
