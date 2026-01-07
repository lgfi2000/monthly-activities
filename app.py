from flask import Flask, render_template, request, jsonify
import sqlite3
from pathlib import Path
from datetime import datetime
import csv
import os

app = Flask(__name__)

# ----------------------------
# Config: persistent data dir
# ----------------------------
# Locally: defaults to your project folder
# On Railway: set DATA_DIR=/data (mounted volume)
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DATA_DIR", str(BASE_DIR)))

DB_PATH = DATA_DIR / "bingo.db"
EXPORT_DIR = DATA_DIR / "exports"
EXPORT_DIR.mkdir(parents=True, exist_ok=True)

# ----------------------------
# Your 12 activities (4x3)
# ----------------------------
ACTIVITIES = [
    "Lunch date w/ a friend",
    "Go out in nature",
    "24 hours w/ no social media",
    "Intentional rest day",
    "Make a new recipe",
    "Go to the movies",
    "Volunteer or do service",
    "Clean and reset",
    "Wake up for sunrise",
    "No spend day",
    "Solo date night",
    "Beach for sunset",
]

# ----------------------------
# Helpers
# ----------------------------
def get_month_key(dt=None) -> str:
    dt = dt or datetime.now()
    return dt.strftime("%Y-%m")  # e.g., "2026-01"

def db_connect():
    # Ensure the data directory exists before connecting
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db_connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS activity_state (
                month TEXT NOT NULL,
                idx INTEGER NOT NULL,
                done INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (month, idx)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS meta (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)

def get_meta(key: str):
    with db_connect() as conn:
        row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else None

def set_meta(key: str, value: str):
    with db_connect() as conn:
        conn.execute(
            "INSERT INTO meta(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )

def get_month_state(month: str) -> list[int]:
    state = [0] * len(ACTIVITIES)
    with db_connect() as conn:
        rows = conn.execute(
            "SELECT idx, done FROM activity_state WHERE month = ?",
            (month,),
        ).fetchall()
        for r in rows:
            if 0 <= r["idx"] < len(state):
                state[r["idx"]] = int(r["done"])
    return state

def set_done(month: str, idx: int, done: int):
    with db_connect() as conn:
        conn.execute(
            "INSERT INTO activity_state(month, idx, done) VALUES(?, ?, ?) "
            "ON CONFLICT(month, idx) DO UPDATE SET done=excluded.done",
            (month, idx, int(done)),
        )

def export_month_to_csv(month: str) -> Path:
    state = get_month_state(month)
    filename = f"bingo_{month}.csv"
    filepath = EXPORT_DIR / filename

    with filepath.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["month", "index", "activity", "completed"])
        for i, activity in enumerate(ACTIVITIES):
            writer.writerow([month, i, activity, "yes" if state[i] else "no"])

    return filepath

def maybe_rollover_month():
    """
    If we've moved to a new month since last time the app was opened,
    export the previous month once and update meta.
    """
    current_month = get_month_key()
    last_seen = get_meta("last_seen_month")

    if last_seen is None:
        set_meta("last_seen_month", current_month)
        return

    if last_seen != current_month:
        # Export the previous month's data
        export_month_to_csv(last_seen)
        set_meta("last_seen_month", current_month)

# ----------------------------
# Routes
# ----------------------------
@app.route("/")
def home():
    init_db()
    maybe_rollover_month()
    return render_template("index.html", activities=ACTIVITIES)

@app.route("/api/state", methods=["GET"])
def api_state():
    init_db()
    maybe_rollover_month()
    month = get_month_key()
    state = get_month_state(month)
    return jsonify({"month": month, "state": state})

@app.route("/api/toggle", methods=["POST"])
def api_toggle():
    init_db()
    maybe_rollover_month()

    data = request.get_json(force=True)
    idx = int(data.get("idx"))
    done = int(bool(data.get("done")))

    if idx < 0 or idx >= len(ACTIVITIES):
        return jsonify({"error": "Index out of range"}), 400

    month = get_month_key()
    set_done(month, idx, done)
    return jsonify({"ok": True, "month": month, "idx": idx, "done": done})

if __name__ == "__main__":
    app.run(debug=True)
