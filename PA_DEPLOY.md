# Deploying DrewShop on PythonAnywhere

DrewShop uses Flask-SocketIO for real-time chat. PythonAnywhere supports this via their **async website** setup (beta). Follow these steps.

See `PROJECT_STRUCTURE.md` for the folder layout.

## 1. Upload Your Code

- Push your project to GitHub (or upload via Files page)
- In a PythonAnywhere Bash console:
  ```bash
  cd ~
  git clone https://github.com/YOUR_USERNAME/YOUR_REPO.git drewshop
  cd drewshop
  ```

## 2. Create Virtual Environment

```bash
mkvirtualenv drewshop --python=python3.10
pip install -r ~/drewshop/requirements.txt
```

## 3. Set Environment Variables

In the PythonAnywhere **Web** tab → your site → **Environment variables**, add:

| Variable | Value |
|----------|-------|
| `SECRET_KEY` | A long random string (generate one for production) |
| `FRONTEND_URL` | `https://YOURUSERNAME.pythonanywhere.com` |
| `STRIPE_SECRET_KEY` | Your Stripe secret key |
| `STRIPE_WEBHOOK_SECRET` | Your Stripe webhook signing secret |
| `PLISIO_API_KEY` | Your Plisio API key (if using crypto) |

Or put them in a `.env` file in your project root (PythonAnywhere can read it).

## 4. Deploy as Async Site (Flask-SocketIO)

PythonAnywhere uses the `pa` CLI for Flask-SocketIO sites. First install it:

```bash
pip install --upgrade pythonanywhere
```

Create your API token: **Account** → **API token** → generate.

Then create the async website (replace `YOURUSERNAME` and paths as needed):

```bash
pa website create --domain YOURUSERNAME.pythonanywhere.com --command '/home/YOURUSERNAME/.virtualenvs/drewshop/bin/gunicorn --worker-class eventlet -w 1 --chdir /home/YOURUSERNAME/drewshop --bind unix:${DOMAIN_SOCKET} app:app'
```

If your project lives elsewhere, change `/home/YOURUSERNAME/drewshop` to your project path.

## 5. Reload After Changes

```bash
pa website reload --domain YOURUSERNAME.pythonanywhere.com
```

## 6. Stripe Webhooks

When using Stripe, set your webhook URL to:

```
https://YOURUSERNAME.pythonanywhere.com/api/stripe/webhook
```

## 7. Plisio Callback

In Plisio dashboard, set callback URL to:

```
https://YOURUSERNAME.pythonanywhere.com/api/plisio/webhook?json=true
```

## Notes

- **Static files**: DrewShop serves static files (HTML, CSS, uploads) through Flask routes, so no extra static file mapping is needed.
- **Database**: SQLite (`vaultdrop.db`) is created in your project folder. The home directory is writable.
- **Async beta**: Flask-SocketIO on PythonAnywhere is experimental. For support, use "Send feedback" from your account page.
