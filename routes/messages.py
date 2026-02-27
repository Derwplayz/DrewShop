import json
import os
import uuid
from pathlib import Path

from flask import Blueprint, request, jsonify, session
from werkzeug.utils import secure_filename

from config import Config
from extensions import db
from models import Message, Order
from .auth import require_auth

messages_bp = Blueprint('messages', __name__)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp', 'pdf', 'txt', 'doc', 'docx', 'zip', 'rar'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def msg_to_dict(m, buyer_avatar_url=None):
    atts = []
    if m.attachments:
        try:
            atts = json.loads(m.attachments) if isinstance(m.attachments, str) else (m.attachments or [])
        except (json.JSONDecodeError, TypeError):
            pass
    d = {
        'id': m.id,
        'order_id': m.order_id,
        'sender_role': m.sender_role,
        'content': m.content,
        'attachments': atts,
        'created_at': m.created_at.isoformat() if m.created_at else None,
    }
    d['sender_avatar_url'] = buyer_avatar_url if m.sender_role == 'buyer' else None
    return d

@messages_bp.route('', methods=['GET'])
@require_auth
def list_messages():
    order_id = request.args.get('order_id')
    if not order_id:
        return jsonify({'error': 'order_id required'}), 400
    order = Order.query.get_or_404(order_id)
    if session.get('role') != 'admin' and order.user_id != session.get('user_id'):
        return jsonify({'error': 'Forbidden'}), 403
    buyer_avatar = order.user.profile_picture_url if order.user else None
    msgs = Message.query.filter_by(order_id=order_id).order_by(Message.created_at).all()
    return jsonify([msg_to_dict(m, buyer_avatar) for m in msgs])

def _create_message_internal(order_id, sender_role, content, attachments):
    msg = Message(order_id=order_id, sender_role=sender_role, content=content or '')
    if attachments:
        msg.attachments = json.dumps(attachments)
    db.session.add(msg)
    db.session.commit()
    from extensions import socketio
    from models import Order
    order = Order.query.get(order_id)
    buyer_avatar = order.user.profile_picture_url if order and order.user else None
    socketio.emit('new_message', msg_to_dict(msg, buyer_avatar), room=f'order_{order_id}')
    return msg

@messages_bp.route('', methods=['POST'])
@require_auth
def create_message():
    order_id = None
    content = ''
    attachments = []

    if request.is_json:
        data = request.get_json(silent=True) or {}
        order_id = data.get('order_id')
        content = (data.get('content') or '').strip()
    else:
        order_id = request.form.get('order_id')
        content = (request.form.get('content') or '').strip()
        files = request.files.getlist('files') or request.files.getlist('file') or []
        if files and order_id:
            order = Order.query.get_or_404(order_id)
            role = session.get('role')
            if role != 'admin' and order.user_id != session.get('user_id'):
                return jsonify({'error': 'Forbidden'}), 403
            order_dir = Config.CHAT_ORDERS_FOLDER / order_id
            order_dir.mkdir(parents=True, exist_ok=True)
            for f in files:
                if f and f.filename and allowed_file(f.filename):
                    f.seek(0, 2)
                    size = f.tell()
                    f.seek(0)
                    if size > Config.CHAT_FILE_MAX_SIZE:
                        continue
                    safe_name = secure_filename(f.filename)
                    if len(safe_name) > 60:
                        name, ext_part = safe_name.rsplit('.', 1)
                        safe_name = name[:56] + '.' + ext_part
                    fname = f"{uuid.uuid4().hex[:12]}_{safe_name}"
                    path = order_dir / fname
                    f.save(str(path))
                    rel = f"chat-orders/{order_id}/{fname}"
                    attachments.append({'url': f'/uploads/{rel}', 'filename': safe_name})

    if not order_id:
        return jsonify({'error': 'order_id required'}), 400
    if not content and not attachments:
        return jsonify({'error': 'content or files required'}), 400

    order = Order.query.get_or_404(order_id)
    role = session.get('role')
    if role == 'admin':
        sender_role = 'admin'
    elif order.user_id == session.get('user_id'):
        sender_role = 'buyer'
    else:
        return jsonify({'error': 'Forbidden'}), 403

    msg = _create_message_internal(order_id, sender_role, content, attachments)
    return jsonify(msg_to_dict(msg)), 201
