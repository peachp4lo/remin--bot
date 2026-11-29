import sys
from datetime import datetime, date
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))

import config
from database import db
from utils.embeds import get_today_schedule_embed, get_weekly_schedule_embed
from utils.scheduler import get_effective_schedules, parse_time_str as parse_time, DAY_MAP

def run_schedule_tests():
    print("--- 1. Testing Time & Day Parsers ---")
    assert parse_time("19:00") is not None
    assert parse_time("07:30") is not None
    assert parse_time("25:00") is None
    assert parse_time("invalid") is None
    
    assert DAY_MAP["senin"] == 0
    assert DAY_MAP["minggu"] == 6
    print("Parsers: PASSED")

    print("\n--- 2. Testing Daily Override Priority Over Weekly ---")
    db.init_db()
    
    # Clean previous test entries
    with db.get_connection() as conn:
        conn.execute("DELETE FROM weekly_schedule WHERE subject LIKE 'Test%'")
        conn.execute("DELETE FROM daily_schedule WHERE subject LIKE 'Test%'")
        conn.commit()

    test_date = date(2027, 4, 15)  # Thursday (weekday=3)
    weekday = test_date.weekday()

    # Add a recurring weekly schedule on Thursday
    w_id = db.add_weekly_schedule(
        weekday=weekday,
        subject="Test Weekly TPS",
        start_time="19:00",
        end_time="20:30",
        description="Rutin mingguan"
    )

    # 1. When NO daily override exists:
    schedules, is_override = get_effective_schedules(test_date)
    assert not is_override, "Should be weekly schedule when no override exists"
    assert any(s["id"] == w_id for s in schedules), "Weekly schedule should be returned"
    print("No-override fallback to weekly: PASSED")

    # 2. Add Daily Override for that exact date:
    d_id = db.add_daily_schedule(
        schedule_date="2027-04-15",
        subject="Test Override Tryout",
        start_time="08:00",
        end_time="12:00",
        description="Khusus tryout akbar"
    )

    # 3. When daily override exists:
    schedules, is_override = get_effective_schedules(test_date)
    assert is_override, "Should be flagged as override"
    assert len(schedules) == 1, "Should only return daily override"
    assert schedules[0]["id"] == d_id, "Should return the override schedule"
    assert schedules[0]["subject"] == "Test Override Tryout"
    print("Daily override priority: PASSED")

    print("\n--- 3. Testing Multiple Sessions In One Day ---")
    d_id_2 = db.add_daily_schedule(
        schedule_date="2027-04-15",
        subject="Test Override Pembahasan",
        start_time="13:30",
        end_time="15:30",
        description="Sesi 2 pembahasan soal"
    )
    schedules, is_override = get_effective_schedules(test_date)
    assert len(schedules) == 2, f"Expected 2 sessions, got {len(schedules)}"
    assert schedules[0]["start_time"] == "08:00"
    assert schedules[1]["start_time"] == "13:30"
    print("Multiple sessions per day: PASSED")

    print("\n--- 4. Testing Schedule Embeds ---")
    embed_today = get_today_schedule_embed(schedules, test_date, is_override=True)
    assert "Override" in embed_today.title
    assert len(embed_today.fields) == 2

    all_weekly = db.get_weekly_schedules()
    embed_weekly = get_weekly_schedule_embed(all_weekly)
    assert "Jadwal Belajar Mingguan" in embed_weekly.title
    print("Schedule embeds generation: PASSED")

    # Clean up test records
    db.delete_weekly_schedule(w_id)
    db.delete_daily_schedule(d_id)
    db.delete_daily_schedule(d_id_2)
    print("Database cleanup: PASSED")

    print("\n==========================================")
    print("SCHEDULE TESTS PASSED SUCCESSFULLY! ✅")
    print("==========================================")

if __name__ == "__main__":
    run_schedule_tests()
