# DrewShop — Official Game Drops. Real Value.

A full-stack digital store platform with Python Flask backend and vanilla HTML/CSS/JS frontend.

## Quick Start

1. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Run the server**
   ```bash
   python app.py
   ```

3. **Open in browser**
   - Store: http://localhost:5000/
   - Admin: http://localhost:5000/admin.html (login: admin@drewshop.com / admin123)
   - Vouches: http://localhost:5000/vouches.html
   - Orders: http://localhost:5000/orders.html

## Products (products.json)

Games and items are defined in `products.json`. Edit this file to add products:

```json
{
  "games": [
    { "name": "My Game", "accent_color": "#1d4ed8" }
  ],
  "items": [
    {
      "game": "My Game",
      "name": "Item Name",
      "category": "Bundles",
      "rarity": "Legendary",
      "price": 14.99,
      "original_price": 24.99,
      "stock": 3,
      "limited": true,
      "description": "Item description"
    }
  ]
}
```

Products load from JSON when the database is empty. To reload from JSON, delete `vaultdrop.db` and restart the app.

## Features

- **Store** — Browse items by game, add to cart, checkout (Stripe)
- **Auth** — Buyer signup/login; admin role for dashboard
- **Games Manager** — Create games with name + accent color
- **Listings** — CRUD items with images, categories, rarity
- **Orders** — View orders, chat with admin, mark delivered
- **Vouches** — Public vouches page; admin posts screenshots
- **Chat** — Real-time order chat (Flask-SocketIO)

## Stripe (optional)

1. Get keys from https://dashboard.stripe.com
2. Set env vars:
   ```
   STRIPE_SECRET_KEY=sk_...
   STRIPE_WEBHOOK_SECRET=whsec_...  # for webhook
   ```
3. Webhook URL: `https://your-domain.com/api/stripe/webhook`

## Deploy on PythonAnywhere

See `PA_DEPLOY.md` for step-by-step instructions. Project structure is in `PROJECT_STRUCTURE.md`.

## Default Admin

- Email: `admin@drewshop.com`
- Password: `admin123`

Change this in production!
