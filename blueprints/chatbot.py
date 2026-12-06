from flask import Blueprint, request, jsonify, session, url_for
from services.chatbot_service import process_chat_message
from db import query, execute
import uuid
import json

chatbot_bp = Blueprint('chatbot', __name__, url_prefix='/api/chatbot')

def get_chat_identifier(session):
    if session.get('user_id'):
        return f"user_{session['user_id']}"
    if session.get('chatbot_customer') and session['chatbot_customer'].get('phone'):
        return f"phone_{session['chatbot_customer']['phone']}"
    if not session.get('chatbot_session_id'):
        session['chatbot_session_id'] = f"session_{uuid.uuid4().hex}"
        session.modified = True
    return session['chatbot_session_id']

@chatbot_bp.route('/history', methods=['GET'])
def get_history():
    identifier = get_chat_identifier(session)
    if not session.get('chat_history'):
        # Load from DB
        rows = query("SELECT role, content, tool_name, tool_call_id FROM chatbot_history WHERE user_identifier=%s ORDER BY id ASC", (identifier,))
        history = []
        for r in rows:
            msg = {"role": r["role"]}
            if r["content"] is not None: msg["content"] = r["content"]
            if r["tool_name"]: msg["name"] = r["tool_name"]
            if r["tool_call_id"]: msg["tool_call_id"] = r["tool_call_id"]
            history.append(msg)
        session['chat_history'] = history
    return jsonify({'history': session.get('chat_history', [])})

@chatbot_bp.route('/message', methods=['POST'])
def handle_message():
    data = request.json
    if not data or 'message' not in data:
        return jsonify({'error': 'Message is required'}), 400
        
    user_message = data['message']
    identifier = get_chat_identifier(session)
    
    # Load history if empty
    if not session.get('chat_history'):
        rows = query("SELECT role, content, tool_name, tool_call_id FROM chatbot_history WHERE user_identifier=%s ORDER BY id ASC", (identifier,))
        history = []
        for r in rows:
            msg = {"role": r["role"]}
            if r["content"] is not None: msg["content"] = r["content"]
            if r["tool_name"]: msg["name"] = r["tool_name"]
            if r["tool_call_id"]: msg["tool_call_id"] = r["tool_call_id"]
            history.append(msg)
        session['chat_history'] = history

    chat_history = session.get('chat_history', [])
    old_len = len(chat_history)
    
    # Process message and handle tools
    response, new_history, actions = process_chat_message(user_message, chat_history, session)
    
    # Save updated history
    session['chat_history'] = new_history
    session.modified = True
    
    # Save new messages to DB
    new_messages = new_history[old_len:]
    for msg in new_messages:
        content = msg.get("content")
        role = msg.get("role")
        tool_name = msg.get("name")
        tool_call_id = msg.get("tool_call_id")
        
        # Avoid saving tool_calls structure to simplify, just save role, content
        if role in ["user", "assistant", "tool"]:
            execute("INSERT INTO chatbot_history (user_identifier, role, content, tool_name, tool_call_id) VALUES (%s, %s, %s, %s, %s)",
                    (identifier, role, content, tool_name, tool_call_id))
    
    return jsonify({
        'reply': response,
        'actions': actions  # e.g., redirect to cart or checkout
    })

@chatbot_bp.route('/clear', methods=['POST'])
def clear_chat():
    identifier = get_chat_identifier(session)
    execute("DELETE FROM chatbot_history WHERE user_identifier=%s", (identifier,))
    session.pop('chat_history', None)
    session.pop('chatbot_customer', None)
    return jsonify({'success': True})

@chatbot_bp.route('/catalog', methods=['GET'])
def get_catalog_html():
    products = query("SELECT id, flavor_name, flavor_name_th, price, image_url, stock_quantity FROM products WHERE is_active=1")
    html = '<div class="chatbot-catalog-wrapper" style="display: flex; gap: 12px; overflow-x: auto; padding-bottom: 15px; margin-top: 5px;">'
    for p in products:
        stock_badge = "" if p['stock_quantity'] > 0 else '<span class="badge bg-danger position-absolute top-0 end-0 m-2 shadow-sm" style="font-size: 0.65rem;">สินค้าหมด</span>'
        img_src = p['image_url'] if p['image_url'] else '/static/images/default-product.png'
        html += f'''
        <div class="card flex-shrink-0 position-relative border-0" style="width: 140px; border-radius: 16px; overflow: hidden; background: rgba(30, 30, 30, 0.8); backdrop-filter: blur(8px); box-shadow: 0 8px 20px rgba(0,0,0,0.3); border: 1px solid rgba(255,255,255,0.05) !important;">
            {stock_badge}
            <div style="background: white; padding: 10px; border-bottom: 1px solid rgba(255,255,255,0.1);">
                <img src="{img_src}" class="card-img-top" style="height: 110px; object-fit: contain; filter: drop-shadow(0 4px 6px rgba(0,0,0,0.1));" alt="{p['flavor_name']}">
            </div>
            <div class="card-body p-2 d-flex flex-column text-center">
                <h6 class="card-title mb-1 fw-bold text-truncate text-white" style="font-size: 0.8rem; letter-spacing: 0.3px;">{p['flavor_name']}</h6>
                <p class="mb-2 fw-bold" style="font-size: 0.85rem; color: #4dabf7;">฿{p['price']}</p>
                <button class="btn btn-sm w-100 rounded-pill mt-auto text-white fw-bold shadow-sm" style="font-size: 0.75rem; background: linear-gradient(135deg, #0d6efd, #0a58ca); border: none;" onclick="sendChatMessage(null, 'เอา {p['flavor_name']} 3 ขวด')">สั่ง 3 ขวด</button>
            </div>
        </div>
        '''
    html += '</div>'
    return jsonify({'html': html})
