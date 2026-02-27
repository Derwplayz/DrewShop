import os
import time

from dotenv import load_dotenv
load_dotenv()

from flask import Flask
from flask_cors import CORS

from config import Config
from extensions import db, socketio

app = Flask(__name__, static_folder='static', static_url_path='/static')
app.config.from_object(Config)

# Ensure upload folders exist
for folder in [Config.UPLOAD_FOLDER, Config.ITEM_IMAGES_FOLDER, Config.GAME_ICONS_FOLDER, Config.VOUCH_SCREENSHOTS_FOLDER, Config.CHAT_ORDERS_FOLDER, Config.USER_AVATARS_FOLDER]:
    folder.mkdir(parents=True, exist_ok=True)

db.init_app(app)
CORS(app, origins=['*', 'http://localhost:5000', 'http://127.0.0.1:5000', Config.FRONTEND_URL], supports_credentials=True, allow_headers=['Content-Type'])
socketio.init_app(app, cors_allowed_origins='*')

# Import models after db is created
from models import Game, Item, User, Order, Message, Vouch, GiftCode, Category, PlisioInvoice

# Import routes
from routes.auth import auth_bp
from routes.games import games_bp
from routes.items import items_bp
from routes.orders import orders_bp
from routes.messages import messages_bp
from routes.vouches import vouches_bp
from routes.stripe_webhook import stripe_bp
from routes.stats import stats_bp
from routes.balance import balance_bp
from routes.giftcodes import giftcodes_bp
from routes.categories import categories_bp
from routes.leaderboard import leaderboard_bp
from routes.plisio import plisio_bp
from routes.store_config import store_config_bp
app.register_blueprint(auth_bp, url_prefix='/api/auth')
app.register_blueprint(games_bp, url_prefix='/api/games')
app.register_blueprint(items_bp, url_prefix='/api/items')
app.register_blueprint(orders_bp, url_prefix='/api/orders')
app.register_blueprint(messages_bp, url_prefix='/api/messages')
app.register_blueprint(vouches_bp, url_prefix='/api/vouches')
app.register_blueprint(stripe_bp, url_prefix='/api/stripe')
app.register_blueprint(balance_bp, url_prefix='/api/balance')
app.register_blueprint(giftcodes_bp, url_prefix='/api/giftcodes')
app.register_blueprint(categories_bp, url_prefix='/api/categories')
app.register_blueprint(leaderboard_bp, url_prefix='/api/leaderboard')
app.register_blueprint(plisio_bp, url_prefix='/api/plisio')
app.register_blueprint(store_config_bp, url_prefix='/api/store')
app.register_blueprint(stats_bp, url_prefix='/api/stats')

# Serve static HTML files
@app.route('/')
def index():
    return app.send_static_file('pages/store.html')

@app.route('/store.html')
def store():
    return app.send_static_file('pages/store.html')

@app.route('/admin.html')
def admin():
    return app.send_static_file('pages/admin.html')

@app.route('/vouches.html')
def vouches():
    return app.send_static_file('pages/vouches.html')

@app.route('/orders.html')
def orders():
    return app.send_static_file('pages/orders.html')

@app.route('/settings.html')
def settings():
    return app.send_static_file('pages/settings.html')

@app.route('/leaderboard.html')
def leaderboard():
    return app.send_static_file('pages/leaderboard.html')

# Serve uploaded files
@app.route('/uploads/<path:filename>')
def serve_upload(filename):
    from flask import send_from_directory
    return send_from_directory(Config.UPLOAD_FOLDER, filename)

# Active store visitors (in-memory set of session IDs)
store_visitors = set()

def _broadcast_visitor_count():
    socketio.emit('visitor_count', {'count': len(store_visitors)}, room='store')

@socketio.on('join_store')
def on_join_store():
    from flask import request
    from flask_socketio import join_room
    store_visitors.add(request.sid)
    join_room('store')
    _broadcast_visitor_count()

@socketio.on('disconnect')
def on_disconnect():
    from flask import request
    store_visitors.discard(request.sid)
    _broadcast_visitor_count()

# SocketIO: join order room for real-time chat
@socketio.on('join_order')
def on_join_order(data):
    from flask_socketio import join_room
    order_id = data.get('order_id')
    if order_id:
        join_room(f'order_{order_id}')

def cleanup_old_chat_files():
    """Delete chat order files older than 1 week."""
    try:
        chat_dir = Config.CHAT_ORDERS_FOLDER
        if not chat_dir.exists():
            return
        week_ago = time.time() - (7 * 24 * 3600)
        for order_path in chat_dir.iterdir():
            if order_path.is_dir():
                for f in order_path.iterdir():
                    if f.is_file() and f.stat().st_mtime < week_ago:
                        try:
                            f.unlink()
                        except OSError:
                            pass
                if order_path.is_dir() and not any(order_path.iterdir()):
                    try:
                        order_path.rmdir()
                    except OSError:
                        pass
    except Exception:
        pass

# Create tables and load products from JSON
with app.app_context():
    db.create_all()
    
    # Migration: add balance column to users if missing
    try:
        db.session.execute(db.text('ALTER TABLE users ADD COLUMN balance NUMERIC(10,2) DEFAULT 0'))
        db.session.commit()
    except Exception:
        db.session.rollback()
    
    # Migration: add attachments column to messages if missing
    try:
        db.session.execute(db.text('ALTER TABLE messages ADD COLUMN attachments TEXT'))
        db.session.commit()
    except Exception:
        db.session.rollback()
    
    # Migration: add profile_picture_url to users if missing
    try:
        from sqlalchemy import inspect
        insp = inspect(db.engine)
        if 'profile_picture_url' not in [c['name'] for c in insp.get_columns('users')]:
            db.session.execute(db.text('ALTER TABLE users ADD COLUMN profile_picture_url VARCHAR(500)'))
            db.session.commit()
    except Exception:
        db.session.rollback()

    # Migration: add plisio_txn_id to orders if missing
    try:
        from sqlalchemy import inspect
        insp = inspect(db.engine)
        if 'orders' in insp.get_table_names() and 'plisio_txn_id' not in [c['name'] for c in insp.get_columns('orders')]:
            db.session.execute(db.text('ALTER TABLE orders ADD COLUMN plisio_txn_id VARCHAR(100)'))
            db.session.commit()
    except Exception:
        db.session.rollback()

    # Migration: add icon_url to games if missing
    try:
        from sqlalchemy import inspect
        insp = inspect(db.engine)
        if 'games' in insp.get_table_names() and 'icon_url' not in [c['name'] for c in insp.get_columns('games')]:
            db.session.execute(db.text('ALTER TABLE games ADD COLUMN icon_url VARCHAR(500)'))
            db.session.commit()
    except Exception:
        db.session.rollback()
    
    # Create default admin if none exists (required for admin panel access)
    admin_user = User.query.filter_by(role='admin').first()
    if not admin_user:
        from werkzeug.security import generate_password_hash
        admin = User(
            email='admin@drewshop.com',
            username='admin',
            password_hash=generate_password_hash('admin123'),
            role='admin'
        )
        db.session.add(admin)
        db.session.commit()
    
    # Seed default categories when none exist
    if Category.query.count() == 0:
        defaults = [
            ('Skins / Cosmetics', 'All Games'),
            ('Titles & Badges', 'All Games'),
            ('Bundles', 'All Games'),
            ('Game Passes', 'Steal a Brainrot'),
            ('VIP / Ranks', 'Donut SMP'),
            ('Limited / Seasonal', 'All Games'),
        ]
        for name, game in defaults:
            db.session.add(Category(name=name, game=game))
        db.session.commit()

    # Load games and items from products.json when DB is empty
    if Game.query.count() == 0 and Item.query.count() == 0:
        import json
        from decimal import Decimal
        from pathlib import Path
        products_path = Path(__file__).parent / 'products.json'
        if products_path.exists():
            with open(products_path, encoding='utf-8') as f:
                data = json.load(f)
            games_by_name = {}
            for g in data.get('games', []):
                game = Game(name=g['name'], accent_color=g.get('accent_color', '#1d4ed8'))
                db.session.add(game)
                db.session.flush()
                games_by_name[g['name']] = game.id
            for i in data.get('items', []):
                gid = games_by_name.get(i.get('game', ''))
                if gid:
                    db.session.add(Item(
                        game_id=gid,
                        name=i['name'],
                        category=i.get('category', 'Skins / Cosmetics'),
                        rarity=i.get('rarity', 'Common'),
                        price=Decimal(str(i['price'])),
                        original_price=Decimal(str(i['original_price'])) if i.get('original_price') else None,
                        stock=i.get('stock'),
                        limited=i.get('limited', False),
                        description=i.get('description', ''),
                    ))
            db.session.commit()

def run_cleanup_loop():
    import threading
    def _loop():
        while True:
            time.sleep(24 * 3600)  # every 24 hours
            with app.app_context():
                cleanup_old_chat_files()
    t = threading.Thread(target=_loop, daemon=True)
    t.start()

if __name__ == '__main__':
    cleanup_old_chat_files()
    run_cleanup_loop()
    socketio.run(app, debug=True, port=5000)
