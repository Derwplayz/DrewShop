import uuid
from flask import Blueprint, request, jsonify, session
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from sqlalchemy import func

from config import Config
from extensions import db
from models import User, Order

auth_bp = Blueprint('auth', __name__)

# Tier thresholds (total spent): Bronze, Silver, Gold, Platinum, Diamond, Benitoite
TIER_THRESHOLDS = [
    (0, 'bronze'),
    (10, 'silver'),
    (50, 'gold'),
    (150, 'platinum'),
    (250, 'diamond'),
    (500, 'benitoite'),
]

def get_user_tier(total_spent):
    tier = 'bronze'
    for thresh, name in TIER_THRESHOLDS:
        if total_spent >= thresh:
            tier = name
    return tier

def get_user_total_spent(user_id):
    total = db.session.query(func.coalesce(func.sum(Order.amount_paid), 0)).filter(
        Order.user_id == user_id, Order.status == 'delivered'
    ).scalar() or 0
    return float(total)

@auth_bp.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')
    username = data.get('username', email.split('@')[0])
    
    if not email or not password:
        return jsonify({'error': 'Email and password required'}), 400
    if len(password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters'}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({'error': 'Email already registered'}), 400
    
    user = User(
        email=email,
        username=username,
        password_hash=generate_password_hash(password),
        role='buyer'
    )
    db.session.add(user)
    db.session.commit()
    
    session['user_id'] = user.id
    session['role'] = user.role
    return jsonify({
        'user': {'id': user.id, 'email': user.email, 'username': user.username, 'role': user.role, 'balance': 0, 'profile_picture_url': None, 'tier': 'bronze', 'total_spent': 0}
    })

@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')
    
    user = User.query.filter_by(email=email).first()
    if not user or not check_password_hash(user.password_hash, password):
        return jsonify({'error': 'Invalid email or password'}), 401
    
    session['user_id'] = user.id
    session['role'] = user.role
    bal = float(user.balance or 0)
    total_spent = get_user_total_spent(user.id)
    tier = get_user_tier(total_spent)
    from routes.leaderboard import get_user_discount_percent, get_top3_user_ids
    discount_pct = get_user_discount_percent(user.id)
    leaderboard_rank = next((i+1 for i, uid in enumerate(get_top3_user_ids()) if uid == user.id), None)
    return jsonify({
        'user': {
            'id': user.id, 'email': user.email, 'username': user.username, 'role': user.role,
            'balance': bal, 'profile_picture_url': user.profile_picture_url,
            'tier': tier, 'total_spent': total_spent,
            'leaderboard_discount': discount_pct, 'leaderboard_rank': leaderboard_rank
        }
    })

@auth_bp.route('/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'ok': True})

@auth_bp.route('/me', methods=['GET'])
def me():
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'user': None})
    user = User.query.get(user_id)
    if not user:
        return jsonify({'user': None})
    bal = float(user.balance or 0)
    total_spent = get_user_total_spent(user.id)
    tier = get_user_tier(total_spent)
    from routes.leaderboard import get_user_discount_percent, get_top3_user_ids
    discount_pct = get_user_discount_percent(user.id)
    leaderboard_rank = None
    if discount_pct:
        top3 = get_top3_user_ids()
        for i, uid in enumerate(top3):
            if uid == user.id:
                leaderboard_rank = i + 1
                break
    return jsonify({
        'user': {
            'id': user.id, 'email': user.email, 'username': user.username, 'role': user.role,
            'balance': bal, 'profile_picture_url': user.profile_picture_url,
            'tier': tier, 'total_spent': total_spent,
            'leaderboard_discount': discount_pct, 'leaderboard_rank': leaderboard_rank
        }
    })

def require_auth(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('user_id'):
            return jsonify({'error': 'Login required'}), 401
        return f(*args, **kwargs)
    return decorated

@auth_bp.route('/update-profile', methods=['POST'])
@require_auth
def update_profile():
    """Update username and/or password. Usernames must be unique."""
    data = request.get_json() or {}
    user_id = session.get('user_id')
    user = User.query.get_or_404(user_id)
    
    username = (data.get('username') or '').strip()
    new_password = data.get('new_password') or ''
    current_password = data.get('current_password') or ''
    
    if username:
        if len(username) < 2:
            return jsonify({'error': 'Username must be at least 2 characters'}), 400
        user.username = username
    
    if new_password:
        if len(new_password) < 6:
            return jsonify({'error': 'New password must be at least 6 characters'}), 400
        if not current_password:
            return jsonify({'error': 'Current password required to change password'}), 400
        if not check_password_hash(user.password_hash, current_password):
            return jsonify({'error': 'Current password is incorrect'}), 401
        user.password_hash = generate_password_hash(new_password)
    
    if not username and not new_password:
        return jsonify({'error': 'Provide username and/or new_password to update'}), 400
    
    db.session.commit()
    total_spent = get_user_total_spent(user.id)
    tier = get_user_tier(total_spent)
    from routes.leaderboard import get_user_discount_percent, get_top3_user_ids
    discount_pct = get_user_discount_percent(user.id)
    leaderboard_rank = next((i+1 for i, uid in enumerate(get_top3_user_ids()) if uid == user.id), None)
    return jsonify({
        'user': {
            'id': user.id, 'email': user.email, 'username': user.username, 'role': user.role,
            'balance': float(user.balance or 0), 'profile_picture_url': user.profile_picture_url,
            'tier': tier, 'total_spent': total_spent,
            'leaderboard_discount': discount_pct, 'leaderboard_rank': leaderboard_rank
        }
    })


@auth_bp.route('/upload-avatar', methods=['POST'])
@require_auth
def upload_avatar():
    """Upload profile picture. Gold+ can use GIF."""
    user_id = session.get('user_id')
    user = User.query.get_or_404(user_id)
    total_spent = get_user_total_spent(user.id)
    tier = get_user_tier(total_spent)
    can_use_gif = tier in ('gold', 'platinum', 'diamond', 'benitoite')

    f = request.files.get('file') or request.files.get('avatar')
    if not f or not f.filename:
        return jsonify({'error': 'No file provided'}), 400

    ext = f.filename.rsplit('.', 1)[-1].lower() if '.' in f.filename else ''
    if ext == 'gif':
        if not can_use_gif:
            return jsonify({'error': 'Gold tier or higher required for GIF avatars. Spend $50+ to unlock.'}), 400
    elif ext not in ('jpg', 'jpeg', 'png', 'webp'):
        return jsonify({'error': 'Allowed: JPG, PNG, WebP' + (', GIF (Gold+)' if can_use_gif else '')}), 400

    f.seek(0, 2)
    size = f.tell()
    f.seek(0)
    if size > Config.AVATAR_MAX_SIZE:
        return jsonify({'error': 'File too large (max 2MB)'}), 400

    Config.USER_AVATARS_FOLDER.mkdir(parents=True, exist_ok=True)
    fname = f"{user_id}_{uuid.uuid4().hex[:8]}.{ext}"
    path = Config.USER_AVATARS_FOLDER / fname
    f.save(str(path))
    rel = f"user-avatars/{fname}"
    user.profile_picture_url = f"/uploads/{rel}"
    db.session.commit()

    total_spent = get_user_total_spent(user.id)
    tier = get_user_tier(total_spent)
    from routes.leaderboard import get_user_discount_percent, get_top3_user_ids
    discount_pct = get_user_discount_percent(user.id)
    leaderboard_rank = next((i+1 for i, uid in enumerate(get_top3_user_ids()) if uid == user.id), None)
    return jsonify({
        'user': {
            'id': user.id, 'email': user.email, 'username': user.username, 'role': user.role,
            'balance': float(user.balance or 0), 'profile_picture_url': user.profile_picture_url,
            'tier': tier, 'total_spent': total_spent,
            'leaderboard_discount': discount_pct, 'leaderboard_rank': leaderboard_rank
        }
    })


def require_admin(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('user_id'):
            return jsonify({'error': 'Login required'}), 401
        if session.get('role') != 'admin':
            return jsonify({'error': 'Admin access required'}), 403
        return f(*args, **kwargs)
    return decorated
