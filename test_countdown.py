import sys
from datetime import datetime, date, timedelta
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))

import config
from database import db
from utils.embeds import get_countdown_embed, MILESTONES

def test_countdown_module():
    print("--- 1. Testing Days Calculation ---")
    today = datetime.now(config.BOT_TIMEZONE).date()
    future_date = today + timedelta(days=100)
    future_date_str = future_date.strftime("%Y-%m-%d")

    target = datetime.strptime(future_date_str, "%Y-%m-%d").date()
    days_left = (target - today).days
    assert days_left == 100, f"Expected 100 days, got {days_left}"
    print(f"Today (WIB): {today} | Target: {future_date_str} | Sisa: {days_left} hari -> PASSED")

    print("\n--- 2. Testing Milestone Identification ---")
    for m in [150, 100, 75, 50, 30, 14, 7, 1]:
        assert m in MILESTONES, f"Milestone {m} missing from MILESTONES list"
    assert 99 not in MILESTONES, "99 should not be a milestone"
    print("Milestone checklist: PASSED")

    print("\n--- 3. Testing Embed Generation ---")
    # Standard countdown embed
    embed_normal = get_countdown_embed(days_left=80, target_date_str="2027-05-01", is_milestone=False)
    assert "Hitung Mundur UTBK" in embed_normal.title
    assert embed_normal.color.value == 0x3498DB  # Blue

    # Milestone embed
    embed_milestone = get_countdown_embed(days_left=50, target_date_str="2027-05-01", is_milestone=True)
    assert "MILESTONE" in embed_milestone.title
    assert embed_milestone.color.value == 0xF1C40F  # Gold

    # Urgent countdown embed (< 7 days)
    embed_urgent = get_countdown_embed(days_left=5, target_date_str="2027-05-01", is_milestone=True)
    assert embed_urgent.color.value == 0xE74C3C  # Red

    # Weekly recap embed
    embed_weekly = get_countdown_embed(days_left=80, target_date_str="2027-05-01", is_weekly=True)
    assert "REKAP SENIN" in embed_weekly.title
    print("Embed rendering and color priority: PASSED")

    print("\n--- 4. Testing Settings Integration ---")
    db.init_db()
    db.set_setting("target_date", "2027-05-01")
    db.set_setting("countdown_time", "06:00")
    
    assert db.get_setting("target_date") == "2027-05-01"
    assert db.get_setting("countdown_time") == "06:00"
    print("Countdown database settings: PASSED")

    print("\n==========================================")
    print("COUNTDOWN TESTS PASSED SUCCESSFULLY! ✅")
    print("==========================================")

if __name__ == "__main__":
    test_countdown_module()
