import sqlite3
import logging
import os

log = logging.getLogger("db")


def init_db(db_path: str):
    """Create tables if they do not exist."""
    os.makedirs(os.path.dirname(db_path) if os.path.dirname(db_path) else ".", exist_ok=True)
    con = _connect(db_path)
    cur = con.cursor()

    cur.executescript("""
        CREATE TABLE IF NOT EXISTS conversions (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id     INTEGER NOT NULL,
            msg_id      INTEGER NOT NULL,
            file_id     TEXT    NOT NULL,
            file_name   TEXT,
            status      TEXT    DEFAULT 'pending',
            created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
            finished_at DATETIME
        );

        CREATE TABLE IF NOT EXISTS users (
            chat_id     INTEGER PRIMARY KEY,
            username    TEXT,
            first_name  TEXT,
            first_seen  DATETIME DEFAULT CURRENT_TIMESTAMP,
            last_seen   DATETIME DEFAULT CURRENT_TIMESTAMP,
            total_conversions INTEGER DEFAULT 0
        );

        CREATE INDEX IF NOT EXISTS idx_conv_chat ON conversions(chat_id);
    """)
    con.commit()
    con.close()
    log.info("Database ready at %s", db_path)


def _connect(db_path: str) -> sqlite3.Connection:
    return sqlite3.connect(db_path, check_same_thread=False)


# ---------------------------------------------------------------------------
# User helpers
# ---------------------------------------------------------------------------

def upsert_user(db_path: str, chat_id: int, username: str = None, first_name: str = None):
    con = _connect(db_path)
    con.execute("""
        INSERT INTO users (chat_id, username, first_name)
        VALUES (?, ?, ?)
        ON CONFLICT(chat_id) DO UPDATE SET
            username   = excluded.username,
            first_name = excluded.first_name,
            last_seen  = CURRENT_TIMESTAMP
    """, (chat_id, username, first_name))
    con.commit()
    con.close()


def increment_conversions(db_path: str, chat_id: int):
    con = _connect(db_path)
    con.execute("""
        UPDATE users SET total_conversions = total_conversions + 1
        WHERE chat_id = ?
    """, (chat_id,))
    con.commit()
    con.close()


# ---------------------------------------------------------------------------
# Conversion log helpers
# ---------------------------------------------------------------------------

def log_conversion(db_path: str, chat_id: int, msg_id: int, file_id: str,
                   file_name: str = None) -> int:
    con = _connect(db_path)
    cur = con.execute("""
        INSERT INTO conversions (chat_id, msg_id, file_id, file_name)
        VALUES (?, ?, ?, ?)
    """, (chat_id, msg_id, file_id, file_name))
    row_id = cur.lastrowid
    con.commit()
    con.close()
    return row_id


def finish_conversion(db_path: str, row_id: int, status: str = "done"):
    con = _connect(db_path)
    con.execute("""
        UPDATE conversions
        SET status = ?, finished_at = CURRENT_TIMESTAMP
        WHERE id = ?
    """, (status, row_id))
    con.commit()
    con.close()


def get_user_stats(db_path: str, chat_id: int) -> dict:
    con = _connect(db_path)
    row = con.execute(
        "SELECT total_conversions, first_seen FROM users WHERE chat_id = ?",
        (chat_id,)
    ).fetchone()
    con.close()
    if row:
        return {"total": row[0], "since": row[1]}
    return {"total": 0, "since": None}
