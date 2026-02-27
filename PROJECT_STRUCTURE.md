# DrewShop Project Structure

```
drewshop/
├── app.py                 # Flask app entry point
├── config.py              # Configuration
├── models.py              # SQLAlchemy models
├── extensions.py          # db, socketio
├── requirements.txt
├── products.json           # Seed data for empty DB
├── .env.example            # Template - copy to .env
├── .gitignore
├── README.md
├── PA_DEPLOY.md            # PythonAnywhere deployment guide
├── PROJECT_STRUCTURE.md    # This file
│
├── routes/                 # API routes
│   ├── auth.py
│   ├── balance.py
│   ├── categories.py
│   ├── games.py
│   ├── giftcodes.py
│   ├── items.py
│   ├── leaderboard.py
│   ├── messages.py
│   ├── orders.py
│   ├── plisio.py
│   ├── stats.py
│   ├── stripe_webhook.py
│   └── vouches.py
│
├── static/
│   ├── js/
│   │   └── api.js
│   └── pages/              # HTML pages
│       ├── store.html
│       ├── admin.html
│       ├── orders.html
│       ├── vouches.html
│       ├── settings.html
│       └── leaderboard.html
│
├── uploads/                # Created at runtime
│   ├── item-images/
│   ├── vouch-screenshots/
│   ├── chat-orders/
│   └── user-avatars/
│
└── docs/
    └── vaultdrop-plan.html
```

## PythonAnywhere

Clone the repo, then:

```bash
cd drewshop
mkvirtualenv drewshop --python=python3.10
pip install -r requirements.txt
```

See `PA_DEPLOY.md` for the full deployment steps.
