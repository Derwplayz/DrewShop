from decimal import Decimal
from flask import Blueprint, request, jsonify, session
from extensions import db
from models import User, Item, Order, Message
from routes.auth import require_auth
from routes.leaderboard import get_user_discount_percent

balance_bp = Blueprint('balance', __name__)

@balance_bp.route('/pay', methods=['POST'])
@require_auth
def pay_with_balance():
    """Pay for cart items using wallet balance."""
    data = request.get_json() or {}
    item_ids = data.get('item_ids') or []
    if not item_ids:
        return jsonify({'error': 'No items to purchase'}), 400
    
    user_id = session.get('user_id')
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
    
    bal = user.balance or Decimal('0')
    if bal < total:
        return jsonify({'error': f'Insufficient balance. You have ${float(bal):.2f}, need ${float(total):.2f}'}), 400
    
    user.balance = bal - total
    per_item = total / len(items)
    for item in items:
        if item.stock is not None:
            item.stock = max(0, item.stock - 1)
        order = Order(
            user_id=user_id,
            item_id=item.id,
            stripe_session_id=None,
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
    db.session.commit()
    
    return jsonify({'ok': True, 'balance': float(user.balance)})
