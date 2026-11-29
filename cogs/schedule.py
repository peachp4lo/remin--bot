import logging
from datetime import datetime, date
from typing import Optional, List, Dict, Any

import discord
from discord import app_commands
from discord.ext import commands, tasks

import config
from database import db
from utils.embeds import (
    get_today_schedule_embed,
    get_weekly_schedule_embed,
    get_ongoing_session_embed,
    INDONESIAN_DAYS
)
from utils.scheduler import (
    DAY_MAP,
    parse_time_str,
    parse_date_str,
    get_now_wib,
    get_today_wib,
    get_effective_schedules,
    get_ongoing_and_next_session,
    verify_admin_channel
)

logger = logging.getLogger("remin.schedule")

class ScheduleCog(commands.Cog, name="Schedule"):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.schedule_announcement_loop.start()

    def cog_unload(self):
        self.schedule_announcement_loop.cancel()

    # ==========================================================================
    # PUBLIC SLASH COMMANDS (Available in General Chat and all channels)
    # ==========================================================================

    @app_commands.command(name="now", description="Tampilkan sesi belajar yang sedang berlangsung saat ini.")
    async def now(self, interaction: discord.Interaction):
        """Displays ongoing study session and next upcoming session."""
        ongoing, next_session = get_ongoing_and_next_session()
        embed = get_ongoing_session_embed(ongoing, next_session)
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="today", description="Tampilkan jadwal belajar untuk hari ini.")
    async def today(self, interaction: discord.Interaction):
        """Displays today's study schedule, applying daily overrides if present."""
        today_wib = get_today_wib()
        schedules, is_override = get_effective_schedules(today_wib)
        embed = get_today_schedule_embed(schedules, today_wib, is_override=is_override)
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="schedule", description="Tampilkan jadwal belajar rutin mingguan.")
    async def schedule(self, interaction: discord.Interaction):
        """Displays the entire recurring weekly study schedule."""
        weekly_schedules = db.get_weekly_schedules(active_only=True)
        embed = get_weekly_schedule_embed(weekly_schedules)
        await interaction.response.send_message(embed=embed)

    # ==========================================================================
    # ADMINISTRATOR SLASH COMMANDS (Restricted to dedicated admin channel)
    # ==========================================================================

    @app_commands.command(name="addschedule", description="[Admin] Tambah jadwal belajar rutin mingguan atau khusus harian.")
    @app_commands.describe(
        schedule_type="Pilih tipe: Weekly (Rutin Mingguan) atau Daily Override (Jadwal Khusus Tanggal Tertentu)",
        day_or_date="Hari (Senin-Minggu) untuk Weekly, atau Tanggal (YYYY-MM-DD) untuk Daily Override",
        subject="Mata pelajaran / topik belajar (Contoh: Penalaran Umum)",
        start_time="Waktu mulai format HH:MM (Contoh: 19:00)",
        end_time="Waktu selesai format HH:MM (Contoh: 20:30)",
        description="Deskripsi / materi tambahan (Opsional)"
    )
    @app_commands.choices(schedule_type=[
        app_commands.Choice(name="Weekly (Rutin Mingguan)", value="weekly"),
        app_commands.Choice(name="Daily Override (Jadwal Khusus)", value="daily"),
    ])
    @app_commands.default_permissions(administrator=True)
    async def add_schedule(
        self,
        interaction: discord.Interaction,
        schedule_type: app_commands.Choice[str],
        day_or_date: str,
        subject: str,
        start_time: str,
        end_time: str,
        description: Optional[str] = None
    ):
        """Adds a weekly recurring schedule or daily override schedule."""
        if not interaction.guild or not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Anda memerlukan izin Administrator di server untuk menggunakan perintah ini.", ephemeral=True)
            return

        if not await verify_admin_channel(interaction):
            return

        t_start = parse_time_str(start_time)
        t_end = parse_time_str(end_time)
        if not t_start or not t_end:
            await interaction.response.send_message("❌ Format waktu salah. Gunakan format 24-jam `HH:MM` (contoh: `19:00`).", ephemeral=True)
            return

        if t_end <= t_start:
            await interaction.response.send_message("❌ Waktu selesai (`end_time`) harus lebih lambat dari waktu mulai (`start_time`).", ephemeral=True)
            return

        clean_start = t_start.strftime("%H:%M")
        clean_end = t_end.strftime("%H:%M")

        if schedule_type.value == "weekly":
            day_clean = day_or_date.strip().lower()
            if day_clean not in DAY_MAP:
                await interaction.response.send_message(
                    "❌ Hari tidak valid. Gunakan nama hari bahasa Indonesia (Senin, Selasa, Rabu, Kamis, Jumat, Sabtu, Minggu).",
                    ephemeral=True
                )
                return
            weekday_idx = DAY_MAP[day_clean]
            schedule_id = db.add_weekly_schedule(
                weekday=weekday_idx,
                subject=subject.strip(),
                start_time=clean_start,
                end_time=clean_end,
                description=description.strip() if description else None
            )
            day_name = INDONESIAN_DAYS[weekday_idx]
            await interaction.response.send_message(
                f"✅ **Jadwal Mingguan Berhasil Ditambahkan!** `[ID: #{schedule_id}]`\n"
                f"📅 Hari: **{day_name}**\n"
                f"📚 Mapel: **{subject}**\n"
                f"⏰ Waktu: `{clean_start} - {clean_end} WIB`\n"
                f"📝 Info: {description or '-'}"
            )

        elif schedule_type.value == "daily":
            parsed_date = parse_date_str(day_or_date)
            if not parsed_date:
                await interaction.response.send_message(
                    "❌ Format tanggal salah untuk Daily Override. Gunakan `YYYY-MM-DD` (contoh: `2027-04-15`).",
                    ephemeral=True
                )
                return

            date_str = parsed_date.strftime("%Y-%m-%d")
            schedule_id = db.add_daily_schedule(
                schedule_date=date_str,
                subject=subject.strip(),
                start_time=clean_start,
                end_time=clean_end,
                description=description.strip() if description else None
            )
            await interaction.response.send_message(
                f"✅ **Jadwal Khusus (Override) Berhasil Ditambahkan!** `[ID: #{schedule_id}]`\n"
                f"🗓️ Tanggal: **{date_str}**\n"
                f"📚 Mapel: **{subject}**\n"
                f"⏰ Waktu: `{clean_start} - {clean_end} WIB`\n"
                f"📝 Info: {description or '-'}"
            )

    @app_commands.command(name="editschedule", description="[Admin] Edit jadwal belajar yang sudah ada berdasarkan ID.")
    @app_commands.describe(
        schedule_type="Pilih tipe: Weekly atau Daily Override",
        schedule_id="ID jadwal yang ingin diedit (lihat di /schedule atau /today)",
        subject="Mata pelajaran baru (Opsional)",
        start_time="Waktu mulai baru format HH:MM (Opsional)",
        end_time="Waktu selesai baru format HH:MM (Opsional)",
        day_or_date="Hari baru (Senin-Minggu) atau Tanggal baru (YYYY-MM-DD) (Opsional)",
        description="Deskripsi materi baru (Opsional)"
    )
    @app_commands.choices(schedule_type=[
        app_commands.Choice(name="Weekly (Rutin Mingguan)", value="weekly"),
        app_commands.Choice(name="Daily Override (Jadwal Khusus)", value="daily"),
    ])
    @app_commands.default_permissions(administrator=True)
    async def edit_schedule(
        self,
        interaction: discord.Interaction,
        schedule_type: app_commands.Choice[str],
        schedule_id: int,
        subject: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        day_or_date: Optional[str] = None,
        description: Optional[str] = None
    ):
        """Edits an existing weekly or daily schedule."""
        if not interaction.guild or not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Anda memerlukan izin Administrator di server untuk menggunakan perintah ini.", ephemeral=True)
            return

        if not await verify_admin_channel(interaction):
            return

        if schedule_type.value == "weekly":
            item = db.get_weekly_schedule_by_id(schedule_id)
        else:
            item = db.get_daily_schedule_by_id(schedule_id)

        if not item:
            await interaction.response.send_message(
                f"❌ Jadwal `{schedule_type.name}` dengan ID `#{schedule_id}` tidak ditemukan.",
                ephemeral=True
            )
            return

        final_start = item["start_time"]
        final_end = item["end_time"]

        if start_time:
            t = parse_time_str(start_time)
            if not t:
                await interaction.response.send_message("❌ Format waktu mulai salah (`HH:MM`).", ephemeral=True)
                return
            final_start = t.strftime("%H:%M")

        if end_time:
            t = parse_time_str(end_time)
            if not t:
                await interaction.response.send_message("❌ Format waktu selesai salah (`HH:MM`).", ephemeral=True)
                return
            final_end = t.strftime("%H:%M")

        if datetime.strptime(final_end, "%H:%M") <= datetime.strptime(final_start, "%H:%M"):
            await interaction.response.send_message("❌ Waktu selesai harus lebih lambat dari waktu mulai.", ephemeral=True)
            return

        if schedule_type.value == "weekly":
            new_weekday = None
            if day_or_date:
                clean_day = day_or_date.strip().lower()
                if clean_day not in DAY_MAP:
                    await interaction.response.send_message("❌ Nama hari tidak valid.", ephemeral=True)
                    return
                new_weekday = DAY_MAP[clean_day]

            db.update_weekly_schedule(
                schedule_id=schedule_id,
                weekday=new_weekday,
                subject=subject.strip() if subject else None,
                start_time=final_start,
                end_time=final_end,
                description=description.strip() if description else None
            )
        else:
            new_date = None
            if day_or_date:
                pd = parse_date_str(day_or_date)
                if not pd:
                    await interaction.response.send_message("❌ Format tanggal salah (`YYYY-MM-DD`).", ephemeral=True)
                    return
                new_date = pd.strftime("%Y-%m-%d")

            db.update_daily_schedule(
                schedule_id=schedule_id,
                schedule_date=new_date,
                subject=subject.strip() if subject else None,
                start_time=final_start,
                end_time=final_end,
                description=description.strip() if description else None
            )

        await interaction.response.send_message(
            f"✅ **Jadwal `[ID: #{schedule_id}]` berhasil diperbarui!**",
            ephemeral=False
        )

    @app_commands.command(name="deleteschedule", description="[Admin] Hapus jadwal belajar berdasarkan ID.")
    @app_commands.describe(
        schedule_type="Pilih tipe jadwal yang ingin dihapus",
        schedule_id="ID jadwal yang ingin dihapus"
    )
    @app_commands.choices(schedule_type=[
        app_commands.Choice(name="Weekly (Rutin Mingguan)", value="weekly"),
        app_commands.Choice(name="Daily Override (Jadwal Khusus)", value="daily"),
    ])
    @app_commands.default_permissions(administrator=True)
    async def delete_schedule(
        self,
        interaction: discord.Interaction,
        schedule_type: app_commands.Choice[str],
        schedule_id: int
    ):
        """Deletes a schedule by its ID."""
        if not interaction.guild or not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Anda memerlukan izin Administrator di server untuk menggunakan perintah ini.", ephemeral=True)
            return

        if not await verify_admin_channel(interaction):
            return

        if schedule_type.value == "weekly":
            success = db.delete_weekly_schedule(schedule_id)
        else:
            success = db.delete_daily_schedule(schedule_id)

        if success:
            await interaction.response.send_message(
                f"🗑️ Jadwal `{schedule_type.name}` dengan ID `#{schedule_id}` telah berhasil dihapus.",
                ephemeral=False
            )
        else:
            await interaction.response.send_message(
                f"❌ Jadwal `{schedule_type.name}` dengan ID `#{schedule_id}` tidak ditemukan.",
                ephemeral=True
            )

    # ==========================================================================
    # AUTOMATED DAILY SCHEDULE ANNOUNCEMENT
    # ==========================================================================

    @tasks.loop(minutes=1)
    async def schedule_announcement_loop(self):
        """Broadcasts today's schedule at configurable announcement time (default 07:00 WIB)."""
        channel_id_str = db.get_setting("channel_id")
        if not channel_id_str:
            return

        try:
            channel_id = int(channel_id_str)
        except ValueError:
            return

        now_wib = get_now_wib()
        announcement_time = db.get_setting("schedule_announcement_time", "07:00")
        current_time_str = now_wib.strftime("%H:%M")

        if current_time_str != announcement_time:
            return

        today_str = now_wib.strftime("%Y-%m-%d")
        scheduled_dt = f"{today_str} {announcement_time}"
        event_type = "schedule_daily"

        if db.is_event_logged(event_type, today_str, scheduled_dt):
            return

        channel = self.bot.get_channel(channel_id)
        if channel is None:
            try:
                channel = await self.bot.fetch_channel(channel_id)
            except Exception as e:
                logger.error(f"Failed to fetch announcement channel {channel_id}: {e}")
                return

        schedules, is_override = get_effective_schedules(now_wib.date())
        if schedules:
            embed = get_today_schedule_embed(schedules, now_wib.date(), is_override=is_override)
            try:
                await channel.send(embed=embed)
                db.log_event(event_type, today_str, scheduled_dt)
                logger.info(f"Daily schedule announcement broadcasted for {today_str}")
            except Exception as e:
                logger.error(f"Error broadcasting daily schedule: {e}")

    @schedule_announcement_loop.before_loop
    async def before_schedule_loop(self):
        await self.bot.wait_until_ready()

async def setup(bot: commands.Bot):
    await bot.add_cog(ScheduleCog(bot))
