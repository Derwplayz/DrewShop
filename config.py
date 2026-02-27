import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'vaultdrop-dev-secret-change-in-production')
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL', f'sqlite:///{BASE_DIR / "vaultdrop.db"}')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    UPLOAD_FOLDER = BASE_DIR / 'uploads'
    ITEM_IMAGES_FOLDER = UPLOAD_FOLDER / 'item-images'
    GAME_ICONS_FOLDER = UPLOAD_FOLDER / 'game-icons'
    VOUCH_SCREENSHOTS_FOLDER = UPLOAD_FOLDER / 'vouch-screenshots'
    CHAT_ORDERS_FOLDER = UPLOAD_FOLDER / 'chat-orders'
    USER_AVATARS_FOLDER = UPLOAD_FOLDER / 'user-avatars'
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5MB
    AVATAR_MAX_SIZE = 2 * 1024 * 1024  # 2MB
    CHAT_FILE_MAX_SIZE = 10 * 1024 * 1024  # 10MB per file
    
    STRIPE_SECRET_KEY = os.environ.get('STRIPE_SECRET_KEY', '')
    STRIPE_WEBHOOK_SECRET = os.environ.get('STRIPE_WEBHOOK_SECRET', '')
    PLISIO_API_KEY = os.environ.get('PLISIO_API_KEY', '')
    FRONTEND_URL = os.environ.get('FRONTEND_URL', 'http://localhost:5500')
    DISCORD_GIFTCODE_WEBHOOK = os.environ.get('DISCORD_GIFTCODE_WEBHOOK', 'https://discord.com/api/webhooks/1452548293627478138/9cHKJX9-KFQRPFEpCGlnIAlZCuc3RQG77D3TukHM2zZ0ExFYKKdWdtro4fhEp_Hbholj')
