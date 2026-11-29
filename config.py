import os
import zoneinfo
from pathlib import Path
from dotenv import load_dotenv

# Base directory paths
BASE_DIR = Path(__file__).resolve().parent

# Load environment variables from .env file
load_dotenv(BASE_DIR / ".env")

# Bot credentials & configuration
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
DEV_GUILD_ID = os.getenv("DEV_GUILD_ID")

# Timezone: Asia/Jakarta (WIB - UTC+7)
TIMEZONE_NAME = "Asia/Jakarta"
try:
    BOT_TIMEZONE = zoneinfo.ZoneInfo(TIMEZONE_NAME)
except Exception:
    # Fallback to fixed offset UTC+7 if tzdata is missing
    import datetime
    BOT_TIMEZONE = datetime.timezone(datetime.timedelta(hours=7), name="WIB")

def validate_config() -> None:
    """Validate critical environment configurations."""
    if not DISCORD_TOKEN:
        raise ValueError(
            "DISCORD_TOKEN is missing! Please create a .env file based on .env.example and set your bot token."
        )
