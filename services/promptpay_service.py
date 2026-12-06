"""PromptPay QR code generation service."""

import io
import base64
import qrcode

# EMVCo PromptPay payload builder (no external promptpay lib needed)
# Follows Thai QR Payment Standard


def _crc16(data: str) -> str:
    """Calculate CRC16-CCITT for EMVCo."""
    crc = 0xFFFF
    for byte in data.encode('ascii'):
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = (crc << 1) ^ 0x1021
            else:
                crc <<= 1
            crc &= 0xFFFF
    return format(crc, '04X')


def _tlv(tag: str, value: str) -> str:
    return f"{tag}{len(value):02d}{value}"


def generate_payload(promptpay_id: str, amount: float = None) -> str:
    """Build EMVCo-compliant PromptPay payload string."""
    # Format ID — remove dashes, ensure correct format
    pid = promptpay_id.replace('-', '').replace(' ', '')

    if len(pid) == 10:  # phone
        aid = '0066' + pid[1:]  # convert 0x to 0066x
        field = _tlv('01', aid)
    elif len(pid) == 13:  # national ID
        field = _tlv('02', pid)
    else:
        field = _tlv('02', pid)

    merchant_info = _tlv('00', 'A000000677010111') + field

    payload_parts = [
        _tlv('00', '01'),                    # Payload Format Indicator
        _tlv('01', '12' if amount else '11'), # Static/Dynamic
        _tlv('29', merchant_info),            # Merchant Account Info
        _tlv('53', '764'),                    # Currency (THB)
        _tlv('58', 'TH'),                     # Country
    ]

    if amount:
        amt_str = f"{amount:.2f}"
        payload_parts.append(_tlv('54', amt_str))

    # Combine all parts + CRC placeholder
    data = ''.join(payload_parts) + '6304'
    crc = _crc16(data)

    return data + crc


def generate_qr_base64(promptpay_id: str, amount: float = None) -> str:
    """Generate a PromptPay QR code and return as base64 PNG string."""
    payload = generate_payload(promptpay_id, amount)

    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=2,
    )
    qr.add_data(payload)
    qr.make(fit=True)

    img = qr.make_image(fill_color='#2d3436', back_color='white')

    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    return base64.b64encode(buf.read()).decode('utf-8')
