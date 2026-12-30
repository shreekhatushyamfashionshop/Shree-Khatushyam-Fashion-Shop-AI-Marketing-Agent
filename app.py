
import os
import re
import hmac
import sqlite3
import csv
import io

from datetime import datetime, timezone
from pathlib import Path
from functools import wraps

from flask import Flask, request, jsonify
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from dotenv import load_dotenv

BASE = Path(__file__).resolve().parent
load_dotenv(BASE / ".env")

DB = Path(os.getenv("DATABASE_PATH", str(BASE / "skf.db")))

app = Flask(__name__)

SECRET = os.getenv("APP_SECRET_KEY", "change-this-before-deploying")
serializer = URLSafeTimedSerializer(SECRET, salt="skf-admin-session")

CATEGORIES = [
    "Mens Wear",
    "Kids Wear",
    "Girls Wear",
    "Sarees",
    "All Categories"
]


def now():
    return datetime.now(timezone.utc).isoformat()


def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    with db() as c:
        c.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT NOT NULL UNIQUE,
            category TEXT NOT NULL,
            consent_status TEXT NOT NULL DEFAULT 'not_required',
            consent_at TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """)
        c.execute("""
        CREATE INDEX IF NOT EXISTS idx_customers_category
        ON customers(category)
        """)


init_db()


def json_error(message, code=400):
    return jsonify({"error": message}), code


def auth(f):
    @wraps(f)
    def inner(*args, **kwargs):
        raw = request.headers.get("Authorization", "")

        if not raw.startswith("Bearer "):
            return json_error("Login required.", 401)

        try:
            data = serializer.loads(raw[7:], max_age=8 * 60 * 60)
        except (BadSignature, SignatureExpired):
            return json_error("Session expired. Please login again.", 401)

        if data.get("role") != "admin":
            return json_error("Unauthorized.", 401)

        return f(*args, **kwargs)

    return inner


@app.after_request
def cors(resp):
    origins = [
        x.strip()
        for x in os.getenv("CORS_ORIGINS", "").split(",")
        if x.strip()
    ]

    origin = request.headers.get("Origin")

    if origin and (origin in origins or "*" in origins):
        resp.headers["Access-Control-Allow-Origin"] = origin
        resp.headers["Vary"] = "Origin"
        resp.headers["Access-Control-Allow-Headers"] = "Authorization,Content-Type"
        resp.headers["Access-Control-Allow-Methods"] = "GET,POST,OPTIONS"
        resp.headers["Access-Control-Max-Age"] = "600"

    return resp


@app.route("/api/<path:p>", methods=["OPTIONS"])
def options(p):
    return "", 204


@app.get("/health")
def health():
    return jsonify({
        "ok": True,
        "service": "SKF Customer Database"
    })


@app.post("/api/login")
def login():
    password = (request.get_json(silent=True) or {}).get("password", "")
    expected = os.getenv("ADMIN_PASSWORD", "")

    if not expected or not hmac.compare_digest(str(password), expected):
        return json_error("Invalid admin password.", 401)

    token = serializer.dumps({
        "role": "admin",
        "issued": now()
    })

    return jsonify({
        "token": token,
        "expires_in_seconds": 28800
    })


def normalize_phone(raw):
    digits = re.sub(r"\D", "", str(raw or ""))

    if len(digits) == 10:
        digits = "91" + digits
    elif len(digits) == 11 and digits.startswith("0"):
        digits = "91" + digits[1:]
    elif len(digits) == 12 and digits.startswith("91"):
        pass
    else:
        raise ValueError("भारत का valid 10-digit mobile number दर्ज करें।")

    return "+" + digits


@app.post("/api/customers")
@auth
def add_customer():
    data = request.get_json(silent=True) or {}

    name = str(data.get("name", "")).strip()
    category = data.get("category")

    if not name:
        return json_error("ग्राहक का नाम जरूरी है।")

    if len(name) > 60:
        return json_error("नाम 60 characters से छोटा होना चाहिए।")

    if category not in CATEGORIES:
        return json_error("Valid category चुनें।")

    try:
        phone = normalize_phone(data.get("phone"))
    except ValueError as error:
        return json_error(str(error))

    stamp = now()

    try:
        with db() as c:
            c.execute("""
                INSERT INTO customers
                (name, phone, category, consent_status, created_at, updated_at)
                VALUES (?, ?, ?, 'not_required', ?, ?)
            """, (name, phone, category, stamp, stamp))

    except sqlite3.IntegrityError:
        return json_error("यह मोबाइल नंबर पहले से database में है।", 409)

    return jsonify({
        "ok": True,
        "message": "ग्राहक सफलतापूर्वक सेव हो गया।"
    })


@app.get("/api/customers")
@auth
def customers():
    category = request.args.get("category", "").strip()

    with db() as c:
        if category in CATEGORIES[:4]:
            rows = c.execute("""
                SELECT id, name, phone, category, created_at
                FROM customers
                WHERE category = ? OR category = 'All Categories'
                ORDER BY id DESC
            """, (category,)).fetchall()

        elif category == "All Categories":
            rows = c.execute("""
                SELECT id, name, phone, category, created_at
                FROM customers
                ORDER BY id DESC
            """).fetchall()

        else:
            rows = c.execute("""
                SELECT id, name, phone, category, created_at
                FROM customers
                ORDER BY id DESC
            """).fetchall()

    result = []

    for row in rows:
        result.append({
            "id": row["id"],
            "name": row["name"],
            "phone_masked": row["phone"][:4] + "******" + row["phone"][-2:],
            "category": row["category"],
            "created_at": row["created_at"]
        })

    return jsonify({"customers": result})


@app.get("/api/customers/export")
@auth
def export_customers():
    category = request.args.get("category", "").strip()

    out = io.StringIO()
    writer = csv.writer(out)

    writer.writerow([
        "Name",
        "Phone",
        "Category",
        "Created At"
    ])

    with db() as c:
        if category in CATEGORIES[:4]:
            rows = c.execute("""
                SELECT name, phone, category, created_at
                FROM customers
                WHERE category = ? OR category = 'All Categories'
                ORDER BY id
            """, (category,)).fetchall()

        else:
            rows = c.execute("""
                SELECT name, phone, category, created_at
                FROM customers
                ORDER BY id
            """).fetchall()

    for row in rows:
        writer.writerow(list(row))

    return jsonify({
        "csv": "\ufeff" + out.getvalue()
    })


@app.get("/api/stats")
@auth
def stats():
    with db() as c:
        total = c.execute(
            "SELECT COUNT(*) FROM customers"
        ).fetchone()[0]

        counts = {}

        for category in CATEGORIES:
            if category == "All Categories":
                count = total
            else:
                count = c.execute("""
                    SELECT COUNT(*) FROM customers
                    WHERE category = ? OR category = 'All Categories'
                """, (category,)).fetchone()[0]

            counts[category] = count

    return jsonify({
        "total_customers": total,
        "category_counts": counts
    })


@app.errorhandler(413)
def too_large(error):
    return json_error("Request too large.", 413)


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5000")),
        debug=False
    )
