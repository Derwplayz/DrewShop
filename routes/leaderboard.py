from flask import Blueprint, request, jsonify
from extensions import db
from models import User, Order
from sqlalchemy import func

leaderboard_bp = Blueprint('leaderboard', __name__)

LEADERBOARD_DISCOUNTS = {1: 30, 2: 20, 3: 10}

def get_top3_user_ids():
    """Top 3 user IDs by total spent on delivered orders."""
    rows = db.session.query(
        User.id,
        func.coalesce(func.sum(Order.amount_paid), 0).label('total_spent')
    ).join(Order, Order.user_id == User.id).filter(
        Order.status == 'delivered'
    ).group_by(User.id).order_by(
        func.coalesce(func.sum(Order.amount_paid), 0).desc()
    ).limit(3).all()
    return [r.id for r in rows]

def get_user_discount_percent(user_id):
    """Returns 30, 20, 10, or 0 for 1st, 2nd, 3rd, or not in top 3."""
    top3 = get_top3_user_ids()
    for i, uid in enumerate(top3):
        if uid == user_id:
            return LEADERBOARD_DISCOUNTS.get(i + 1, 0)
    return 0

@leaderboard_bp.route('', methods=['GET'])
def get_leaderboard():
    """Top buyers by total spent (delivered orders only). Public endpoint."""
    limit = min(int(request.args.get('limit', 10)), 50)
    rows = db.session.query(
        User.id,
        User.username,
        User.email,
        User.profile_picture_url,
        func.coalesce(func.sum(Order.amount_paid), 0).label('total_spent')
    ).join(Order, Order.user_id == User.id).filter(
        Order.status == 'delivered'
    ).group_by(User.id).order_by(
        func.coalesce(func.sum(Order.amount_paid), 0).desc()
    ).limit(limit).all()
    return jsonify([{
        'rank': i + 1,
        'user_id': r.id,
        'username': r.username or (r.email.split('@')[0] if r.email else 'Anonymous'),
        'profile_picture_url': r.profile_picture_url,
        'total_spent': float(r.total_spent),
    } for i, r in enumerate(rows)])
