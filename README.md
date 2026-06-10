# Kudos System — Datacom Internal Portal

A web app that lets employees give kudos to colleagues, with a public feed and admin moderation.

## Setup & Run

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the app (database is created automatically)
python app.py

# 3. Open in browser
# http://localhost:5000
```

## Demo Accounts

| Username | Password | Role |
|---|---|---|
| alice | password123 | User |
| bob | password123 | User |
| carol | password123 | User |
| admin | admin123 | Admin |

## Run Tests

```bash
pip install pytest
python -m pytest test_app.py -v
```

## Project Structure

```
kudos-system/
├── app.py              # Flask backend — all API endpoints
├── requirements.txt    # Python dependencies
├── SPECIFICATION.md    # Full feature specification
├── test_app.py         # Unit tests
├── .gitignore
└── static/
    ├── index.html      # Main app (login + feed + form)
    └── admin.html      # Admin moderation dashboard
```

## Features

- Login / logout with session auth
- Give kudos to a colleague with a message (max 500 chars)
- Public feed with pagination
- Duplicate submission protection (60-second window)
- Admin panel: hide/unhide/delete kudos with moderation reason
