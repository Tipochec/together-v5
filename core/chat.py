import contextlib
import sqlite3
import threading
import os
import uuid
from datetime import datetime
from core.paths import data_path


DB_PATH = data_path("stats.db")


class ChatManager:
    def __init__(self):
        self._lock = threading.Lock()
        self._init_db()

    @contextlib.contextmanager
    def _connect(self):
        conn = sqlite3.connect(DB_PATH, timeout=10)
        try:
            yield conn
            conn.commit()
        finally:
            try:
                conn.close()
            except Exception:
                pass

    def _init_db(self):
        with self._connect() as conn:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sender TEXT NOT NULL,
                    text TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    incoming INTEGER NOT NULL,
                    is_read INTEGER NOT NULL DEFAULT 0
                )
            """)
            # Поля для "ответить на сообщение" — добавлены позже, поэтому
            # через ALTER TABLE, чтобы у людей с уже существующей базой
            # ничего не потерялось. msg_uid — не то же самое, что id: id
            # у каждого свой, локальный, автоинкрементный, и у отправителя
            # с получателем НЕ совпадает (это два независимых файла БД на
            # двух разных компьютерах) — а msg_uid генерируется один раз
            # на отправляющей стороне и едет вместе с сообщением по сети,
            # поэтому именно на него можно сослаться из reply_to_uid и
            # получить одинаковый результат что у себя, что у партнёра.
            # reply_sender/reply_text — снимок текста сообщения, на которое
            # отвечают, сделанный В МОМЕНТ ответа: даже если исходное
            # сообщение потом удалят из истории (например "очистить чат" —
            # см. clear_all), сама цитата в ответе не потеряется.
            existing_cols = {row[1] for row in
                             conn.execute("PRAGMA table_info(messages)").fetchall()}
            for col_def in [
                ("msg_uid", "TEXT"),
                ("reply_to_uid", "TEXT"),
                ("reply_sender", "TEXT"),
                ("reply_text", "TEXT"),
                ("sticker", "TEXT"),
                ("delivered", "INTEGER NOT NULL DEFAULT 1"),
            ]:
                col_name, col_type = col_def
                if col_name not in existing_cols:
                    conn.execute(f"ALTER TABLE messages ADD COLUMN {col_name} {col_type}")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_msg_uid ON messages(msg_uid)")

    def add_message(self, sender, text, incoming, msg_uid=None,
                     reply_to_uid=None, reply_sender=None, reply_text=None,
                     sticker=None, delivered=1):
        msg_uid = msg_uid or uuid.uuid4().hex
        with self._lock:
            with self._connect() as conn:
                if msg_uid:
                    cur = conn.cursor()
                    cur.execute("SELECT 1 FROM messages WHERE msg_uid = ?", (msg_uid,))
                    if cur.fetchone():
                        return None  # Уже существует — дубликат
                conn.execute("""
                    INSERT INTO messages
                    (sender, text, created_at, incoming, msg_uid,
                     reply_to_uid, reply_sender, reply_text, sticker, delivered)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    sender,
                    text,
                    datetime.now().isoformat(),
                    int(incoming),
                    msg_uid,
                    reply_to_uid,
                    reply_sender,
                    reply_text,
                    sticker,
                    int(bool(delivered)),
                ))
        return msg_uid

    def get_messages(self, limit=100):
        with self._connect() as conn:
            rows = conn.execute("""
                SELECT sender, text, created_at, incoming, msg_uid,
                       reply_to_uid, reply_sender, reply_text, sticker, delivered
                FROM messages
                ORDER BY id DESC
                LIMIT ?
            """, (limit,)).fetchall()

        rows.reverse()

        return [
            {
                "sender": r[0],
                "text": r[1],
                "time": r[2],
                "incoming": bool(r[3]),
                "msg_uid": r[4],
                "reply_to_uid": r[5],
                "reply_sender": r[6],
                "reply_text": r[7],
                "sticker": r[8],
                "delivered": bool(r[9]) if r[9] is not None else True,
                "delivery_state": int(r[9]) if r[9] is not None else 1,
            }
            for r in rows
        ]

    def mark_delivered(self, msg_uid):
        if not msg_uid:
            return False
        with self._lock:
            with self._connect() as conn:
                conn.execute("UPDATE messages SET delivered = MAX(COALESCE(delivered, 0), 1) WHERE msg_uid = ?", (msg_uid,))
        return True

    def mark_read_outgoing(self, up_to_uid=None):
        """Помечает исходящие сообщения прочитанными (delivered = 2) до up_to_uid включительно."""
        updated_uids = []
        with self._lock:
            with self._connect() as conn:
                target_id = None
                if up_to_uid:
                    row = conn.execute("SELECT id FROM messages WHERE msg_uid = ?", (up_to_uid,)).fetchone()
                    if row:
                        target_id = row[0]
                if target_id is not None:
                    rows = conn.execute(
                        "SELECT msg_uid FROM messages WHERE incoming = 0 AND COALESCE(delivered, 0) < 2 AND id <= ? AND msg_uid IS NOT NULL",
                        (target_id,),
                    ).fetchall()
                    updated_uids = [r[0] for r in rows if r[0]]
                    if updated_uids:
                        conn.execute(
                            "UPDATE messages SET delivered = 2 WHERE incoming = 0 AND COALESCE(delivered, 0) < 2 AND id <= ?",
                            (target_id,),
                        )
                else:
                    rows = conn.execute(
                        "SELECT msg_uid FROM messages WHERE incoming = 0 AND COALESCE(delivered, 0) < 2 AND msg_uid IS NOT NULL"
                    ).fetchall()
                    updated_uids = [r[0] for r in rows if r[0]]
                    if updated_uids:
                        conn.execute("UPDATE messages SET delivered = 2 WHERE incoming = 0 AND COALESCE(delivered, 0) < 2")
        return updated_uids

    def get_last_incoming_uid(self):
        with self._connect() as conn:
            row = conn.execute(
                "SELECT msg_uid FROM messages WHERE incoming = 1 AND msg_uid IS NOT NULL ORDER BY id DESC LIMIT 1"
            ).fetchone()
        return row[0] if row else None

    def get_undelivered_outgoing(self):
        with self._connect() as conn:
            rows = conn.execute("""
                SELECT sender, text, created_at, msg_uid,
                       reply_to_uid, reply_sender, reply_text, sticker
                FROM messages
                WHERE incoming = 0 AND delivered = 0 AND msg_uid IS NOT NULL
                ORDER BY id ASC
            """).fetchall()
        return [
            {
                "sender": r[0],
                "text": r[1],
                "time": r[2],
                "msg_uid": r[3],
                "reply_to_uid": r[4],
                "reply_sender": r[5],
                "reply_text": r[6],
                "sticker": r[7],
            }
            for r in rows
        ]

    def mark_all_read(self):
        with self._lock:
            with self._connect() as conn:
                conn.execute("UPDATE messages SET is_read = 1 WHERE is_read = 0")

    def clear_all(self):
        """Удаляет ВСЮ локальную историю чата. У партнёра его копия не трогается —
        у каждого своя независимая база, это осознанно (чат для мимолётных
        сообщений, а не архив переписки)."""
        with self._lock:
            with self._connect() as conn:
                conn.execute("DELETE FROM messages")
                conn.commit()

    def get_last_messages(self, limit=50):
        return self.get_messages(limit)


def is_eligible_recent_emoji(e):
    if not e or not isinstance(e, str):
        return False
    if e in ("cat", "heart", "homyak", "tyanka", "krytoi", "dayn", "shluha"):
        return False
    # Исключаем каомодзи и длинные текстовые смайлики
    for ch in "()[]{}^\\/|_~*ノツД∀▔‿˘з⌣":
        if ch in e:
            return False
    return True


def get_recent_emojis():
    try:
        from core.tracker import load_settings
        s = load_settings()
        recents = s.get("recent_emojis")
        if isinstance(recents, list) and recents:
            cleaned = [e for e in recents if is_eligible_recent_emoji(e)]
            if cleaned:
                return cleaned
    except Exception:
        pass
    return ["❤️", "✨", "🥰", "😊", "😂", "🥺", "🔥", "😘"]


def save_recent_emojis(emojis):
    try:
        from core.tracker import load_settings, save_settings_dict
        s = load_settings()
        cleaned = [e for e in emojis if is_eligible_recent_emoji(e)]
        s["recent_emojis"] = list(cleaned)[:24]
        return save_settings_dict(s)
    except Exception:
        return False
