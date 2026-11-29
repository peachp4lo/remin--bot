from datetime import datetime, date, time, timedelta
from typing import Optional, List, Dict, Any, Tuple
import discord
import config
from database import db

DAY_MAP = {
    "senin": 0, "monday": 0, "mon": 0, "0": 0,
    "selasa": 1, "tuesday": 1, "tue": 1, "1": 1,
    "rabu": 2, "wednesday": 2, "wed": 2, "2": 2,
    "kamis": 3, "thursday": 3, "thu": 3, "3": 3,
    "jumat": 4, "jum'at": 4, "friday": 4, "fri": 4, "4": 4,
    "sabtu": 5, "saturday": 5, "sat": 5, "5": 5,
    "minggu": 6, "sunday": 6, "sun": 6, "6": 6,
}

def get_now_wib() -> datetime:
    """Returns the current datetime in Asia/Jakarta (WIB) timezone."""
    return datetime.now(config.BOT_TIMEZONE)

def get_today_wib() -> date:
    """Returns today's date in Asia/Jakarta (WIB) timezone."""
    return get_now_wib().date()

def parse_time_str(time_str: str) -> Optional[time]:
    """Parses a 24-hour 'HH:MM' string into a datetime.time object."""
    try:
        return datetime.strptime(time_str.strip(), "%H:%M").time()
    except (ValueError, AttributeError):
        return None

def parse_date_str(date_str: str) -> Optional[date]:
    """Parses a 'YYYY-MM-DD' string into a datetime.date object."""
    try:
        return datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
    except (ValueError, AttributeError):
        return None

def calculate_countdown(target_date_str: str, current_date: Optional[date] = None) -> Tuple[int, date]:
    """
    Calculates the remaining days from current_date (defaulting to today WIB)
    until target_date. Returns (days_left, parsed_target_date).
    """
    target = datetime.strptime(target_date_str, "%Y-%m-%d").date()
    today = current_date or get_today_wib()
    days_left = (target - today).days
    return days_left, target

def get_effective_schedules(target_date: Optional[date] = None) -> Tuple[List[Dict[str, Any]], bool]:
    """
    Determines effective study sessions for a given date.
    Daily override strictly takes priority over weekly recurring schedules.
    Returns: (schedules_list, is_override)
    """
    check_date = target_date or get_today_wib()
    date_str = check_date.strftime("%Y-%m-%d")

    # 1. Check for Daily Overrides
    daily_overrides = db.get_daily_schedules(schedule_date=date_str, active_only=True)
    if daily_overrides:
        return daily_overrides, True

    # 2. Fallback to Weekly Recurring Schedule
    weekday = check_date.weekday()
    weekly = db.get_weekly_schedules(weekday=weekday, active_only=True)
    return weekly, False

def get_ongoing_and_next_session(
    check_dt: Optional[datetime] = None
) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """
    Identifies if a study session is currently ongoing right now,
    and also finds the next upcoming session today (if any).
    Returns: (ongoing_session, next_session)
    """
    now = check_dt or get_now_wib()
    today = now.date()
    current_time = now.time()

    schedules, _ = get_effective_schedules(today)
    ongoing = None
    next_session = None

    for s in schedules:
        t_start = parse_time_str(s["start_time"])
        t_end = parse_time_str(s["end_time"])
        if not t_start or not t_end:
            continue

        if t_start <= current_time <= t_end:
            if ongoing is None:
                ongoing = s
        elif t_start > current_time:
            if next_session is None:
                next_session = s

    return ongoing, next_session

async def verify_admin_channel(interaction: discord.Interaction) -> bool:
    """
    Enforces that administrative/setup commands are only run in the dedicated
    admin channel (if configured), keeping the main and general channels clean.
    """
    admin_channel_id = db.get_setting("admin_channel_id")
    if not admin_channel_id:
        # No dedicated channel set yet, allow execution anywhere
        return True

    if str(interaction.channel_id) != admin_channel_id:
        await interaction.response.send_message(
            f"⚠️ **Channel Khusus Pengaturan**: Perintah administratif ini hanya dapat dijalankan di <#{admin_channel_id}> "
            "agar tidak mengotori channel utama atau general chat.",
            ephemeral=True
        )
        return False

    return True
