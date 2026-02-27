import json
import logging
import secrets
import string
from datetime import datetime
from decimal import Decimal
from urllib.request import Request, urlopen
from urllib.error import URLError

from flask import Blueprint, request, jsonify, session

logger = logging.getLogger(__name__)
from config import Config
from extensions import db
from models import GiftCode, User
from routes.auth import require_auth, require_admin

giftcodes_bp = Blueprint('giftcodes', __name__)

def _send_giftcodes_to_discord(codes, amount):
    """Send generated gift codes to Discord webhook."""
    webhook = (Config.DISCORD_GIFTCODE_WEBHOOK or '').strip()
    if not webhook:
        logger.warning('DISCORD_GIFTCODE_WEBHOOK not set, skipping gift codes webhook')
        return
    try:
        code_lines = [f'`{c["code"]}` → ${c["amount"]:.2f}' for c in codes]
        fields = []
        chunk, size = [], 0
        for line in code_lines:
            if size + len(line) + 1 > 1024 and chunk:
                fields.append({'name': 'Codes' if len(fields) == 0 else '...', 'value': '\n'.join(chunk)})
                chunk, size = [], 0
            chunk.append(line)
            size += len(line) + 1
        if chunk:
            fields.append({'name': 'Codes' if len(fields) == 0 else '...', 'value': '\n'.join(chunk)})
        payload = {
            'embeds': [{
                'title': '🎁 Gift Codes Generated',
                'description': f'**{len(codes)}** code(s) × **${amount:.2f}** each',
                'color': 3447003,
                'fields': fields,
                'footer': {'text': 'DrewShop Admin'},
                'timestamp': datetime.utcnow().isoformat() + 'Z',
            }]
        }
        req = Request(webhook, data=json.dumps(payload).encode(), method='POST')
        req.add_header('Content-Type', 'application/json')
        urlopen(req, timeout=10)
        logger.info('Gift codes webhook sent: %d code(s)', len(codes))
    except (URLError, OSError, Exception) as e:
        logger.warning('Gift codes webhook failed: %s', e)

def _send_redeemed_to_discord(code, amount, user):
    """Send gift code redemption to Discord webhook."""
    webhook = (Config.DISCORD_GIFTCODE_WEBHOOK or '').strip()
    if not webhook:
        logger.warning('DISCORD_GIFTCODE_WEBHOOK not set, skipping redeem webhook')
        return
    try:
        payload = {
            'embeds': [{
                'title': '✅ Gift Code Redeemed',
                'description': f'Code `{code}` was redeemed for **${float(amount):.2f}**',
                'color': 3066993,
                'fields': [
                    {'name': 'Code', 'value': f'`{code}`', 'inline': True},
                    {'name': 'Amount', 'value': f'${float(amount):.2f}', 'inline': True},
                    {'name': 'Redeemed by', 'value': user.username or user.email or '—', 'inline': True},
                ],
                'footer': {'text': 'DrewShop'},
                'timestamp': datetime.utcnow().isoformat() + 'Z',
            }]
        }
        req = Request(webhook, data=json.dumps(payload).encode(), method='POST')
        req.add_header('Content-Type', 'application/json')
        urlopen(req, timeout=10)
        logger.info('Gift code redeemed webhook sent: %s', code)
    except (URLError, OSError, Exception) as e:
        logger.warning('Gift code redeemed webhook failed: %s', e)

def _generate_code(length=16):
    """Generate a readable gift code (alphanumeric, uppercase)."""
    chars = string.ascii_uppercase + string.digits
    return ''.join(secrets.choice(chars) for _ in range(length))

# ── Admin: list and create ──
@giftcodes_bp.route('/', methods=['GET'])
@require_admin
def list_giftcodes():
    codes = GiftCode.query.order_by(GiftCode.created_at.desc()).limit(200).all()
    out = []
    for g in codes:
        used_by = User.query.get(g.used_by_id) if g.used_by_id else None
        out.append({
            'id': g.id,
            'code': g.code,
            'amount': float(g.amount),
            'used_by_id': g.used_by_id,
            'used_by_email': used_by.email if used_by else None,
            'used_by_username': used_by.username if used_by else None,
            'used_at': g.used_at.isoformat() if g.used_at else None,
            'created_at': g.created_at.isoformat() if g.created_at else None,
        })
    return jsonify(out)

@giftcodes_bp.route('/', methods=['POST'])
@require_admin
def create_giftcode():
    data = request.get_json() or {}
    amount = float(data.get('amount', 0))
    count = int(data.get('count', 1))
    if amount < 0.01 or amount > 1000:
        return jsonify({'error': 'Amount must be between $0.01 and $1000'}), 400
    if count < 1 or count > 50:
        return jsonify({'error': 'Count must be between 1 and 50'}), 400

    created = []
    for _ in range(count):
        code = _generate_code()
        while GiftCode.query.filter_by(code=code).first():
            code = _generate_code()
        g = GiftCode(code=code, amount=Decimal(str(amount)))
        db.session.add(g)
        db.session.flush()
        created.append({'id': g.id, 'code': g.code, 'amount': float(g.amount)})
    db.session.commit()
    _send_giftcodes_to_discord(created, amount)
    return jsonify({'codes': created})

@giftcodes_bp.route('/<id>', methods=['DELETE'])
@require_admin
def delete_giftcode(id):
    """Delete a gift code (active or redeemed). Does not reverse balance for redeemed codes."""
    g = GiftCode.query.get_or_404(id)
    db.session.delete(g)
    db.session.commit()
    return jsonify({'ok': True})

# ── User: redeem ──
@giftcodes_bp.route('/redeem', methods=['POST'])
@require_auth
def redeem():
    data = request.get_json() or {}
    code = (data.get('code') or '').strip().upper()
    if not code:
        return jsonify({'error': 'Code required'}), 400

    g = GiftCode.query.filter_by(code=code).first()
    if not g:
        return jsonify({'error': 'Invalid or expired code'}), 404
    if g.used_by_id:
        return jsonify({'error': 'This code has already been redeemed'}), 400

    user_id = session.get('user_id')
    user = User.query.get_or_404(user_id)
    amount = Decimal(str(g.amount))

    g.used_by_id = user_id
    g.used_at = datetime.utcnow()
    user.balance = (user.balance or 0) + amount
    db.session.commit()

    _send_redeemed_to_discord(code, amount, user)
    return jsonify({'ok': True, 'amount': float(amount), 'balance': float(user.balance)})
