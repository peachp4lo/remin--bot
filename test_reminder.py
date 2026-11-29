import sys
from datetime import datetime, date, timedelta
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))

import config
from database import db
from utils.embeds import (
    get_prep_reminder_embed,
    get_start_reminder_embed,
    get_daily_target_reminder_embed
)

def run_reminder_tests():
    print("--- 1. Testing Reminder Embeds ---")
    embed_prep = get_prep_reminder_embed(
        subject="Penalaran Umum",
        start_time="19:00",
        end_time="20:30",
        description="Latihan 20 soal silogisme",
        minutes_before=15
    )
    assert "15 Menit Lagi" in embed_prep.title
    assert embed_prep.color.value == 0xF39C12

    embed_start = get_start_reminder_embed(
        subject="Penalaran Umum",
        start_time="19:00",
        end_time="20:30",
        description="Latihan 20 soal silogisme"
    )
    assert "SESI BELAJAR SEDANG BERLANGSUNG" in embed_start.title
    assert embed_start.color.value == 0x2ECC71

    embed_target = get_daily_target_reminder_embed()
    assert "TARGET BELAJAR HARIAN" in embed_target.title
    assert embed_target.color.value == 0x9B59B6
    print("Reminder embeds generation: PASSED")

    print("\n--- 2. Testing 15-Minute Prep Offset Calculation ---")
    session_start_time_str = "19:00"
    prep_offset_min = 15

    today = date(2026, 11, 29)
    session_time = datetime.strptime(session_start_time_str, "%H:%M").time()
    session_dt = datetime.combine(today, session_time).replace(tzinfo=config.BOT_TIMEZONE)
    prep_dt = session_dt - timedelta(minutes=prep_offset_min)

    assert prep_dt.strftime("%H:%M") == "18:45"
    assert prep_dt.strftime("%Y-%m-%d") == "2026-11-29"
    print("Preparation offset calculation (19:00 -> 18:45): PASSED")

    print("\n--- 3. Testing Reminder Settings CRUD ---")
    db.init_db()
    db.set_setting("prep_reminder_minutes", "20")
    db.set_setting("daily_reminder_time", "21:00")

    assert db.get_setting("prep_reminder_minutes") == "20"
    assert db.get_setting("daily_reminder_time") == "21:00"

    # Reset to defaults
    db.set_setting("prep_reminder_minutes", "15")
    db.set_setting("daily_reminder_time", "20:00")
    print("Reminder settings CRUD: PASSED")

    print("\n--- 4. Testing Reminder Duplicate Prevention ---")
    event_type = "test_reminder_prep"
    ref_id = "weekly_999"
    scheduled_dt = "2026-11-29 18:45"

    # Clean up any residual test records
    with db.get_connection() as conn:
        conn.execute("DELETE FROM sent_logs WHERE event_type = ? AND reference_id = ?", (event_type, ref_id))
        conn.commit()

    assert not db.is_event_logged(event_type, ref_id, scheduled_dt)
    assert db.log_event(event_type, ref_id, scheduled_dt)
    assert db.is_event_logged(event_type, ref_id, scheduled_dt)
    assert not db.log_event(event_type, ref_id, scheduled_dt)

    # Clean up test records
    with db.get_connection() as conn:
        conn.execute("DELETE FROM sent_logs WHERE event_type = ? AND reference_id = ?", (event_type, ref_id))
        conn.commit()
    print("Reminder duplicate prevention: PASSED")

    print("\n==========================================")
    print("REMINDER TESTS PASSED SUCCESSFULLY! ✅")
    print("==========================================")

if __name__ == "__main__":
    run_reminder_tests()
