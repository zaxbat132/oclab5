import logging
import os
import socket
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from flask import Flask, jsonify, redirect, render_template_string, request, url_for
from waitress import serve

APP_VERSION = "2.0"
APP_NAME = os.getenv("APP_NAME", "My Notes")
DATA_DIR = Path(os.getenv("DATA_DIR", "/app/data"))
DB_PATH = DATA_DIR / "notes.db"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger("notes")
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024

PAGE = """<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{{ name }}</title>
  <style>
    body { font: 16px system-ui, sans-serif; max-width: 720px;
           margin: 40px auto; padding: 0 16px; background: #f5f7fa; }
    main { background: white; padding: 24px; border-radius: 12px; }
    input { padding: 10px; width: min(65%, 400px); }
    button { padding: 8px 12px; cursor: pointer; }
    li { margin: 12px 0; overflow-wrap: anywhere; }
    li form { display: inline; margin-left: 12px; }
    footer { border-top: 1px solid #ddd; margin-top: 24px;
             padding-top: 12px; color: #555; font-size: 14px; }
  </style>
</head>
<body><main>
  <h1>{{ name }}</h1>
  <form method="post" action="{{ url_for('add_note') }}">
    <input name="text" placeholder="Введите заметку" required maxlength="500">
    <button type="submit">Добавить</button>
  </form>
  <ul>
  {% for note in notes %}
    <li>{{ note[1] }}
      <form method="post" action="{{ url_for('delete_note', note_id=note[0]) }}">
        <button type="submit">Удалить</button>
      </form>
    </li>
  {% else %}
    <li>Заметок пока нет.</li>
  {% endfor %}
  </ul>
  <footer>
    <div>Version: {{ version }}</div>
    <div>Hostname: {{ hostname }}</div>
    <div>Database: {{ db_path }}</div>
    <div><a href="{{ url_for('health') }}">Health check</a></div>
  </footer>
</main></body>
</html>"""


def connect():
    return sqlite3.connect(DB_PATH, timeout=5)


def init_db():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with closing(connect()) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL
            )
        """)
        db.commit()


@app.after_request
def log_request(response):
    logger.info("%s %s %s", request.method, request.path, response.status_code)
    return response


@app.get("/")
def index():
    with closing(connect()) as db:
        notes = db.execute("SELECT id, text FROM notes ORDER BY id DESC").fetchall()
    return render_template_string(
        PAGE, name=APP_NAME, version=APP_VERSION,
        hostname=socket.gethostname(), db_path=str(DB_PATH), notes=notes,
    )


@app.post("/notes")
def add_note():
    text = request.form.get("text", "").strip()
    if not text or len(text) > 500:
        return "Invalid note", 400
    with closing(connect()) as db:
        db.execute("INSERT INTO notes (text) VALUES (?)", (text,))
        db.commit()
    return redirect(url_for("index"), code=303)


@app.post("/notes/<int:note_id>/delete")
def delete_note(note_id):
    with closing(connect()) as db:
        db.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        db.commit()
    return redirect(url_for("index"), code=303)


@app.get("/health")
def health():
    try:
        with closing(connect()) as db:
            db.execute("SELECT COUNT(*) FROM notes").fetchone()
    except sqlite3.Error:
        logger.exception("Database health check failed")
        return jsonify(status="error", version=APP_VERSION), 503
    return jsonify(
        status="ok", version=APP_VERSION, hostname=socket.gethostname()
    )


if __name__ == "__main__":
    init_db()
    logger.info("Starting %s v%s; database=%s", APP_NAME, APP_VERSION, DB_PATH)
    serve(app, host="0.0.0.0", port=8000, threads=4)
