from flask import Blueprint, jsonify
from extensions import db
from models import Order, Item, Game
from sqlalchemy import func
from .auth import require_admin

stats_bp = Blueprint('stats', __name__)

@stats_bp.route('', methods=['GET'])
@require_admin
def get_stats():
    revenue = db.session.query(func.coalesce(func.sum(Order.amount_paid), 0)).filter(
        Order.status == 'delivered'
    ).scalar() or 0
    order_count = Order.query.count()
    pending_count = Order.query.filter_by(status='pending').count()
    listing_count = Item.query.filter_by(visible=True, status='active').count()
    top_rows = db.session.query(
        Item, func.count(Order.id).label('sold'), func.coalesce(func.sum(Order.amount_paid), 0).label('revenue')
    ).outerjoin(Order, Order.item_id == Item.id).group_by(Item.id).order_by(
        func.count(Order.id).desc()
    ).limit(5).all()
    top_items = [{
        'id': item.id, 'name': item.name, 'rarity': item.rarity, 'stock': item.stock,
        'sold': sold, 'revenue': float(rev),
        'game_name': item.game.name if item.game else None,
    } for item, sold, rev in top_rows]
    return jsonify({
        'revenue': float(revenue),
        'orders': order_count,
        'pending': pending_count,
        'listings': listing_count,
        'top_items': top_items,
    })
