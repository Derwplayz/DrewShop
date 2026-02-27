from datetime import datetime
from extensions import db
import uuid

def gen_uuid():
    return str(uuid.uuid4())

class Game(db.Model):
    __tablename__ = 'games'
    id = db.Column(db.String(36), primary_key=True, default=gen_uuid)
    name = db.Column(db.String(120), nullable=False)
    accent_color = db.Column(db.String(20), default='#1d4ed8')
    icon_url = db.Column(db.String(500), nullable=True)
    visible = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    items = db.relationship('Item', backref='game', lazy='dynamic')

class Item(db.Model):
    __tablename__ = 'items'
    id = db.Column(db.String(36), primary_key=True, default=gen_uuid)
    game_id = db.Column(db.String(36), db.ForeignKey('games.id'), nullable=False)
    name = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(100), nullable=False)
    rarity = db.Column(db.String(50), default='Common')
    price = db.Column(db.Numeric(10, 2), nullable=False)
    original_price = db.Column(db.Numeric(10, 2), nullable=True)
    stock = db.Column(db.Integer, nullable=True)  # null = unlimited
    image_url = db.Column(db.String(500), nullable=True)
    description = db.Column(db.Text, nullable=True)
    limited = db.Column(db.Boolean, default=False)
    status = db.Column(db.String(20), default='active')  # active, draft
    visible = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    orders = db.relationship('Order', backref='item', lazy='dynamic')

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.String(36), primary_key=True, default=gen_uuid)
    email = db.Column(db.String(255), unique=True, nullable=False)
    username = db.Column(db.String(100), nullable=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default='buyer')  # buyer, admin
    balance = db.Column(db.Numeric(10, 2), default=0)  # wallet balance for purchases
    profile_picture_url = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    orders = db.relationship('Order', backref='user', lazy='dynamic')

class PlisioInvoice(db.Model):
    __tablename__ = 'plisio_invoices'
    id = db.Column(db.String(36), primary_key=True, default=gen_uuid)
    order_number = db.Column(db.String(64), unique=True, nullable=False, index=True)
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    item_ids = db.Column(db.Text, nullable=True)  # JSON array for cart; null for balance_topup
    source_amount = db.Column(db.Numeric(10, 2), nullable=False)
    invoice_type = db.Column(db.String(20), default='cart')  # cart, balance_topup
    plisio_txn_id = db.Column(db.String(100), nullable=True)
    status = db.Column(db.String(30), default='pending')  # pending, completed, expired, cancelled
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Order(db.Model):
    __tablename__ = 'orders'
    id = db.Column(db.String(36), primary_key=True, default=gen_uuid)
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    item_id = db.Column(db.String(36), db.ForeignKey('items.id'), nullable=False)
    stripe_session_id = db.Column(db.String(255), nullable=True)
    plisio_txn_id = db.Column(db.String(100), nullable=True)
    amount_paid = db.Column(db.Numeric(10, 2), nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending, cancel_requested, delivered, cancelled, failed
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    messages = db.relationship('Message', backref='order', lazy='dynamic', order_by='Message.created_at')

class Message(db.Model):
    __tablename__ = 'messages'
    id = db.Column(db.String(36), primary_key=True, default=gen_uuid)
    order_id = db.Column(db.String(36), db.ForeignKey('orders.id'), nullable=False)
    sender_role = db.Column(db.String(20), nullable=False)  # buyer, admin, system
    content = db.Column(db.Text, nullable=False)
    attachments = db.Column(db.Text, nullable=True)  # JSON array: [{"url":"/uploads/...","filename":"x.jpg"}]
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Vouch(db.Model):
    __tablename__ = 'vouches'
    id = db.Column(db.String(36), primary_key=True, default=gen_uuid)
    buyer_username = db.Column(db.String(100), nullable=False)
    item_name = db.Column(db.String(200), nullable=False)
    screenshot_url = db.Column(db.String(500), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Category(db.Model):
    __tablename__ = 'categories'
    id = db.Column(db.String(36), primary_key=True, default=gen_uuid)
    name = db.Column(db.String(100), nullable=False)
    game = db.Column(db.String(120), default='All Games')  # "All Games" or game name
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class GiftCode(db.Model):
    __tablename__ = 'gift_codes'
    id = db.Column(db.String(36), primary_key=True, default=gen_uuid)
    code = db.Column(db.String(64), unique=True, nullable=False, index=True)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    used_by_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=True)
    used_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
