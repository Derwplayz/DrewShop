from flask import Blueprint, request, jsonify
from extensions import db
from models import Category, Item
from .auth import require_admin

categories_bp = Blueprint('categories', __name__)

def category_to_dict(cat):
    count = Item.query.filter_by(category=cat.name).count()
    return {
        'id': cat.id,
        'name': cat.name,
        'game': cat.game or 'All Games',
        'count': count,
        'created_at': cat.created_at.isoformat() if cat.created_at else None,
    }

@categories_bp.route('', methods=['GET'])
def list_categories():
    cats = Category.query.order_by(Category.name).all()
    return jsonify([category_to_dict(c) for c in cats])

@categories_bp.route('', methods=['POST'])
@require_admin
def create_category():
    data = request.get_json() or {}
    name = (data.get('name') or '').strip()
    if not name:
        return jsonify({'error': 'Category name required'}), 400
    game = (data.get('game') or 'All Games').strip() or 'All Games'
    existing = Category.query.filter_by(name=name, game=game).first()
    if existing:
        return jsonify({'error': 'Category already exists'}), 400
    cat = Category(name=name, game=game)
    db.session.add(cat)
    db.session.commit()
    return jsonify(category_to_dict(cat)), 201

@categories_bp.route('/<id>', methods=['DELETE'])
@require_admin
def delete_category(id):
    cat = Category.query.get_or_404(id)
    db.session.delete(cat)
    db.session.commit()
    return jsonify({'ok': True})
