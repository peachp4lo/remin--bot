import os
import logging
import discord
from discord.ext import commands
from discord import app_commands

import config
from database import db

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("remin")

class ReminBot(commands.Bot):
    def __init__(self):
        # Default intents are sufficient for slash commands and automated messages
        intents = discord.Intents.default()
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        """Called once when the bot starts up, before login finishes."""
        # 1. Initialize SQLite database schema
        db.init_db()
        logger.info("Database schema initialized successfully.")

        # 2. Dynamically load extensions from cogs directory
        cogs_dir = config.BASE_DIR / "cogs"
        if cogs_dir.exists():
            for file in os.listdir(cogs_dir):
                if file.endswith(".py") and not file.startswith("_"):
                    extension_name = f"cogs.{file[:-3]}"
                    try:
                        await self.load_extension(extension_name)
                        logger.info(f"Loaded extension: {extension_name}")
                    except Exception as e:
                        logger.error(f"Failed to load extension {extension_name}: {e}")

        # 3. Sync application commands
        if config.DEV_GUILD_ID:
            guild = discord.Object(id=int(config.DEV_GUILD_ID))
            self.tree.copy_global_to(guild=guild)
            synced = await self.tree.sync(guild=guild)
            logger.info(f"Synced {len(synced)} command(s) instantly to dev guild ID: {config.DEV_GUILD_ID}")
        else:
            synced = await self.tree.sync()
            logger.info(f"Synced {len(synced)} command(s) globally.")

    async def on_ready(self):
        """Called when the bot has connected to Discord and finished cache preparation."""
        logger.info(f"Logged in as {self.user.name} (ID: {self.user.id})")
        logger.info(f"Connected to {len(self.guilds)} guild(s)")
        logger.info("Remin is ready!")

bot = ReminBot()

@bot.tree.error
async def on_app_command_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    """Global slash command error handler."""
    if isinstance(error, app_commands.MissingPermissions):
        msg = "❌ Anda tidak memiliki izin untuk menggunakan perintah ini."
    elif isinstance(error, app_commands.CheckFailure):
        msg = "❌ Perintah ini dibatasi untuk Administrator."
    else:
        logger.error(f"Error on command '{interaction.command.name if interaction.command else 'unknown'}': {error}", exc_info=error)
        msg = "❌ Terjadi kesalahan internal saat memproses perintah."

    try:
        if interaction.response.is_done():
            await interaction.followup.send(msg, ephemeral=True)
        else:
            await interaction.response.send_message(msg, ephemeral=True)
    except Exception as e:
        logger.error(f"Failed to send error interaction response: {e}")

@bot.tree.command(name="ping", description="Check bot availability and response latency.")
async def ping(interaction: discord.Interaction):
    """Responds with the bot gateway latency."""
    latency_ms = round(bot.latency * 1000)
    await interaction.response.send_message(
        f"🏓 Pong! Latency is `{latency_ms}ms`.",
        ephemeral=True
    )

def main():
    config.validate_config()
    logger.info("Starting Remin Discord Bot...")
    bot.run(config.DISCORD_TOKEN)

if __name__ == "__main__":
    main()
