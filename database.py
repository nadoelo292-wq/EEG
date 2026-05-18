import sqlite3
from datetime import datetime
from typing import List, Dict, Optional


class Database:
    def __init__(self, db_path: str = "appointments.db"):
        self.db_path = db_path
        self._init_db()

    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS appointments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    date TEXT NOT NULL,
                    time TEXT NOT NULL,
                    time_end TEXT NOT NULL,
                    ptype TEXT NOT NULL,
                    duration INTEGER NOT NULL,
                    lang TEXT DEFAULT 'uz_latin',
                    done INTEGER DEFAULT 0,
                    cancelled INTEGER DEFAULT 0,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()

    def create_appointment(self, user_id, name, phone, date, time, ptype, duration, lang) -> int:
        from datetime import datetime, timedelta
        dt = datetime.strptime(f"{date} {time}", "%Y-%m-%d %H:%M")
        time_end = (dt + timedelta(minutes=duration)).strftime("%H:%M")

        with self._connect() as conn:
            cursor = conn.execute("""
                INSERT INTO appointments (user_id, name, phone, date, time, time_end, ptype, duration, lang)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (user_id, name, phone, date, time, time_end, ptype, duration, lang))
            conn.commit()
            return cursor.lastrowid

    def get_booked_slots(self, date: str) -> List[tuple]:
        with self._connect() as conn:
            rows = conn.execute("""
                SELECT time, time_end FROM appointments
                WHERE date = ? AND cancelled = 0
            """, (date,)).fetchall()
            return [(r["time"], r["time_end"]) for r in rows]

    def get_user_appointments(self, user_id: int) -> List[Dict]:
        today = datetime.now().strftime("%Y-%m-%d")
        with self._connect() as conn:
            rows = conn.execute("""
                SELECT id, date, time, ptype FROM appointments
                WHERE user_id = ? AND date >= ? AND cancelled = 0
                ORDER BY date, time
            """, (user_id, today)).fetchall()
            return [dict(r) for r in rows]

    def cancel_appointment(self, appt_id: int):
        with self._connect() as conn:
            conn.execute("UPDATE appointments SET cancelled = 1 WHERE id = ?", (appt_id,))
            conn.commit()

    def get_appointments_by_date(self, date: str) -> List[Dict]:
        with self._connect() as conn:
            rows = conn.execute("""
                SELECT id, time, name, phone, ptype, done FROM appointments
                WHERE date = ? AND cancelled = 0
                ORDER BY time
            """, (date,)).fetchall()
            return [dict(r) for r in rows]

    def mark_done(self, date: str, time: str):
        with self._connect() as conn:
            conn.execute("""
                UPDATE appointments SET done = 1
                WHERE date = ? AND time = ? AND cancelled = 0
            """, (date, time))
            conn.commit()
