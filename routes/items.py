from flask import Blueprint, request, jsonify
from extensions import db
from models import Item, Game
from .auth import require_admin
from config import Config
import os
import uuid

items_bp = Blueprint('items', __name__)

def item_to_dict(item):
    return {
        'id': item.id,
        'game_id': item.game_id,
        'game_name': item.game.name if item.game else None,
        'game_icon_url': item.game.icon_url if item.game else None,
        'game_accent_color': item.game.accent_color if item.game else '#1d4ed8',
        'name': item.name,
        'category': item.category,
        'rarity': item.rarity,
        'price': float(item.price),
        'original_price': float(item.original_price) if item.original_price else None,
        'stock': item.stock,
        'image_url': item.image_url,
        'description': item.description,
        'limited': item.limited,
        'status': item.status,
        'visible': item.visible,
        'created_at': item.created_at.isoformat() if item.created_at else None,
    }

@items_bp.route('', methods=['GET'])
def list_items():
    game_id = request.args.get('game_id')
    visible_only = request.args.get('visible', 'true').lower() == 'true'
    q = Item.query
    if game_id:
        q = q.filter_by(game_id=game_id)
    if visible_only:
        q = q.filter_by(visible=True, status='active')
    items = q.order_by(Item.created_at.desc()).all()
    return jsonify([item_to_dict(i) for i in items])

@items_bp.route('/<id>', methods=['GET'])
def get_item(id):
    item = Item.query.get_or_404(id)
    return jsonify(item_to_dict(item))

@items_bp.route('', methods=['POST'])
@require_admin
def create_item():
    data = request.form.to_dict() if request.form else request.get_json() or {}
    if request.files and 'image' in request.files:
        f = request.files['image']
        if f.filename:
            ext = f.filename.rsplit('.', 1)[-1].lower()
            if ext in ('png', 'jpg', 'jpeg', 'webp'):
                fn = f"{uuid.uuid4().hex}.{ext}"
                f.save(Config.ITEM_IMAGES_FOLDER / fn)
                data['image_url'] = f'/uploads/item-images/{fn}'
    
    if isinstance(data.get('price'), str):
        data['price'] = float(data['price']) if data['price'] else 0
    if isinstance(data.get('original_price'), str):
        data['original_price'] = float(data['original_price']) if data['original_price'] else None
    if isinstance(data.get('stock'), str):
        data['stock'] = int(data['stock']) if data['stock'] else None
    # FormData sends booleans as strings 'true'/'false'
    for k in ('limited', 'visible'):
        if k in data and isinstance(data[k], str):
            data[k] = data[k].lower() in ('true', '1', 'yes')
    
    game_id = data.get('game_id')
    if not game_id or not Game.query.get(game_id):
        return jsonify({'error': 'Valid game_id required'}), 400
    if not data.get('name', '').strip():
        return jsonify({'error': 'Name required'}), 400
    if not data.get('price'):
        return jsonify({'error': 'Price required'}), 400
    
    item = Item(
        game_id=game_id,
        name=data['name'].strip(),
        category=data.get('category', 'Skins / Cosmetics'),
        rarity=data.get('rarity', 'Common'),
        price=data['price'],
        original_price=data.get('original_price'),
        stock=data.get('stock'),
        image_url=data.get('image_url'),
        description=data.get('description'),
        limited=data.get('limited', False),
        status=data.get('status', 'active'),
        visible=data.get('visible', True)
    )
    db.session.add(item)
    db.session.commit()
    return jsonify(item_to_dict(item)), 201

@items_bp.route('/<id>', methods=['PUT'])
@require_admin
def update_item(id):
    item = Item.query.get_or_404(id)
    data = request.form.to_dict() if request.form else request.get_json() or {}
    
    if request.files and 'image' in request.files:
        f = request.files['image']
        if f.filename:
            ext = f.filename.rsplit('.', 1)[-1].lower()
            if ext in ('png', 'jpg', 'jpeg', 'webp'):
                fn = f"{uuid.uuid4().hex}.{ext}"
                f.save(Config.ITEM_IMAGES_FOLDER / fn)
                data['image_url'] = f'/uploads/item-images/{fn}'
    
    for k in ['name', 'game_id', 'category', 'rarity', 'price', 'original_price', 'stock',
              'image_url', 'description', 'limited', 'status', 'visible']:
        if k in data:
            v = data[k]
            if k == 'price' and isinstance(v, str):
                v = float(v) if v else 0
            if k == 'original_price' and isinstance(v, str):
                v = float(v) if v else None
            if k == 'stock' and isinstance(v, str):
                v = int(v) if v else None
            if k in ('limited', 'visible') and isinstance(v, str):
                v = v.lower() in ('true', '1', 'yes')
            setattr(item, k, v)
    
    db.session.commit()
    return jsonify(item_to_dict(item))

@items_bp.route('/<id>', methods=['DELETE'])
@require_admin
def delete_item(id):
    item = Item.query.get_or_404(id)
    db.session.delete(item)
    db.session.commit()
    return jsonify({'ok': True})
