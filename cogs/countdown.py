import logging
from datetime import datetime, date
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands, tasks

import config
from database import db
from utils.embeds import get_countdown_embed, MILESTONES
from utils.scheduler import get_now_wib, get_today_wib, calculate_countdown, verify_admin_channel

logger = logging.getLogger("remin.countdown")

class CountdownCog(commands.Cog, name="Countdown"):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.countdown_loop.start()

    def cog_unload(self):
        self.countdown_loop.cancel()

    # ==========================================================================
    # PUBLIC SLASH COMMANDS (Available in General Chat and all channels)
    # ==========================================================================

    @app_commands.command(name="countdown", description="Tampilkan hitung mundur menuju UTBK.")
    async def countdown(self, interaction: discord.Interaction):
        """Displays current UTBK countdown."""
        target_date_str = db.get_setting("target_date")
        if not target_date_str:
            await interaction.response.send_message(
                "⚠️ Tanggal target UTBK belum diatur oleh Administrator.\n"
                "Gunakan `/setcountdown` untuk mengaturnya.",
                ephemeral=True
            )
            return

        try:
            days_left, _ = calculate_countdown(target_date_str)
            is_milestone = days_left in MILESTONES
            embed = get_countdown_embed(days_left, target_date_str, is_milestone=is_milestone)
            await interaction.response.send_message(embed=embed)
        except ValueError:
            await interaction.response.send_message(
                "❌ Format tanggal target di database tidak valid. Hubungi Administrator.",
                ephemeral=True
            )

    # ==========================================================================
    # ADMINISTRATOR SLASH COMMANDS (Restricted to dedicated admin channel)
    # ==========================================================================

    @app_commands.command(name="setcountdown", description="[Admin] Atur tanggal target UTBK (Format: YYYY-MM-DD).")
    @app_commands.describe(target_date="Tanggal target dengan format YYYY-MM-DD (Contoh: 2027-05-01)")
    @app_commands.default_permissions(administrator=True)
    async def set_countdown(self, interaction: discord.Interaction, target_date: str):
        """Sets the UTBK target date."""
        if not interaction.guild or not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Anda memerlukan izin Administrator di server untuk menggunakan perintah ini.", ephemeral=True)
            return

        if not await verify_admin_channel(interaction):
            return

        try:
            parsed_date = datetime.strptime(target_date, "%Y-%m-%d").date()
        except ValueError:
            await interaction.response.send_message(
                "❌ Format tanggal salah. Gunakan format `YYYY-MM-DD` (contoh: `2027-05-01`).",
                ephemeral=True
            )
            return

        today = get_today_wib()
        if parsed_date < today:
            await interaction.response.send_message(
                f"⚠️ Tanggal target (`{target_date}`) tidak boleh di masa lalu. Hari ini: `{today}`.",
                ephemeral=True
            )
            return

        db.set_setting("target_date", target_date)
        days_left = (parsed_date - today).days

        await interaction.response.send_message(
            f"✅ **Target UTBK berhasil diperbarui!**\n"
            f"🗓️ Tanggal: `{target_date}`\n"
            f"⏳ Sisa waktu: **{days_left}** hari lagi.",
            ephemeral=False
        )

    @app_commands.command(name="setchannel", description="[Admin] Atur channel untuk pengumuman otomatis.")
    @app_commands.describe(channel="Pilih text channel untuk pengumuman")
    @app_commands.default_permissions(administrator=True)
    async def set_channel(self, interaction: discord.Interaction, channel: discord.TextChannel):
        """Configures the announcement text channel."""
        if not interaction.guild or not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Anda memerlukan izin Administrator di server untuk menggunakan perintah ini.", ephemeral=True)
            return

        if not await verify_admin_channel(interaction):
            return

        bot_member = interaction.guild.get_member(self.bot.user.id)
        if not bot_member:
            try:
                bot_member = await interaction.guild.fetch_member(self.bot.user.id)
            except Exception:
                bot_member = None

        if bot_member:
            perms = channel.permissions_for(bot_member)
            if not perms.send_messages or not perms.embed_links:
                await interaction.response.send_message(
                    f"⚠️ Bot tidak memiliki izin `Send Messages` atau `Embed Links` di {channel.mention}.\n"
                    "Harap berikan izin tersebut sebelum memilih channel ini.",
                    ephemeral=True
                )
                return

        db.set_setting("channel_id", str(channel.id))
        await interaction.response.send_message(
            f"✅ Channel pengumuman berhasil diatur ke {channel.mention}.",
            ephemeral=False
        )

    @app_commands.command(name="setadminchannel", description="[Admin] Atur channel khusus pengaturan Remin agar tidak mengotori channel utama.")
    @app_commands.describe(channel="Pilih text channel khusus admin/setup")
    @app_commands.default_permissions(administrator=True)
    async def set_admin_channel(self, interaction: discord.Interaction, channel: discord.TextChannel):
        """Configures the dedicated administration channel."""
        if not interaction.guild or not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Anda memerlukan izin Administrator di server untuk menggunakan perintah ini.", ephemeral=True)
            return

        db.set_setting("admin_channel_id", str(channel.id))
        await interaction.response.send_message(
            f"🔒 **Channel Pengaturan Remin Berhasil Diatur!**\n"
            f"Mulai sekarang, seluruh perintah administratif dan setup hanya dapat dijalankan di {channel.mention} "
            f"agar percakapan di general chat atau channel utama tetap rapi.",
            ephemeral=False
        )

    # ==========================================================================
    # AUTOMATED BACKGROUND SCHEDULER
    # ==========================================================================

    @tasks.loop(minutes=1)
    async def countdown_loop(self):
        """Checks every minute whether to broadcast daily countdown or weekly milestone."""
        target_date_str = db.get_setting("target_date")
        channel_id_str = db.get_setting("channel_id")
        countdown_time = db.get_setting("countdown_time", "06:00")

        if not target_date_str or not channel_id_str:
            return

        try:
            channel_id = int(channel_id_str)
        except ValueError:
            return

        now_wib = get_now_wib()
        current_time_str = now_wib.strftime("%H:%M")

        if current_time_str != countdown_time:
            return

        channel = self.bot.get_channel(channel_id)
        if channel is None:
            try:
                channel = await self.bot.fetch_channel(channel_id)
            except Exception as e:
                logger.error(f"Failed to fetch announcement channel {channel_id}: {e}")
                return

        today_str = now_wib.strftime("%Y-%m-%d")
        scheduled_dt = f"{today_str} {countdown_time}"

        try:
            days_left, _ = calculate_countdown(target_date_str, now_wib.date())
        except ValueError:
            logger.error("Invalid target_date format in database settings.")
            return

        is_monday = (now_wib.weekday() == 0)
        is_milestone = days_left in MILESTONES

        if is_monday:
            event_type = "countdown_weekly"
            if db.is_event_logged(event_type, today_str, scheduled_dt):
                return

            embed = get_countdown_embed(days_left, target_date_str, is_milestone=is_milestone, is_weekly=True)
            try:
                await channel.send(embed=embed)
                db.log_event(event_type, today_str, scheduled_dt)
                logger.info(f"Weekly milestone announcement sent for {today_str} (H-{days_left})")
            except Exception as e:
                logger.error(f"Error sending weekly countdown: {e}")
        else:
            event_type = "countdown_daily"
            if db.is_event_logged(event_type, today_str, scheduled_dt):
                return

            embed = get_countdown_embed(days_left, target_date_str, is_milestone=is_milestone, is_weekly=False)
            try:
                await channel.send(embed=embed)
                db.log_event(event_type, today_str, scheduled_dt)
                logger.info(f"Daily countdown announcement sent for {today_str} (H-{days_left})")
            except Exception as e:
                logger.error(f"Error sending daily countdown: {e}")

    @countdown_loop.before_loop
    async def before_countdown_loop(self):
        await self.bot.wait_until_ready()

async def setup(bot: commands.Bot):
    await bot.add_cog(CountdownCog(bot))
