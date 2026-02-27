"""Store config (offline mode, etc.) - persisted to JSON file."""
import json
from pathlib import Path

from flask import Blueprint, request, jsonify
from .auth import require_admin

store_config_bp = Blueprint('store_config', __name__)

CONFIG_FILE = Path(__file__).resolve().parent.parent / 'store_config.json'

def _load_config():
    try:
        if CONFIG_FILE.exists():
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception:
        pass
    return {'offline': False}

def _save_config(data):
    try:
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass

@store_config_bp.route('/status', methods=['GET'])
def get_status():
    """Public - check if store is offline."""
    cfg = _load_config()
    return jsonify({'offline': bool(cfg.get('offline', False))})

@store_config_bp.route('/status', methods=['PUT'])
@require_admin
def set_status():
    """Admin only - set store offline/online."""
    data = request.get_json() or {}
    cfg = _load_config()
    if 'offline' in data:
        cfg['offline'] = bool(data['offline'])
        _save_config(cfg)
    return jsonify({'offline': cfg['offline']})
