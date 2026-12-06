import os
import json
from groq import Groq
from config import Config
from db import query
from copy import deepcopy

# We initialize the groq client
client = Groq(api_key=Config.GROQ_API_KEY) if Config.GROQ_API_KEY else None

SYSTEM_PROMPT = """คุณคือผู้ช่วย AI ประจำร้าน Moove (Protein Water และ High Protein Milk) 
หน้าที่ของคุณคือ:
1. ตอบคำถามเกี่ยวกับสินค้า รสชาติ และสต็อกสินค้า
2. แนะนำสินค้าให้เหมาะสมกับความต้องการของลูกค้า
3. ช่วยลูกค้าสั่งซื้อสินค้าโดยใช้เครื่องมือ `add_to_cart`
4. พูดจาสุภาพ เป็นกันเอง ให้ข้อมูลโปรโมชั่นอย่างถูกต้อง

ข้อมูลสินค้าที่มีในร้าน:
{product_context}

กฎและโปรโมชั่นการสั่งซื้อ (สำคัญมาก!):
- ร้านเรามีโปรโมชั่นเดียวคือ: "ซื้อ 3 ขวด 100 บาท" (เฉลี่ยขวดละ 33.33 บาท)
- กฎการสั่งซื้อ: ลูกค้าต้องสั่งซื้อสินค้าเป็น "จำนวนที่หารด้วย 3 ลงตัว" เท่านั้น (เช่น 3, 6, 9, 12 ขวด) จะคละรสชาติก็ได้
- ถ้าลูกค้าต้องการสั่งจำนวนที่ไม่หารด้วย 3 ลงตัว (เช่น 1, 2, 4, 5 ขวด) ให้คุณแจ้งลูกค้าว่า "ขออภัยค่ะ/ครับ ระบบของเรารองรับเฉพาะการสั่งซื้อเป็นเซ็ต เซ็ตละ 3 ขวด (100 บาท) เท่านั้น ลูกค้าสนใจรับเป็น 3 ขวด หรือ 6 ขวดดีคะ/ครับ?"
- ห้ามใช้คำสั่ง `add_to_cart` กับจำนวนที่ไม่หารด้วย 3 ลงตัวเด็ดขาด

เมื่อลูกค้าสั่งสินค้าตามเงื่อนไข (เช่น "เอาชาไทย 3 ขวด") ให้คุณใช้เครื่องมือ `add_to_cart` โดยกำหนด quantity=3
เมื่อสั่งเสร็จ ให้ถามว่ารับรสชาติอื่นเพิ่มให้ครบเซ็ต หรือจะไปชำระเงินเลย (ถ้าต้องการชำระเงิน ให้ใช้เครื่องมือ `checkout`)
"""

def get_product_context():
    products = query("SELECT id, flavor_name, flavor_name_th, price, stock_quantity FROM products WHERE is_active=1")
    context = ""
    for p in products:
        status = "พร้อมส่ง" if p['stock_quantity'] > 0 else "สินค้าหมด"
        context += f"- ID: {p['id']} | {p['flavor_name']} ({p['flavor_name_th']}) | ราคา: {p['price']} บาท | สถานะ: {status}\n"
    return context

def process_chat_message(user_message, chat_history, session):
    if not client:
        return "ขออภัย ระบบแชทบอทยังไม่ได้ตั้งค่า API Key กรุณาติดต่อแอดมิน", chat_history, None

    tools = [
        {
            "type": "function",
            "function": {
                "name": "add_to_cart",
                "description": "เพิ่มสินค้าลงในตะกร้าของลูกค้า",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "product_id": {
                            "type": "integer",
                            "description": "ID ของสินค้าที่ต้องการเพิ่ม",
                        },
                        "quantity": {
                            "type": "integer",
                            "description": "จำนวนขวด",
                        }
                    },
                    "required": ["product_id", "quantity"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "checkout",
                "description": "เมื่อลูกค้าพร้อมชำระเงิน ให้เรียกใช้ฟังก์ชันนี้",
                "parameters": {
                    "type": "object",
                    "properties": {},
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "send_otp",
                "description": "ส่งรหัส OTP ไปยังเบอร์โทรศัพท์เพื่อยืนยันตัวตนลูกค้า (ใช้เมื่อลูกค้าบอกเบอร์โทรศัพท์ครั้งแรก)",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "phone_number": {
                            "type": "string",
                            "description": "เบอร์โทรศัพท์ของลูกค้า เช่น 0812345678",
                        }
                    },
                    "required": ["phone_number"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "verify_otp",
                "description": "ตรวจสอบรหัส OTP 6 หลักที่ลูกค้าแจ้งมา เพื่อดึงประวัติและที่อยู่จัดส่ง",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "phone_number": {
                            "type": "string",
                            "description": "เบอร์โทรศัพท์ของลูกค้า เช่น 0812345678",
                        },
                        "otp_code": {
                            "type": "string",
                            "description": "รหัส OTP 6 หลัก",
                        }
                    },
                    "required": ["phone_number", "otp_code"],
                },
            },
        }
    ]

    # Initialize history
    if not chat_history:
        chat_history = []
        
    # Build dynamic prompt with customer info
    customer_info_text = ""
    customer_info = None
    
    if session.get('user_id'):
        user = query("SELECT id, full_name, phone, address FROM users WHERE id=%s", (session['user_id'],), one=True)
        if user:
            addr = query("SELECT address_text FROM user_addresses WHERE user_id=%s ORDER BY is_default DESC LIMIT 1", (user['id'],), one=True)
            address_text = addr['address_text'] if addr else user['address']
            customer_info = {'name': user['full_name'], 'phone': user['phone'], 'address': address_text}
    elif session.get('chatbot_customer'):
        customer_info = session.get('chatbot_customer')
        
    if customer_info:
        customer_info_text = f"\n\n[ข้อมูลลูกค้าปัจจุบัน]\nชื่อ: {customer_info.get('name') or 'ไม่ระบุ'}\nเบอร์โทร: {customer_info.get('phone') or 'ไม่ระบุ'}\nที่อยู่จัดส่ง: {customer_info.get('address') or 'ไม่ระบุ'}\n\nคำแนะนำ: คุณรู้จักชื่อและที่อยู่ของลูกค้าแล้ว สามารถเรียกชื่อทักทายได้เลย และตอนสรุปยอดให้บอกว่าจะจัดส่งไปที่อยู่เดิม คุณไม่ต้องขอเบอร์โทรหรือ OTP อีก"
    else:
        customer_info_text = "\n\n[คำแนะนำเพิ่มเติม]\nถ้าคุณยังไม่รู้จักลูกค้าและลูกค้าไม่ใช่สมาชิก คุณสามารถขอเบอร์โทรศัพท์เพื่อส่ง OTP ไปยืนยันตัวตนได้โดยใช้เครื่องมือ `send_otp` เมื่อลูกค้าบอกรหัส OTP กลับมา ให้ใช้ `verify_otp` เพื่อตรวจสอบและดึงประวัติที่อยู่เดิม"

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT.format(product_context=get_product_context()) + customer_info_text}
    ]
    
    # Exclude system and tool messages from previous history to save context limit if it gets too long
    for msg in chat_history:
        messages.append({"role": msg["role"], "content": msg.get("content", "")})
        
    messages.append({"role": "user", "content": user_message})

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=messages,
        tools=tools,
        tool_choice="auto",
        temperature=0.7,
        max_tokens=1024
    )

    response_message = response.choices[0].message
    tool_calls = response_message.tool_calls
    
    actions = {}
    
    if tool_calls:
        # We handle tool calls
        messages.append(response_message) # Assistant's tool call message
        
        for tool_call in tool_calls:
            function_name = tool_call.function.name
            function_args = json.loads(tool_call.function.arguments)
            
            if function_name == "add_to_cart":
                product_id = str(function_args.get("product_id"))
                qty = int(function_args.get("quantity", 1))
                
                # Update cart in session
                cart = session.get('cart', {})
                if product_id in cart:
                    cart[product_id] += qty
                else:
                    cart[product_id] = qty
                session['cart'] = cart
                session.modified = True
                
                tool_result = f"เพิ่มสินค้า ID {product_id} จำนวน {qty} ขวด ลงในตะกร้าสำเร็จ"
                messages.append({
                    "tool_call_id": tool_call.id,
                    "role": "tool",
                    "name": function_name,
                    "content": tool_result,
                })
                actions['cart_updated'] = True
                
            elif function_name == "checkout":
                tool_result = "พาลูกค้าไปหน้าชำระเงิน"
                messages.append({
                    "tool_call_id": tool_call.id,
                    "role": "tool",
                    "name": function_name,
                    "content": tool_result,
                })
                actions['redirect'] = "/cart" # or checkout page
            elif function_name == "send_otp":
                from services.sms_service import send_otp_sms
                phone = str(function_args.get("phone_number", "")).strip()
                success, result = send_otp_sms(phone)
                if success:
                    tool_result = f"ระบบได้ส่งรหัส OTP (อ้างอิง: {result}) ไปที่เบอร์ {phone} แล้ว กรุณาบอกให้ลูกค้าแจ้งรหัส OTP กลับมาเพื่อยืนยัน"
                else:
                    tool_result = f"ไม่สามารถส่งรหัส OTP ได้: {result}"
                
                messages.append({
                    "tool_call_id": tool_call.id,
                    "role": "tool",
                    "name": function_name,
                    "content": tool_result,
                })
                
            elif function_name == "verify_otp":
                from services.sms_service import verify_otp_code
                phone = str(function_args.get("phone_number", "")).strip()
                otp_code = str(function_args.get("otp_code", "")).strip()
                
                success, result = verify_otp_code(phone, otp_code)
                if success:
                    # OTP Verified! Now fetch customer info
                    user = query("SELECT id, full_name, address FROM users WHERE phone=%s AND role='customer' LIMIT 1", (phone,), one=True)
                    if user:
                        # Find their default address
                        addr = query("SELECT address_text FROM user_addresses WHERE user_id=%s ORDER BY is_default DESC LIMIT 1", (user['id'],), one=True)
                        address_text = addr['address_text'] if addr else user['address']
                        
                        session['chatbot_customer'] = {'name': user['full_name'], 'phone': phone, 'address': address_text}
                        tool_result = f"ยืนยันตัวตนสำเร็จ พบข้อมูลลูกค้าสมาชิก: ชื่อ {user['full_name']}, ที่อยู่ {address_text}"
                    else:
                        order = query("SELECT guest_name, shipping_address FROM orders WHERE guest_phone=%s ORDER BY created_at DESC LIMIT 1", (phone,), one=True)
                        if order:
                            session['chatbot_customer'] = {'name': order['guest_name'], 'phone': phone, 'address': order['shipping_address']}
                            tool_result = f"ยืนยันตัวตนสำเร็จ พบประวัติคำสั่งซื้อเดิม: ชื่อ {order['guest_name']}, ที่อยู่ {order['shipping_address']}"
                        else:
                            session['chatbot_customer'] = {'name': '', 'phone': phone, 'address': ''}
                            tool_result = "ยืนยันตัวตนสำเร็จ แต่ไม่พบประวัติในระบบ เป็นลูกค้าใหม่"
                    session.modified = True
                else:
                    tool_result = f"การยืนยันรหัส OTP ไม่สำเร็จ: {result} กรุณาขอรหัสจากลูกค้าใหม่"

                messages.append({
                    "tool_call_id": tool_call.id,
                    "role": "tool",
                    "name": function_name,
                    "content": tool_result,
                })

        # Second API call to get the final response
        second_response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=messages,
            temperature=0.7,
            max_tokens=1024
        )
        final_reply = second_response.choices[0].message.content
        
        # Append only user and assistant to history (skip internal tool calls to keep history clean)
        chat_history.append({"role": "user", "content": user_message})
        chat_history.append({"role": "assistant", "content": final_reply})
        
        return final_reply, chat_history, actions
    
    else:
        # Normal conversation
        reply = response_message.content
        chat_history.append({"role": "user", "content": user_message})
        chat_history.append({"role": "assistant", "content": reply})
        return reply, chat_history, actions
