from flask import Blueprint, request, jsonify, session
from extensions import db
from models import Order, Message, User, Item
from config import Config
from routes.leaderboard import get_user_discount_percent

stripe_bp = Blueprint('stripe', __name__)

@stripe_bp.route('/create-checkout', methods=['POST'])
def create_checkout():
    try:
        import stripe
        stripe.api_key = Config.STRIPE_SECRET_KEY
        if not stripe.api_key:
            return jsonify({'error': 'Stripe not configured'}), 500
        
        data = request.get_json() or {}
        item_ids = data.get('item_ids') or ([data.get('item_id')] if data.get('item_id') else [])
        user_id = data.get('user_id') or session.get('user_id')
        base = request.host_url.rstrip('/')
        success_url = data.get('success_url') or f'{base}/orders.html'
        cancel_url = data.get('cancel_url') or base
        
        if not item_ids or not user_id:
            return jsonify({'error': 'item_ids (or item_id) and user_id required'}), 400
        
        user = User.query.get_or_404(user_id)
        discount_pct = get_user_discount_percent(user_id)
        multiplier = 1 - (discount_pct / 100)
        line_items = []
        for item_id in item_ids:
            if not item_id:
                continue
            item = Item.query.get(item_id)
            if item and item.visible and item.status == 'active':
                if item.stock is not None and item.stock < 1:
                    return jsonify({'error': f'{item.name} is out of stock'}), 400
                unit_amount = int(float(item.price) * 100 * multiplier)
                if unit_amount < 50:
                    unit_amount = 50
                desc = (item.description or '')[:500]
                if discount_pct:
                    rank = {30: 1, 20: 2, 10: 3}.get(discount_pct, 0)
                    desc = (desc + ' ' if desc else '') + f'(Leaderboard #{rank} - {discount_pct}% off!)'
                line_items.append({
                    'price_data': {
                        'currency': 'usd',
                        'product_data': {'name': item.name, 'description': desc},
                        'unit_amount': unit_amount,
                    },
                    'quantity': 1,
                })
        
        if not line_items:
            return jsonify({'error': 'No valid items'}), 400
        
        checkout_session = stripe.checkout.Session.create(
            payment_method_types=['card'],
            line_items=line_items,
            mode='payment',
            success_url=success_url + '?session_id={CHECKOUT_SESSION_ID}',
            cancel_url=cancel_url,
            metadata={'user_id': user_id, 'item_ids': ','.join(item_ids)},
        )
        return jsonify({'url': checkout_session.url, 'session_id': checkout_session.id})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@stripe_bp.route('/create-add-funds', methods=['POST'])
def create_add_funds():
    """Create Stripe checkout to add balance to user wallet."""
    try:
        import stripe
        stripe.api_key = Config.STRIPE_SECRET_KEY
        if not stripe.api_key:
            return jsonify({'error': 'Stripe not configured'}), 500
        
        data = request.get_json() or {}
        amount = float(data.get('amount', 0))
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({'error': 'Login required'}), 401
        if amount < 1 or amount > 500:
            return jsonify({'error': 'Amount must be between $1 and $500'}), 400
        
        base = request.host_url.rstrip('/')
        success_url = data.get('success_url') or base
        cancel_url = data.get('cancel_url') or base
        
        checkout_session = stripe.checkout.Session.create(
            payment_method_types=['card'],
            line_items=[{
                'price_data': {
                    'currency': 'usd',
                    'product_data': {'name': f'Add ${amount:.2f} to DrewShop Balance', 'description': 'Wallet top-up'},
                    'unit_amount': int(amount * 100),
                },
                'quantity': 1,
            }],
            mode='payment',
            success_url=success_url + '?session_id={CHECKOUT_SESSION_ID}&funded=1',
            cancel_url=cancel_url,
            metadata={'user_id': user_id, 'type': 'balance_topup', 'amount': str(amount)},
        )
        return jsonify({'url': checkout_session.url, 'session_id': checkout_session.id})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@stripe_bp.route('/webhook', methods=['POST'])
def webhook():
    payload = request.data
    sig = request.headers.get('Stripe-Signature', '')
    
    try:
        import stripe
        stripe.api_key = Config.STRIPE_SECRET_KEY
        if Config.STRIPE_WEBHOOK_SECRET:
            event = stripe.Webhook.construct_event(payload, sig, Config.STRIPE_WEBHOOK_SECRET)
        else:
            import json
            event = json.loads(payload)
    except Exception as e:
        return jsonify({'error': str(e)}), 400
    
    if event.get('type') == 'checkout.session.completed':
        sess = event['data']['object']
        meta = sess.get('metadata', {})
        meta_type = meta.get('type', '')
        user_id = meta.get('user_id')
        user = User.query.get(user_id) if user_id else None
        
        if meta_type == 'balance_topup' and user:
            from decimal import Decimal
            amount = float(meta.get('amount', 0))
            if amount > 0:
                user.balance = (user.balance or 0) + Decimal(str(amount))
                db.session.commit()
        elif user:
            item_ids_str = meta.get('item_ids', meta.get('item_id', ''))
            item_ids = [x.strip() for x in str(item_ids_str).split(',') if x.strip()]
            if not item_ids:
                item_ids = [meta.get('item_id')] if meta.get('item_id') else []
            if item_ids:
                amount_total = sess.get('amount_total', 0) / 100
                per_item = amount_total / len(item_ids) if item_ids else amount_total
                for item_id in item_ids:
                    item = Item.query.get(item_id)
                    if item:
                        if item.stock is not None:
                            item.stock = max(0, item.stock - 1)
                        order = Order(
                            user_id=user_id,
                            item_id=item_id,
                            stripe_session_id=sess.get('id'),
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
    
    return jsonify({'received': True})
