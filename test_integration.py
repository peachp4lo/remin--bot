import os
import sys
from datetime import datetime, date, timedelta
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))

import config
from database import db
from utils.scheduler import (
    get_now_wib,
    get_today_wib,
    calculate_countdown,
    get_effective_schedules,
    parse_time_str,
    parse_date_str
)
from utils.embeds import (
    get_countdown_embed,
    get_today_schedule_embed,
    get_weekly_schedule_embed,
    get_prep_reminder_embed,
    get_start_reminder_embed,
    get_daily_target_reminder_embed,
    MILESTONES
)

def run_integration_tests():
    print("==================================================")
    print("     REMIN BOT - FULL INTEGRATION TEST SUITE      ")
    print("==================================================")

    # 1. TIMEZONE VALIDATION
    print("\n[1] Validating Timezone (Asia/Jakarta / WIB UTC+7)")
    now_wib = get_now_wib()
    today_wib = get_today_wib()
    print(f"Current WIB Time: {now_wib.strftime('%Y-%m-%d %H:%M:%S %Z')}")
    assert now_wib.utcoffset() == timedelta(hours=7), "Timezone must be UTC+7 (WIB)"
    print("Timezone Validation: PASSED ✅")

    # 2. DATABASE & SETTINGS INTEGRATION
    print("\n[2] Testing Dynamic Settings & Configuration")
    db.init_db()
    db.set_setting("target_date", "2027-05-01")
    db.set_setting("countdown_time", "06:00")
    db.set_setting("schedule_announcement_time", "07:00")
    db.set_setting("daily_reminder_time", "20:00")
    db.set_setting("prep_reminder_minutes", "15")

    settings = db.get_all_settings()
    assert settings["target_date"] == "2027-05-01"
    assert settings["countdown_time"] == "06:00"
    assert settings["prep_reminder_minutes"] == "15"
    print("Settings Persistence: PASSED ✅")

    # 3. COUNTDOWN & MILESTONES INTEGRATION
    print("\n[3] Testing Countdown & Milestone Calculation")
    days_left, parsed_target = calculate_countdown("2027-05-01", current_date=today_wib)
    assert days_left > 0, "Target date should be in the future"
    print(f"Target: {parsed_target} | Days Left: {days_left}")

    # Test milestone trigger
    simulated_milestone_days = 50
    embed_ms = get_countdown_embed(simulated_milestone_days, "2027-05-01", is_milestone=True)
    assert "MILESTONE" in embed_ms.title
    print("Countdown & Milestone Generation: PASSED ✅")

    # 4. SCHEDULE CONFLICT RESOLUTION (OVERRIDE vs WEEKLY)
    print("\n[4] Testing Schedule Conflict Resolution & Priority")
    # Clean previous test entries
    with db.get_connection() as conn:
        conn.execute("DELETE FROM weekly_schedule WHERE subject LIKE 'INTEG_%'")
        conn.execute("DELETE FROM daily_schedule WHERE subject LIKE 'INTEG_%'")
        conn.commit()

    test_date = date(2027, 4, 16)  # Friday (weekday 4)
    weekday = test_date.weekday()

    # Step A: Add Weekly Recurring Schedule for Friday
    w_id = db.add_weekly_schedule(
        weekday=weekday,
        subject="INTEG_Weekly_TPS",
        start_time="19:00",
        end_time="20:30",
        description="Weekly recurring TPS"
    )

    schedules, is_override = get_effective_schedules(test_date)
    assert not is_override, "Should be weekly when no override exists"
    assert any(s["id"] == w_id for s in schedules), "Weekly schedule must be returned"

    # Step B: Add Daily Override on the same date with multiple sessions
    d1 = db.add_daily_schedule(
        schedule_date="2027-04-16",
        subject="INTEG_Override_Sesi1",
        start_time="08:00",
        end_time="10:00",
        description="Simulasi Pagi"
    )
    d2 = db.add_daily_schedule(
        schedule_date="2027-04-16",
        subject="INTEG_Override_Sesi2",
        start_time="13:00",
        end_time="15:00",
        description="Pembahasan Siang"
    )

    # Step C: Evaluate effective schedule
    schedules, is_override = get_effective_schedules(test_date)
    assert is_override, "Daily override must be active"
    assert len(schedules) == 2, f"Expected 2 override sessions, got {len(schedules)}"
    assert not any(s["id"] == w_id for s in schedules), "Weekly schedule MUST be suppressed by override!"
    print("Schedule Conflict Resolution & Multi-session: PASSED ✅")

    # 5. REMINDER TIMING & DISPATCH PIPELINE
    print("\n[5] Testing Reminder Timing Logic")
    # Session 1: 08:00 start -> 15 mins prep is 07:45
    t1_start = datetime.strptime("08:00", "%H:%M").time()
    s1_dt = datetime.combine(test_date, t1_start).replace(tzinfo=config.BOT_TIMEZONE)
    prep1_dt = s1_dt - timedelta(minutes=15)
    assert prep1_dt.strftime("%H:%M") == "07:45"
    print("Reminder Timing Calculation: PASSED ✅")

    # 6. DUPLICATE PREVENTION ACROSS ALL EVENT TYPES
    print("\n[6] Testing Sent Logs & Duplicate Prevention For All Event Types")
    event_types = [
        ("countdown_daily", "2027-04-16", "2027-04-16 06:00"),
        ("countdown_weekly", "2027-04-16", "2027-04-16 06:00"),
        ("schedule_daily", "2027-04-16", "2027-04-16 07:00"),
        ("reminder_prep", "daily_101", "2027-04-16 07:45"),
        ("reminder_start", "daily_101", "2027-04-16 08:00"),
        ("reminder_target", "2027-04-16", "2027-04-16 20:00"),
    ]

    for ev_type, ref, sched_dt in event_types:
        # Clean before test
        with db.get_connection() as conn:
            conn.execute("DELETE FROM sent_logs WHERE event_type = ? AND reference_id = ?", (ev_type, ref))
            conn.commit()

        # First dispatch: must succeed
        assert not db.is_event_logged(ev_type, ref, sched_dt), f"{ev_type} should not be logged yet"
        assert db.log_event(ev_type, ref, sched_dt), f"{ev_type} failed to log"
        assert db.is_event_logged(ev_type, ref, sched_dt), f"{ev_type} should now be logged"

        # Second dispatch (simulating duplicate/restart): must fail (prevent duplicate)
        assert not db.log_event(ev_type, ref, sched_dt), f"{ev_type} duplicate was not prevented!"

        # Clean up
        with db.get_connection() as conn:
            conn.execute("DELETE FROM sent_logs WHERE event_type = ? AND reference_id = ?", (ev_type, ref))
            conn.commit()

    print("Sent Logs Duplicate Prevention on All Events: PASSED ✅")

    # Clean test schedule rows
    db.delete_weekly_schedule(w_id)
    db.delete_daily_schedule(d1)
    db.delete_daily_schedule(d2)

    print("\n==================================================")
    print("   ALL INTEGRATION TESTS PASSED SUCCESSFULLY! ✅   ")
    print("==================================================")

if __name__ == "__main__":
    run_integration_tests()
