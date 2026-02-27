from datetime import datetime, timezone

from flask import Blueprint, request, jsonify, session
from extensions import db
from models import Order, Item, User
from .auth import require_auth, require_admin

orders_bp = Blueprint('orders', __name__)

CANCEL_WINDOW_MINUTES = 30

def order_to_dict(order):
    u = order.user
    if order.plisio_txn_id:
        payment_method = 'Crypto'
    elif order.stripe_session_id:
        payment_method = 'Card'
    else:
        payment_method = 'Balance'
    return {
        'id': order.id,
        'user_id': order.user_id,
        'item_id': order.item_id,
        'item_name': order.item.name if order.item else None,
        'item_image_url': order.item.image_url if order.item else None,
        'game_name': order.item.game.name if order.item and order.item.game else None,
        'amount_paid': float(order.amount_paid),
        'status': order.status,
        'payment_method': payment_method,
        'created_at': order.created_at.isoformat() if order.created_at else None,
        'user_email': u.email if u else None,
        'username': u.username if u else None,
        'user_avatar_url': u.profile_picture_url if u else None,
    }

@orders_bp.route('', methods=['GET'])
@require_auth
def list_orders():
    is_admin = session.get('role') == 'admin'
    current_user = session.get('user_id')
    # Only admins can filter by user_id or see all orders; buyers see only their own
    user_id = request.args.get('user_id') if is_admin else None
    if is_admin and user_id:
        q = Order.query.filter_by(user_id=user_id)
    elif is_admin:
        q = Order.query
    else:
        q = Order.query.filter_by(user_id=current_user)
    
    orders = q.order_by(Order.created_at.desc()).all()
    return jsonify([order_to_dict(o) for o in orders])

@orders_bp.route('/<id>', methods=['GET'])
@require_auth
def get_order(id):
    order = Order.query.get_or_404(id)
    if session.get('role') != 'admin' and order.user_id != session.get('user_id'):
        return jsonify({'error': 'Forbidden'}), 403
    return jsonify(order_to_dict(order))

@orders_bp.route('/<id>/deliver', methods=['POST'])
@require_admin
def mark_delivered(id):
    order = Order.query.get_or_404(id)
    order.status = 'delivered'
    db.session.commit()
    return jsonify(order_to_dict(order))

@orders_bp.route('/<id>/cancel', methods=['POST'])
@require_auth
def cancel_order(id):
    """Admin only: immediately cancel a pending order."""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Admin only'}), 403
    order = Order.query.get_or_404(id)
    if order.status == 'delivered':
        return jsonify({'error': 'Delivered orders cannot be cancelled'}), 400
    if order.status not in ('pending', 'cancel_requested'):
        return jsonify({'error': 'Only pending orders can be cancelled'}), 400

    order.status = 'cancelled'
    if order.item and order.item.stock is not None:
        order.item.stock = (order.item.stock or 0) + 1
    user = User.query.get(order.user_id)
    if user:
        user.balance = (user.balance or 0) + order.amount_paid
    from models import Message
    from extensions import socketio
    msg = Message(order_id=order.id, sender_role='system', content=f'Order cancelled. ${float(order.amount_paid):.2f} refunded to your balance.')
    db.session.add(msg)
    db.session.commit()
    socketio.emit('new_message', {
        'id': msg.id, 'order_id': msg.order_id, 'sender_role': msg.sender_role,
        'content': msg.content, 'attachments': [], 'created_at': msg.created_at.isoformat() if msg.created_at else None
    }, room=f'order_{order.id}')
    return jsonify(order_to_dict(order))


@orders_bp.route('/<id>/request-cancel', methods=['POST'])
@require_auth
def request_cancel(id):
    """User: request cancellation (goes to admin for review)."""
    if session.get('role') == 'admin':
        return jsonify({'error': 'Use Cancel Order for admin'}), 400
    order = Order.query.get_or_404(id)
    if order.user_id != session.get('user_id'):
        return jsonify({'error': 'Forbidden'}), 403
    if order.status == 'delivered':
        return jsonify({'error': 'Delivered orders cannot be cancelled'}), 400
    if order.status != 'pending':
        return jsonify({'error': 'Cancel already requested or order not pending'}), 400

    created = order.created_at
    if not created:
        return jsonify({'error': 'Invalid order'}), 400
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)
    mins_ago = (now - created).total_seconds() / 60
    if mins_ago > CANCEL_WINDOW_MINUTES:
        return jsonify({'error': f'Cancel requests only within {CANCEL_WINDOW_MINUTES} minutes of purchase'}), 400

    order.status = 'cancel_requested'
    from models import Message
    from extensions import socketio
    msg = Message(
        order_id=order.id,
        sender_role='system',
        content='Buyer has requested to cancel this order. Please review and approve or reject.'
    )
    db.session.add(msg)
    db.session.commit()
    socketio.emit('new_message', {
        'id': msg.id, 'order_id': msg.order_id, 'sender_role': msg.sender_role,
        'content': msg.content, 'attachments': [], 'created_at': msg.created_at.isoformat() if msg.created_at else None
    }, room=f'order_{order.id}')
    return jsonify(order_to_dict(order))


@orders_bp.route('/<id>/withdraw-cancel', methods=['POST'])
@require_auth
def withdraw_cancel(id):
    """User: withdraw their cancel request (order back to pending)."""
    if session.get('role') == 'admin':
        return jsonify({'error': 'Use Reject Cancel for admin'}), 400
    order = Order.query.get_or_404(id)
    if order.user_id != session.get('user_id'):
        return jsonify({'error': 'Forbidden'}), 403
    if order.status != 'cancel_requested':
        return jsonify({'error': 'No cancel request to withdraw'}), 400

    order.status = 'pending'
    from models import Message
    from extensions import socketio
    msg = Message(
        order_id=order.id,
        sender_role='system',
        content='Buyer has withdrawn the cancel request. Order is active again.'
    )
    db.session.add(msg)
    db.session.commit()
    socketio.emit('new_message', {
        'id': msg.id, 'order_id': msg.order_id, 'sender_role': msg.sender_role,
        'content': msg.content, 'attachments': [], 'created_at': msg.created_at.isoformat() if msg.created_at else None
    }, room=f'order_{order.id}')
    return jsonify(order_to_dict(order))


@orders_bp.route('/<id>/approve-cancel', methods=['POST'])
@require_auth
def approve_cancel(id):
    """Admin: approve user's cancel request."""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Admin only'}), 403
    order = Order.query.get_or_404(id)
    if order.status != 'cancel_requested':
        return jsonify({'error': 'No cancel request to approve'}), 400

    order.status = 'cancelled'
    if order.item and order.item.stock is not None:
        order.item.stock = (order.item.stock or 0) + 1
    user = User.query.get(order.user_id)
    if user:
        user.balance = (user.balance or 0) + order.amount_paid
    from models import Message
    from extensions import socketio
    msg = Message(order_id=order.id, sender_role='system', content='Your cancel request was approved. Order has been cancelled. Amount refunded to your balance.')
    db.session.add(msg)
    db.session.commit()
    socketio.emit('new_message', {
        'id': msg.id, 'order_id': msg.order_id, 'sender_role': msg.sender_role,
        'content': msg.content, 'attachments': [], 'created_at': msg.created_at.isoformat() if msg.created_at else None
    }, room=f'order_{order.id}')
    return jsonify(order_to_dict(order))


@orders_bp.route('/<id>/reject-cancel', methods=['POST'])
@require_auth
def reject_cancel(id):
    """Admin: reject user's cancel request."""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Admin only'}), 403
    order = Order.query.get_or_404(id)
    if order.status != 'cancel_requested':
        return jsonify({'error': 'No cancel request to reject'}), 400

    order.status = 'pending'
    from models import Message
    from extensions import socketio
    msg = Message(order_id=order.id, sender_role='system', content='Your cancel request was rejected. Order remains active.')
    db.session.add(msg)
    db.session.commit()
    socketio.emit('new_message', {
        'id': msg.id, 'order_id': msg.order_id, 'sender_role': msg.sender_role,
        'content': msg.content, 'attachments': [], 'created_at': msg.created_at.isoformat() if msg.created_at else None
    }, room=f'order_{order.id}')
    return jsonify(order_to_dict(order))


@orders_bp.route('/<id>/reopen', methods=['POST'])
@require_auth
def reopen_order(id):
    """Admin only: reopen a cancelled order (back to pending)."""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Admin only'}), 403
    order = Order.query.get_or_404(id)
    if order.status != 'cancelled':
        return jsonify({'error': 'Only cancelled orders can be reopened'}), 400

    order.status = 'pending'
    if order.item and order.item.stock is not None:
        order.item.stock = max(0, (order.item.stock or 0) - 1)
    db.session.commit()
    return jsonify(order_to_dict(order))
