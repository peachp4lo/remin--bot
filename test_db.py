import os
import sys
import time
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from database import db

def run_tests():
    print("--- 1. Initializing Database ---")
    db.init_db()
    print("Database initialized successfully at:", db.DB_PATH)

    print("\n--- 2. Testing Settings CRUD ---")
    db.set_setting("target_date", "2027-05-01")
    db.set_setting("channel_id", "123456789012345678")
    db.set_setting("countdown_time", "06:00")
    
    target_date = db.get_setting("target_date")
    channel_id = db.get_setting("channel_id")
    non_existent = db.get_setting("unknown_key", "default_val")
    
    assert target_date == "2027-05-01", f"Expected '2027-05-01', got {target_date}"
    assert channel_id == "123456789012345678", f"Expected '123456789012345678', got {channel_id}"
    assert non_existent == "default_val", f"Expected default_val, got {non_existent}"
    
    # Test update existing setting
    db.set_setting("countdown_time", "06:30")
    assert db.get_setting("countdown_time") == "06:30", "Setting update failed"
    print("Settings CRUD: PASSED")

    print("\n--- 3. Testing Weekly Schedule CRUD ---")
    w_id = db.add_weekly_schedule(
        weekday=0,  # Monday
        subject="Penalaran Matematika",
        start_time="19:00",
        end_time="20:30",
        description="Latihan soal TPS bab Aljabar"
    )
    assert w_id > 0, "Failed to insert weekly schedule"
    
    schedules = db.get_weekly_schedules(weekday=0)
    assert len(schedules) >= 1, "Failed to retrieve weekly schedule"
    assert schedules[0]["subject"] == "Penalaran Matematika", "Subject mismatch"
    
    # Test update
    db.update_weekly_schedule(w_id, subject="Penalaran Matematika & TPS")
    updated = db.get_weekly_schedule_by_id(w_id)
    assert updated["subject"] == "Penalaran Matematika & TPS", "Weekly update failed"
    
    # Test delete
    assert db.delete_weekly_schedule(w_id), "Failed to delete weekly schedule"
    assert db.get_weekly_schedule_by_id(w_id) is None, "Schedule still exists after delete"
    print("Weekly Schedule CRUD: PASSED")

    print("\n--- 4. Testing Daily Schedule (Override) CRUD ---")
    d_id = db.add_daily_schedule(
        schedule_date="2027-04-15",
        subject="Tryout Akbar UTBK",
        start_time="08:00",
        end_time="12:00",
        description="Simulasi UTBK resmi"
    )
    assert d_id > 0, "Failed to insert daily schedule"
    
    daily_list = db.get_daily_schedules(schedule_date="2027-04-15")
    assert len(daily_list) >= 1, "Failed to fetch daily schedule"
    assert daily_list[0]["subject"] == "Tryout Akbar UTBK"
    
    # Test update
    db.update_daily_schedule(d_id, end_time="12:30")
    assert db.get_daily_schedule_by_id(d_id)["end_time"] == "12:30"
    
    # Test delete
    assert db.delete_daily_schedule(d_id)
    assert db.get_daily_schedule_by_id(d_id) is None
    print("Daily Override CRUD: PASSED")

    print("\n--- 5. Testing Sent Logs (Duplicate Prevention) ---")
    event_type = "test_countdown_daily"
    ref_id = "test_ref_2027-04-10"
    scheduled_time = f"2027-04-10 06:00-{time.time()}"
    
    # Clean up any residual test records to ensure idempotency
    with db.get_connection() as conn:
        conn.execute("DELETE FROM sent_logs WHERE event_type = ? AND reference_id = ?", (event_type, ref_id))
        conn.commit()

    assert not db.is_event_logged(event_type, ref_id, scheduled_time), "Event should not be logged yet"
    assert db.log_event(event_type, ref_id, scheduled_time), "First log should succeed"
    assert db.is_event_logged(event_type, ref_id, scheduled_time), "Event should now be logged"
    assert not db.log_event(event_type, ref_id, scheduled_time), "Duplicate log should return False"
    
    # Clean up test event
    with db.get_connection() as conn:
        conn.execute("DELETE FROM sent_logs WHERE event_type = ? AND reference_id = ?", (event_type, ref_id))
        conn.commit()
        
    print("Sent Logs & Duplicate Prevention: PASSED")

    print("\n==========================================")
    print("ALL DATABASE TESTS PASSED SUCCESSFULLY! ✅")
    print("==========================================")

if __name__ == "__main__":
    run_tests()
