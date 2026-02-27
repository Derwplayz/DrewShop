"""Plisio crypto payment integration."""
import json
import hmac
import hashlib
import uuid
import requests
from flask import Blueprint, request, jsonify, session
from decimal import Decimal

from config import Config
from extensions import db
from models import Order, Message, User, Item, PlisioInvoice
from routes.leaderboard import get_user_discount_percent

plisio_bp = Blueprint('plisio', __name__)

PLISIO_API = 'https://api.plisio.net/api/v1/invoices/new'


def _verify_plisio_callback(data):
    """Verify Plisio callback using verify_hash (HMAC-SHA1)."""
    data = dict(data)
    verify_hash = data.pop('verify_hash', None)
    if not verify_hash or not Config.PLISIO_API_KEY:
        return False
    if 'expire_utc' in data:
        data['expire_utc'] = str(data['expire_utc'])
    ordered = dict(sorted(data.items()))
    post_string = json.dumps(ordered, separators=(',', ':'), sort_keys=True)
    if isinstance(post_string, str):
        post_string = post_string.encode('utf-8')
    expected = hmac.new(
        Config.PLISIO_API_KEY.encode('utf-8'),
        post_string,
        hashlib.sha1
    ).hexdigest()
    return hmac.compare_digest(expected, verify_hash)


@plisio_bp.route('/create-invoice', methods=['POST'])
def create_invoice():
    """Create a Plisio crypto invoice for cart checkout."""
    if not Config.PLISIO_API_KEY:
        return jsonify({'error': 'Plisio not configured'}), 500

    data = request.get_json() or {}
    item_ids = data.get('item_ids') or []
    user_id = data.get('user_id') or session.get('user_id')
    if not item_ids or not user_id:
        return jsonify({'error': 'item_ids and user_id required'}), 400

    user = User.query.get_or_404(user_id)
    items = []
    total = Decimal('0')
    for item_id in item_ids:
        item = Item.query.get(item_id)
        if item and item.visible and item.status == 'active':
            if item.stock is not None and item.stock < 1:
                return jsonify({'error': f'{item.name} is out of stock'}), 400
            items.append(item)
            total += item.price

    if not items:
        return jsonify({'error': 'No valid items'}), 400

    discount_pct = get_user_discount_percent(user_id)
    if discount_pct:
        total = total * (Decimal('1') - Decimal(str(discount_pct)) / Decimal('100'))

    order_number = f"vd_{uuid.uuid4().hex[:16]}"
    base = request.host_url.rstrip('/')
    callback_url = f"{base}/api/plisio/webhook?json=true"

    inv = PlisioInvoice(
        order_number=order_number,
        user_id=user_id,
        item_ids=json.dumps(item_ids),
        source_amount=total,
        invoice_type='cart',
        status='pending'
    )
    db.session.add(inv)
    db.session.commit()

    params = {
        'api_key': Config.PLISIO_API_KEY,
        'order_number': order_number,
        'order_name': f'DrewShop order ({len(items)} item(s))',
        'source_currency': 'USD',
        'source_amount': float(total),
        'callback_url': callback_url,
        'email': user.email or '',
        'success_invoice_url': f"{base}/orders.html?paid=1",
        'fail_invoice_url': f"{base}/store.html",
    }

    try:
        r = requests.get(PLISIO_API, params=params, timeout=15)
        resp = r.json()
    except Exception as e:
        return jsonify({'error': str(e)}), 500

    if resp.get('status') != 'success':
        msg = resp.get('data', {}).get('message', 'Plisio error')
        return jsonify({'error': msg}), 400

    inv_data = resp.get('data', {})
    inv.plisio_txn_id = inv_data.get('txn_id')
    db.session.commit()

    invoice_url = inv_data.get('invoice_url')
    if not invoice_url:
        return jsonify({'error': 'No invoice URL returned'}), 500

    return jsonify({'url': invoice_url, 'order_number': order_number})


@plisio_bp.route('/create-add-funds-invoice', methods=['POST'])
def create_add_funds_invoice():
    """Create a Plisio invoice to add USD amount to user balance."""
    if not Config.PLISIO_API_KEY:
        return jsonify({'error': 'Plisio not configured'}), 500

    data = request.get_json() or {}
    amount = float(data.get('amount', 0))
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'error': 'Login required'}), 401
    if amount < 1 or amount > 500:
        return jsonify({'error': 'Amount must be between $1 and $500'}), 400

    user = User.query.get_or_404(user_id)
    order_number = f"vd_bal_{uuid.uuid4().hex[:12]}"
    base = request.host_url.rstrip('/')
    callback_url = f"{base}/api/plisio/webhook?json=true"

    inv = PlisioInvoice(
        order_number=order_number,
        user_id=user_id,
        item_ids=None,
        source_amount=Decimal(str(amount)),
        invoice_type='balance_topup',
        status='pending'
    )
    db.session.add(inv)
    db.session.commit()

    params = {
        'api_key': Config.PLISIO_API_KEY,
        'order_number': order_number,
        'order_name': f'DrewShop balance +${amount:.2f}',
        'source_currency': 'USD',
        'source_amount': amount,
        'callback_url': callback_url,
        'email': user.email or '',
        'success_invoice_url': f"{base}/store.html?funded=1",
        'fail_invoice_url': f"{base}/store.html",
    }

    try:
        r = requests.get(PLISIO_API, params=params, timeout=15)
        resp = r.json()
    except Exception as e:
        return jsonify({'error': str(e)}), 500

    if resp.get('status') != 'success':
        msg = resp.get('data', {}).get('message', 'Plisio error')
        return jsonify({'error': msg}), 400

    inv_data = resp.get('data', {})
    inv.plisio_txn_id = inv_data.get('txn_id')
    db.session.commit()

    invoice_url = inv_data.get('invoice_url')
    if not invoice_url:
        return jsonify({'error': 'No invoice URL returned'}), 500

    return jsonify({'url': invoice_url})


@plisio_bp.route('/webhook', methods=['POST'])
def webhook():
    """Handle Plisio payment callback. Add json=true to URL for JSON body."""
    if request.is_json:
        data = request.get_json()
    else:
        data = request.form.to_dict()

    if not _verify_plisio_callback(dict(data)):
        return jsonify({'error': 'Invalid signature'}), 422

    status = data.get('status')
    order_number = data.get('order_number', '')
    txn_id = data.get('txn_id', '')

    if status != 'completed':
        inv = PlisioInvoice.query.filter_by(order_number=order_number).first()
        if inv and status in ('expired', 'cancelled', 'error'):
            inv.status = status
            db.session.commit()
        return jsonify({'received': True})

    inv = PlisioInvoice.query.filter_by(order_number=order_number).first()
    if not inv or inv.status == 'completed':
        return jsonify({'received': True})

    if inv.invoice_type == 'balance_topup':
        user = User.query.get(inv.user_id)
        if user:
            user.balance = (user.balance or Decimal('0')) + inv.source_amount
        inv.status = 'completed'
        db.session.commit()
        return jsonify({'received': True})

    try:
        item_ids = json.loads(inv.item_ids) if inv.item_ids else []
    except (json.JSONDecodeError, TypeError):
        item_ids = []

    source_amount = float(inv.source_amount)
    per_item = source_amount / len(item_ids) if item_ids else source_amount

    for item_id in item_ids:
        item = Item.query.get(item_id)
        if item:
            if item.stock is not None:
                item.stock = max(0, item.stock - 1)
            order = Order(
                user_id=inv.user_id,
                item_id=item_id,
                plisio_txn_id=txn_id,
                amount_paid=per_item,
                status='pending'
            )
            db.session.add(order)
            db.session.flush()
            msg = Message(
                order_id=order.id,
                sender_role='system',
                content='Order received! Admin will deliver your item shortly.'
            )
            db.session.add(msg)

    inv.status = 'completed'
    db.session.commit()

    return jsonify({'received': True})
