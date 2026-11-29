import logging
from datetime import datetime, timedelta, date
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands, tasks

import config
from database import db
from utils.embeds import (
    get_prep_reminder_embed,
    get_ongoing_session_embed,
    get_daily_target_reminder_embed,
    get_session_finished_prompt_embed
)
from utils.scheduler import (
    get_effective_schedules,
    get_ongoing_and_next_session,
    parse_time_str,
    get_now_wib,
    get_today_wib,
    verify_admin_channel
)

logger = logging.getLogger("remin.reminder")

class ReminderCog(commands.Cog, name="Reminder"):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.reminder_loop.start()

    def cog_unload(self):
        self.reminder_loop.cancel()

    # ==========================================================================
    # ADMINISTRATOR SLASH COMMANDS (Restricted to dedicated admin channel)
    # ==========================================================================

    @app_commands.command(
        name="setreminder",
        description="[Admin] Atur konfigurasi waktu pengingat belajar dan target harian."
    )
    @app_commands.describe(
        setting_type="Pilih jenis pengaturan pengingat",
        value="Waktu target harian format HH:MM (contoh: 20:00) ATAU menit persiapan (contoh: 15)"
    )
    @app_commands.choices(setting_type=[
        app_commands.Choice(name="Waktu Pengingat Target Harian (HH:MM)", value="daily_target_time"),
        app_commands.Choice(name="Waktu Persiapan Sebelum Sesi (Menit)", value="prep_minutes"),
    ])
    @app_commands.default_permissions(administrator=True)
    async def set_reminder(
        self,
        interaction: discord.Interaction,
        setting_type: app_commands.Choice[str],
        value: str
    ):
        """Allows administrators to configure reminder times dynamically."""
        if not interaction.guild or not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Anda memerlukan izin Administrator di server untuk menggunakan perintah ini.", ephemeral=True)
            return

        if not await verify_admin_channel(interaction):
            return

        val_clean = value.strip()
        if setting_type.value == "daily_target_time":
            t = parse_time_str(val_clean)
            if not t:
                await interaction.response.send_message("❌ Format waktu tidak valid. Gunakan format `HH:MM` (contoh: `20:00`).", ephemeral=True)
                return
            formatted_time = t.strftime("%H:%M")
            db.set_setting("daily_reminder_time", formatted_time)
            await interaction.response.send_message(
                f"✅ **Waktu Pengingat Target Harian** berhasil diatur ke `{formatted_time} WIB`.",
                ephemeral=False
            )
        elif setting_type.value == "prep_minutes":
            try:
                minutes = int(val_clean)
                if minutes <= 0 or minutes > 120:
                    raise ValueError()
            except ValueError:
                await interaction.response.send_message("❌ Menit persiapan harus berupa angka antara 1 sampai 120 (contoh: 15).", ephemeral=True)
                return
            db.set_setting("prep_reminder_minutes", str(minutes))
            await interaction.response.send_message(
                f"✅ **Pengingat Persiapan Sesi** berhasil diatur ke **{minutes} menit** sebelum sesi belajar dimulai.",
                ephemeral=False
            )

    # ==========================================================================
    # BACKGROUND REMINDER SCHEDULER
    # ==========================================================================

    @tasks.loop(minutes=1)
    async def reminder_loop(self):
        """
        Runs every minute to evaluate:
        1. Preparation Reminders (15 minutes prior)
        2. Automated Ongoing Session Broadcast (in announcement channel)
        3. Post-Session Completion Host Prompt (in admin channel)
        4. Daily Target Reminders (daily evening check-in)
        """
        channel_id_str = db.get_setting("channel_id")
        if not channel_id_str:
            return

        try:
            channel_id = int(channel_id_str)
        except ValueError:
            return

        now_wib = get_now_wib()
        today = now_wib.date()
        today_str = today.strftime("%Y-%m-%d")
        current_time_str = now_wib.strftime("%H:%M")
        current_time_obj = now_wib.time()

        channel = self.bot.get_channel(channel_id)
        if channel is None:
            try:
                channel = await self.bot.fetch_channel(channel_id)
            except Exception as e:
                logger.error(f"Failed to fetch announcement channel {channel_id}: {e}")
                return

        # Fetch today's effective schedules (respecting daily override priority)
        schedules, is_override = get_effective_schedules(today)
        prep_offset_min = int(db.get_setting("prep_reminder_minutes", "15"))

        # --- 1, 2, & 3: Process Schedule Lifecycle ---
        for session in schedules:
            start_str = session["start_time"]
            end_str = session["end_time"]
            subject = session["subject"]
            desc = session.get("description")
            session_ref = f"{'daily' if is_override else 'weekly'}_{session['id']}"

            try:
                t_parsed = datetime.strptime(start_str, "%H:%M").time()
                t_end_parsed = datetime.strptime(end_str, "%H:%M").time()
                session_start_dt = datetime.combine(today, t_parsed).replace(tzinfo=config.BOT_TIMEZONE)
            except ValueError:
                continue

            # 1. Preparation Reminder (e.g. 15 minutes before start)
            prep_target_dt = session_start_dt - timedelta(minutes=prep_offset_min)
            if now_wib.strftime("%Y-%m-%d %H:%M") == prep_target_dt.strftime("%Y-%m-%d %H:%M"):
                event_type = "reminder_prep"
                sched_key = prep_target_dt.strftime("%Y-%m-%d %H:%M")
                if not db.is_event_logged(event_type, session_ref, sched_key):
                    embed = get_prep_reminder_embed(
                        subject=subject,
                        start_time=start_str,
                        end_time=end_str,
                        description=desc,
                        minutes_before=prep_offset_min
                    )
                    try:
                        await channel.send(embed=embed)
                        db.log_event(event_type, session_ref, sched_key)
                        logger.info(f"Preparation reminder sent for session #{session['id']} ({subject})")
                    except Exception as e:
                        logger.error(f"Error sending prep reminder: {e}")

            # 2. Automated Ongoing Session Announcement in Announcement Channel
            is_active_window = (current_time_str == start_str) or (t_parsed <= current_time_obj <= t_end_parsed)
            if is_active_window:
                event_type = "reminder_start"
                sched_key = f"{today_str} {start_str}"
                if not db.is_event_logged(event_type, session_ref, sched_key):
                    _, next_s = get_ongoing_and_next_session(now_wib)
                    embed = get_ongoing_session_embed(ongoing=session, next_session=next_s, is_automated=True)
                    try:
                        await channel.send(embed=embed)
                        db.log_event(event_type, session_ref, sched_key)
                        logger.info(f"Automated ongoing session announcement broadcasted for #{session['id']} ({subject})")
                    except Exception as e:
                        logger.error(f"Error broadcasting ongoing session: {e}")

            # 3. Post-Session Completion Host Prompt in Admin Channel
            if current_time_str == end_str:
                event_type = "prompt_session_log"
                sched_key = f"{today_str} {end_str}"
                if not db.is_event_logged(event_type, session_ref, sched_key):
                    admin_ch_id_str = db.get_setting("admin_channel_id")
                    target_ch_id = int(admin_ch_id_str) if admin_ch_id_str else channel_id
                    admin_ch = self.bot.get_channel(target_ch_id)
                    if admin_ch is None:
                        try:
                            admin_ch = await self.bot.fetch_channel(target_ch_id)
                        except Exception:
                            admin_ch = None

                    if admin_ch:
                        prompt_embed = get_session_finished_prompt_embed(
                            subject=subject,
                            start_time=start_str,
                            end_time=end_str
                        )
                        try:
                            await admin_ch.send(embed=prompt_embed)
                            db.log_event(event_type, session_ref, sched_key)
                            logger.info(f"Session finished prompt sent to host for #{session['id']} ({subject})")
                        except Exception as e:
                            logger.error(f"Error sending session finished prompt: {e}")

        # --- 4: Daily Target Reminder ---
        daily_target_time = db.get_setting("daily_reminder_time", "20:00")
        if current_time_str == daily_target_time:
            event_type = "reminder_target"
            sched_key = f"{today_str} {daily_target_time}"
            if not db.is_event_logged(event_type, today_str, sched_key):
                embed = get_daily_target_reminder_embed()
                try:
                    await channel.send(embed=embed)
                    db.log_event(event_type, today_str, sched_key)
                    logger.info(f"Daily target reminder sent for {today_str}")
                except Exception as e:
                    logger.error(f"Error sending daily target reminder: {e}")

    @reminder_loop.before_loop
    async def before_reminder_loop(self):
        await self.bot.wait_until_ready()

async def setup(bot: commands.Bot):
    await bot.add_cog(ReminderCog(bot))
