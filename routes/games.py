from flask import Blueprint, request, jsonify
from extensions import db
from models import Game, Item
from .auth import require_admin
from config import Config
import uuid

games_bp = Blueprint('games', __name__)

@games_bp.route('', methods=['GET'])
def list_games():
    visible_only = request.args.get('visible', 'false').lower() == 'true'
    q = Game.query
    if visible_only:
        q = q.filter_by(visible=True)
    games = q.order_by(Game.name).all()
    return jsonify([{
        'id': g.id,
        'name': g.name,
        'accent_color': g.accent_color or '#1d4ed8',
        'icon_url': g.icon_url,
        'visible': g.visible,
        'created_at': g.created_at.isoformat() if g.created_at else None,
        'item_count': g.items.count()
    } for g in games])

@games_bp.route('/<id>', methods=['GET'])
def get_game(id):
    g = Game.query.get_or_404(id)
    return jsonify({
        'id': g.id,
        'name': g.name,
        'accent_color': g.accent_color or '#1d4ed8',
        'icon_url': g.icon_url,
        'visible': g.visible,
        'created_at': g.created_at.isoformat() if g.created_at else None,
        'item_count': g.items.count()
    })

@games_bp.route('', methods=['POST'])
@require_admin
def create_game():
    data = request.get_json()
    name = data.get('name', '').strip()
    if not name:
        return jsonify({'error': 'Name required'}), 400
    game = Game(
        name=name,
        accent_color=data.get('accent_color', '#1d4ed8'),
        icon_url=data.get('icon_url'),
        visible=data.get('visible', True)
    )
    db.session.add(game)
    db.session.commit()
    return jsonify({
        'id': game.id,
        'name': game.name,
        'accent_color': game.accent_color,
        'icon_url': game.icon_url,
        'visible': game.visible,
        'created_at': game.created_at.isoformat(),
        'item_count': 0
    }), 201

@games_bp.route('/<id>', methods=['PUT'])
@require_admin
def update_game(id):
    game = Game.query.get_or_404(id)
    data = request.form.to_dict() if request.form else request.get_json() or {}
    if request.files and 'icon' in request.files:
        f = request.files['icon']
        if f.filename:
            ext = f.filename.rsplit('.', 1)[-1].lower()
            if ext in ('png', 'jpg', 'jpeg', 'webp'):
                fn = f"{uuid.uuid4().hex}.{ext}"
                f.save(Config.GAME_ICONS_FOLDER / fn)
                data['icon_url'] = f'/uploads/game-icons/{fn}'
    if isinstance(data.get('visible'), str):
        data['visible'] = data['visible'].lower() in ('true', '1', 'yes')
    if 'name' in data:
        game.name = data['name'].strip() or game.name
    if 'accent_color' in data:
        game.accent_color = data['accent_color']
    if 'icon_url' in data:
        game.icon_url = data['icon_url']
    if 'visible' in data:
        game.visible = bool(data['visible'])
    db.session.commit()
    return jsonify({
        'id': game.id,
        'name': game.name,
        'accent_color': game.accent_color,
        'icon_url': game.icon_url,
        'visible': game.visible,
        'item_count': game.items.count()
    })

@games_bp.route('/<id>', methods=['DELETE'])
@require_admin
def delete_game(id):
    game = Game.query.get_or_404(id)
    if game.items.count() > 0:
        return jsonify({'error': 'Cannot delete game with items'}), 400
    db.session.delete(game)
    db.session.commit()
    return jsonify({'ok': True})
