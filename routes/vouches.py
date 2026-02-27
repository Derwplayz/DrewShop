from flask import Blueprint, request, jsonify
from extensions import db
from models import Vouch
from .auth import require_admin
from config import Config
import uuid

vouches_bp = Blueprint('vouches', __name__)

def vouch_to_dict(v):
    return {
        'id': v.id,
        'buyer_username': v.buyer_username,
        'item_name': v.item_name,
        'screenshot_url': v.screenshot_url,
        'created_at': v.created_at.isoformat() if v.created_at else None,
    }

@vouches_bp.route('', methods=['GET'])
def list_vouches():
    vouches = Vouch.query.order_by(Vouch.created_at.desc()).limit(100).all()
    return jsonify([vouch_to_dict(v) for v in vouches])

@vouches_bp.route('', methods=['POST'])
@require_admin
def create_vouch():
    data = request.form.to_dict() if request.form else request.get_json() or {}
    
    if request.files and 'screenshot' in request.files:
        f = request.files['screenshot']
        if f.filename:
            ext = f.filename.rsplit('.', 1)[-1].lower()
            if ext in ('png', 'jpg', 'jpeg', 'webp'):
                fn = f"{uuid.uuid4().hex}.{ext}"
                f.save(Config.VOUCH_SCREENSHOTS_FOLDER / fn)
                data['screenshot_url'] = f'/uploads/vouch-screenshots/{fn}'
    
    if not data.get('screenshot_url'):
        return jsonify({'error': 'Screenshot required'}), 400
    if not data.get('buyer_username', '').strip():
        return jsonify({'error': 'Buyer username required'}), 400
    if not data.get('item_name', '').strip():
        return jsonify({'error': 'Item name required'}), 400
    
    vouch = Vouch(
        buyer_username=data['buyer_username'].strip(),
        item_name=data['item_name'].strip(),
        screenshot_url=data['screenshot_url']
    )
    db.session.add(vouch)
    db.session.commit()
    return jsonify(vouch_to_dict(vouch)), 201

@vouches_bp.route('/<id>', methods=['DELETE'])
@require_admin
def delete_vouch(id):
    vouch = Vouch.query.get_or_404(id)
    db.session.delete(vouch)
    db.session.commit()
    return jsonify({'ok': True})
