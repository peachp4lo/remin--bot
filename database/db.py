import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional
import config

DB_PATH = config.BASE_DIR / "database" / "study_data.db"

def get_connection() -> sqlite3.Connection:
    """Creates a database connection with sqlite3.Row for dict-like access."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def init_db() -> None:
    """Initializes tables and indexes if they do not exist."""
    with get_connection() as conn:
        cursor = conn.cursor()

        # 1. settings table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
        """)

        # 2. weekly_schedule table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS weekly_schedule (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                weekday INTEGER NOT NULL CHECK (weekday BETWEEN 0 AND 6),
                subject TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT NOT NULL,
                description TEXT,
                is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
            );
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_weekly_weekday_active 
            ON weekly_schedule (weekday, is_active);
        """)

        # 3. daily_schedule table (daily override)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS daily_schedule (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                schedule_date TEXT NOT NULL,
                subject TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT NOT NULL,
                description TEXT,
                is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
            );
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_daily_date_active 
            ON daily_schedule (schedule_date, is_active);
        """)

        # 4. sent_logs table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sent_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT NOT NULL,
                reference_id TEXT,
                scheduled_datetime TEXT NOT NULL,
                sent_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                UNIQUE(event_type, reference_id, scheduled_datetime)
            );
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_sent_logs_lookup 
            ON sent_logs (event_type, reference_id, scheduled_datetime);
        """)

        # 5. past_sessions table (Study Journal & Tag Memory)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS past_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_date TEXT NOT NULL,
                subject TEXT NOT NULL,
                description TEXT,
                tags TEXT NOT NULL,
                created_by TEXT,
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_past_sessions_date 
            ON past_sessions (session_date);
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_past_sessions_tags 
            ON past_sessions (tags);
        """)

        conn.commit()

# ==============================================================================
# SETTINGS CRUD
# ==============================================================================

def get_setting(key: str, default: Optional[str] = None) -> Optional[str]:
    """Retrieve a setting value by key."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
        row = cursor.fetchone()
        return row["value"] if row else default

def set_setting(key: str, value: str) -> None:
    """Insert or update a setting value."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO settings (key, value)
            VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value;
        """, (key, str(value)))
        conn.commit()

def get_all_settings() -> Dict[str, str]:
    """Retrieve all stored settings as a dictionary."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT key, value FROM settings")
        return {row["key"]: row["value"] for row in cursor.fetchall()}

# ==============================================================================
# WEEKLY SCHEDULE CRUD
# ==============================================================================

def add_weekly_schedule(
    weekday: int,
    subject: str,
    start_time: str,
    end_time: str,
    description: Optional[str] = None
) -> int:
    """Add a recurring weekly schedule (weekday: 0=Monday, 6=Sunday)."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO weekly_schedule (weekday, subject, start_time, end_time, description, is_active)
            VALUES (?, ?, ?, ?, ?, 1)
        """, (weekday, subject, start_time, end_time, description))
        conn.commit()
        return cursor.lastrowid

def get_weekly_schedules(weekday: Optional[int] = None, active_only: bool = True) -> List[Dict[str, Any]]:
    """Retrieve weekly schedules, optionally filtered by weekday."""
    with get_connection() as conn:
        cursor = conn.cursor()
        query = "SELECT * FROM weekly_schedule WHERE 1=1"
        params: List[Any] = []

        if active_only:
            query += " AND is_active = 1"
        if weekday is not None:
            query += " AND weekday = ?"
            params.append(weekday)

        query += " ORDER BY weekday ASC, start_time ASC"
        cursor.execute(query, params)
        return [dict(row) for row in cursor.fetchall()]

def get_weekly_schedule_by_id(schedule_id: int) -> Optional[Dict[str, Any]]:
    """Retrieve a single weekly schedule by its ID."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM weekly_schedule WHERE id = ?", (schedule_id,))
        row = cursor.fetchone()
        return dict(row) if row else None

def update_weekly_schedule(
    schedule_id: int,
    weekday: Optional[int] = None,
    subject: Optional[str] = None,
    start_time: Optional[str] = None,
    end_time: Optional[str] = None,
    description: Optional[str] = None,
    is_active: Optional[int] = None
) -> bool:
    """Update fields of an existing weekly schedule."""
    fields = []
    params: List[Any] = []

    if weekday is not None:
        fields.append("weekday = ?")
        params.append(weekday)
    if subject is not None:
        fields.append("subject = ?")
        params.append(subject)
    if start_time is not None:
        fields.append("start_time = ?")
        params.append(start_time)
    if end_time is not None:
        fields.append("end_time = ?")
        params.append(end_time)
    if description is not None:
        fields.append("description = ?")
        params.append(description)
    if is_active is not None:
        fields.append("is_active = ?")
        params.append(is_active)

    if not fields:
        return False

    params.append(schedule_id)
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(f"UPDATE weekly_schedule SET {', '.join(fields)} WHERE id = ?", params)
        conn.commit()
        return cursor.rowcount > 0

def delete_weekly_schedule(schedule_id: int) -> bool:
    """Hard-delete a weekly schedule by ID."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM weekly_schedule WHERE id = ?", (schedule_id,))
        conn.commit()
        return cursor.rowcount > 0

# ==============================================================================
# DAILY SCHEDULE (OVERRIDE) CRUD
# ==============================================================================

def add_daily_schedule(
    schedule_date: str,
    subject: str,
    start_time: str,
    end_time: str,
    description: Optional[str] = None
) -> int:
    """Add a daily schedule override (schedule_date: 'YYYY-MM-DD')."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO daily_schedule (schedule_date, subject, start_time, end_time, description, is_active)
            VALUES (?, ?, ?, ?, ?, 1)
        """, (schedule_date, subject, start_time, end_time, description))
        conn.commit()
        return cursor.lastrowid

def get_daily_schedules(schedule_date: Optional[str] = None, active_only: bool = True) -> List[Dict[str, Any]]:
    """Retrieve daily schedule overrides, optionally filtered by date."""
    with get_connection() as conn:
        cursor = conn.cursor()
        query = "SELECT * FROM daily_schedule WHERE 1=1"
        params: List[Any] = []

        if active_only:
            query += " AND is_active = 1"
        if schedule_date is not None:
            query += " AND schedule_date = ?"
            params.append(schedule_date)

        query += " ORDER BY schedule_date ASC, start_time ASC"
        cursor.execute(query, params)
        return [dict(row) for row in cursor.fetchall()]

def get_daily_schedule_by_id(schedule_id: int) -> Optional[Dict[str, Any]]:
    """Retrieve a single daily schedule by its ID."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM daily_schedule WHERE id = ?", (schedule_id,))
        row = cursor.fetchone()
        return dict(row) if row else None

def update_daily_schedule(
    schedule_id: int,
    schedule_date: Optional[str] = None,
    subject: Optional[str] = None,
    start_time: Optional[str] = None,
    end_time: Optional[str] = None,
    description: Optional[str] = None,
    is_active: Optional[int] = None
) -> bool:
    """Update fields of an existing daily schedule override."""
    fields = []
    params: List[Any] = []

    if schedule_date is not None:
        fields.append("schedule_date = ?")
        params.append(schedule_date)
    if subject is not None:
        fields.append("subject = ?")
        params.append(subject)
    if start_time is not None:
        fields.append("start_time = ?")
        params.append(start_time)
    if end_time is not None:
        fields.append("end_time = ?")
        params.append(end_time)
    if description is not None:
        fields.append("description = ?")
        params.append(description)
    if is_active is not None:
        fields.append("is_active = ?")
        params.append(is_active)

    if not fields:
        return False

    params.append(schedule_id)
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(f"UPDATE daily_schedule SET {', '.join(fields)} WHERE id = ?", params)
        conn.commit()
        return cursor.rowcount > 0

def delete_daily_schedule(schedule_id: int) -> bool:
    """Hard-delete a daily schedule override by ID."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM daily_schedule WHERE id = ?", (schedule_id,))
        conn.commit()
        return cursor.rowcount > 0

# ==============================================================================
# PAST SESSIONS (STUDY JOURNAL & TAGS) CRUD
# ==============================================================================

def add_past_session(
    session_date: str,
    subject: str,
    tags: str,
    description: Optional[str] = None,
    created_by: Optional[str] = None
) -> int:
    """Record a past study session with searchable tags."""
    # Normalize tags: comma-separated clean strings
    raw_tags = [t.strip().lstrip('#').lower() for t in tags.split(",") if t.strip()]
    normalized_tags = ", ".join(raw_tags)

    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO past_sessions (session_date, subject, description, tags, created_by)
            VALUES (?, ?, ?, ?, ?)
        """, (session_date, subject, description, normalized_tags, created_by))
        conn.commit()
        return cursor.lastrowid

def search_past_sessions_by_tag(tag: str) -> List[Dict[str, Any]]:
    """Search past study sessions matching a tag or subject keyword."""
    clean_tag = tag.strip().lstrip('#').lower()
    search_pattern = f"%{clean_tag}%"
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM past_sessions 
            WHERE LOWER(tags) LIKE ? OR LOWER(subject) LIKE ? OR LOWER(description) LIKE ?
            ORDER BY session_date DESC, id DESC
        """, (search_pattern, search_pattern, search_pattern))
        return [dict(row) for row in cursor.fetchall()]

def get_past_session_by_id(session_id: int) -> Optional[Dict[str, Any]]:
    """Retrieve a single past session log by ID."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM past_sessions WHERE id = ?", (session_id,))
        row = cursor.fetchone()
        return dict(row) if row else None

def delete_past_session(session_id: int) -> bool:
    """Delete a past session record by ID."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM past_sessions WHERE id = ?", (session_id,))
        conn.commit()
        return cursor.rowcount > 0

def get_recent_past_sessions(limit: int = 5) -> List[Dict[str, Any]]:
    """Retrieve most recent recorded sessions."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM past_sessions 
            ORDER BY session_date DESC, id DESC 
            LIMIT ?
        """, (limit,))
        return [dict(row) for row in cursor.fetchall()]

# ==============================================================================
# SENT LOGS (DUPLICATE PREVENTION)
# ==============================================================================

def log_event(event_type: str, reference_id: Optional[str], scheduled_datetime: str) -> bool:
    """
    Record an announcement/reminder event.
    Returns True if logged successfully, False if already logged (duplicate).
    """
    ref = reference_id if reference_id is not None else ""
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO sent_logs (event_type, reference_id, scheduled_datetime)
                VALUES (?, ?, ?)
            """, (event_type, ref, scheduled_datetime))
            conn.commit()
            return True
    except sqlite3.IntegrityError:
        return False

def is_event_logged(event_type: str, reference_id: Optional[str], scheduled_datetime: str) -> bool:
    """Check whether an event was already sent to prevent duplicate announcements."""
    ref = reference_id if reference_id is not None else ""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT 1 FROM sent_logs
            WHERE event_type = ? AND reference_id = ? AND scheduled_datetime = ?
            LIMIT 1
        """, (event_type, ref, scheduled_datetime))
        return cursor.fetchone() is not None
