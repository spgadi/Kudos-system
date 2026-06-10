"""
app.py — Kudos System Backend (Flask)
Implements all API endpoints defined in SPECIFICATION.md
"""

from flask import Flask, request, jsonify, session
from functools import wraps
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
import os
from datetime import datetime, timezone

app = Flask(__name__, static_folder="static", static_url_path="")
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-in-production")
DATABASE = "kudos.db"


# =============================================================================
# DATABASE HELPERS
# =============================================================================

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create tables and seed demo data."""
    with get_db() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username VARCHAR(50) UNIQUE NOT NULL,
                email VARCHAR(100) UNIQUE NOT NULL,
                password_hash VARCHAR(255) NOT NULL,
                is_admin BOOLEAN DEFAULT 0,
                is_active BOOLEAN DEFAULT 1,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS kudos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender_id INTEGER NOT NULL REFERENCES users(id),
                recipient_id INTEGER NOT NULL REFERENCES users(id),
                message TEXT NOT NULL,
                is_visible BOOLEAN DEFAULT 1,
                moderated_by INTEGER REFERENCES users(id),
                moderated_at DATETIME,
                reason_for_moderation TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );

            CREATE INDEX IF NOT EXISTS idx_kudos_created ON kudos(created_at);
            CREATE INDEX IF NOT EXISTS idx_kudos_visible ON kudos(is_visible);
        """)

        # Seed users if table is empty
        count = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if count == 0:
            users = [
                ("alice",  "alice@datacom.com",  "password123", 0),
                ("bob",    "bob@datacom.com",    "password123", 0),
                ("carol",  "carol@datacom.com",  "password123", 0),
                ("dave",   "dave@datacom.com",   "password123", 0),
                ("admin",  "admin@datacom.com",  "admin123",    1),
            ]
            for username, email, password, is_admin in users:
                pw_hash = generate_password_hash(password)
                db.execute(
                    "INSERT INTO users (username, email, password_hash, is_admin) VALUES (?,?,?,?)",
                    (username, email, pw_hash, is_admin)
                )
            db.commit()


# =============================================================================
# AUTH DECORATORS
# =============================================================================

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return jsonify({"error": "Authentication required", "code": "UNAUTHENTICATED"}), 401
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return jsonify({"error": "Authentication required", "code": "UNAUTHENTICATED"}), 401
        with get_db() as db:
            user = db.execute("SELECT is_admin FROM users WHERE id=?", (session["user_id"],)).fetchone()
        if not user or not user["is_admin"]:
            return jsonify({"error": "Admin access required", "code": "FORBIDDEN"}), 403
        return f(*args, **kwargs)
    return decorated


# =============================================================================
# AUTH ENDPOINTS
# =============================================================================

@app.route("/api/auth/login", methods=["POST"])
def login():
    data = request.get_json()
    username = (data or {}).get("username", "").strip()
    password = (data or {}).get("password", "")

    if not username or not password:
        return jsonify({"error": "Username and password required", "code": "VALIDATION_ERROR"}), 422

    with get_db() as db:
        user = db.execute(
            "SELECT * FROM users WHERE username=? AND is_active=1", (username,)
        ).fetchone()

    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Invalid credentials", "code": "INVALID_CREDENTIALS"}), 401

    session["user_id"] = user["id"]
    return jsonify({
        "id": user["id"],
        "username": user["username"],
        "is_admin": bool(user["is_admin"])
    })


@app.route("/api/auth/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    return jsonify({"message": "Logged out"})


@app.route("/api/auth/me", methods=["GET"])
@login_required
def me():
    with get_db() as db:
        user = db.execute(
            "SELECT id, username, email, is_admin FROM users WHERE id=?", (session["user_id"],)
        ).fetchone()
    return jsonify(dict(user))


# =============================================================================
# USERS ENDPOINT
# =============================================================================

@app.route("/api/users", methods=["GET"])
@login_required
def get_users():
    """Return all active users except the current user (for recipient dropdown)."""
    with get_db() as db:
        users = db.execute(
            "SELECT id, username FROM users WHERE is_active=1 AND id != ? ORDER BY username",
            (session["user_id"],)
        ).fetchall()
    return jsonify([dict(u) for u in users])


# =============================================================================
# KUDOS ENDPOINTS
# =============================================================================

@app.route("/api/kudos", methods=["GET"])
@login_required
def get_kudos_feed():
    """Return paginated public kudos feed (visible only)."""
    page = max(1, int(request.args.get("page", 1)))
    per_page = 10
    offset = (page - 1) * per_page

    with get_db() as db:
        total = db.execute("SELECT COUNT(*) FROM kudos WHERE is_visible=1").fetchone()[0]
        rows = db.execute("""
            SELECT k.id, k.message, k.created_at,
                   s.username AS sender, r.username AS recipient
            FROM kudos k
            JOIN users s ON k.sender_id = s.id
            JOIN users r ON k.recipient_id = r.id
            WHERE k.is_visible = 1
            ORDER BY k.created_at DESC
            LIMIT ? OFFSET ?
        """, (per_page, offset)).fetchall()

    return jsonify({
        "kudos": [dict(r) for r in rows],
        "total": total,
        "page": page,
        "pages": (total + per_page - 1) // per_page
    })


@app.route("/api/kudos", methods=["POST"])
@login_required
def submit_kudos():
    """Submit a new kudos. Validates input and blocks duplicate spam."""
    data = request.get_json()
    recipient_id = (data or {}).get("recipient_id")
    message = (data or {}).get("message", "").strip()
    sender_id = session["user_id"]

    # Validation
    if not recipient_id or not message:
        return jsonify({"error": "Recipient and message are required", "code": "VALIDATION_ERROR"}), 422
    if len(message) > 500:
        return jsonify({"error": "Message must be 500 characters or fewer", "code": "VALIDATION_ERROR"}), 422
    if recipient_id == sender_id:
        return jsonify({"error": "You cannot give kudos to yourself", "code": "SELF_KUDOS"}), 422

    with get_db() as db:
        # Check recipient exists
        recipient = db.execute("SELECT id FROM users WHERE id=? AND is_active=1", (recipient_id,)).fetchone()
        if not recipient:
            return jsonify({"error": "Recipient not found", "code": "NOT_FOUND"}), 404

        # Duplicate check — same sender/recipient/message within 60 seconds
        duplicate = db.execute("""
            SELECT id FROM kudos
            WHERE sender_id=? AND recipient_id=? AND message=?
            AND created_at > datetime('now', '-60 seconds')
        """, (sender_id, recipient_id, message)).fetchone()
        if duplicate:
            return jsonify({"error": "Duplicate submission. Please wait before re-submitting.", "code": "DUPLICATE"}), 429

        db.execute(
            "INSERT INTO kudos (sender_id, recipient_id, message) VALUES (?,?,?)",
            (sender_id, recipient_id, message)
        )
        db.commit()
        kudos_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]

        row = db.execute("""
            SELECT k.id, k.message, k.created_at,
                   s.username AS sender, r.username AS recipient
            FROM kudos k
            JOIN users s ON k.sender_id = s.id
            JOIN users r ON k.recipient_id = r.id
            WHERE k.id = ?
        """, (kudos_id,)).fetchone()

    return jsonify(dict(row)), 201


# =============================================================================
# ADMIN MODERATION ENDPOINTS
# =============================================================================

@app.route("/api/admin/kudos", methods=["GET"])
@admin_required
def admin_get_kudos():
    """Admin: get all kudos including hidden ones."""
    page = max(1, int(request.args.get("page", 1)))
    per_page = 20
    offset = (page - 1) * per_page

    with get_db() as db:
        total = db.execute("SELECT COUNT(*) FROM kudos").fetchone()[0]
        rows = db.execute("""
            SELECT k.id, k.message, k.is_visible, k.created_at,
                   k.reason_for_moderation, k.moderated_at,
                   s.username AS sender, r.username AS recipient,
                   m.username AS moderated_by_username
            FROM kudos k
            JOIN users s ON k.sender_id = s.id
            JOIN users r ON k.recipient_id = r.id
            LEFT JOIN users m ON k.moderated_by = m.id
            ORDER BY k.created_at DESC
            LIMIT ? OFFSET ?
        """, (per_page, offset)).fetchall()

    return jsonify({
        "kudos": [dict(r) for r in rows],
        "total": total,
        "page": page,
        "pages": (total + per_page - 1) // per_page
    })


@app.route("/api/admin/kudos/<int:kudos_id>", methods=["PATCH"])
@admin_required
def admin_toggle_kudos(kudos_id):
    """Admin: toggle visibility and record moderation reason."""
    data = request.get_json()
    is_visible = data.get("is_visible")
    reason = data.get("reason_for_moderation", "")

    if is_visible is None:
        return jsonify({"error": "is_visible field required", "code": "VALIDATION_ERROR"}), 422

    with get_db() as db:
        kudos = db.execute("SELECT id FROM kudos WHERE id=?", (kudos_id,)).fetchone()
        if not kudos:
            return jsonify({"error": "Kudos not found", "code": "NOT_FOUND"}), 404

        db.execute("""
            UPDATE kudos SET is_visible=?, moderated_by=?, moderated_at=datetime('now'), reason_for_moderation=?
            WHERE id=?
        """, (1 if is_visible else 0, session["user_id"], reason, kudos_id))
        db.commit()

    return jsonify({"message": "Updated", "id": kudos_id, "is_visible": is_visible})


@app.route("/api/admin/kudos/<int:kudos_id>", methods=["DELETE"])
@admin_required
def admin_delete_kudos(kudos_id):
    """Admin: permanently delete a kudos."""
    with get_db() as db:
        kudos = db.execute("SELECT id FROM kudos WHERE id=?", (kudos_id,)).fetchone()
        if not kudos:
            return jsonify({"error": "Kudos not found", "code": "NOT_FOUND"}), 404
        db.execute("DELETE FROM kudos WHERE id=?", (kudos_id,))
        db.commit()

    return jsonify({"message": "Deleted", "id": kudos_id})


# =============================================================================
# SERVE FRONTEND
# =============================================================================

@app.route("/")
def index():
    return app.send_static_file("index.html")


@app.route("/admin")
def admin_page():
    return app.send_static_file("admin.html")


# =============================================================================
# ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=5000)
