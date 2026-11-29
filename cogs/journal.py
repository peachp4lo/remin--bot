import logging
from datetime import datetime
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands

import config
from database import db
from utils.embeds import (
    get_past_sessions_embed,
    get_session_logged_embed,
    get_past_session_announcement_embed
)
from utils.scheduler import get_today_wib, parse_date_str, verify_admin_channel

logger = logging.getLogger("remin.journal")

class JournalCog(commands.Cog, name="Journal"):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # ==========================================================================
    # PUBLIC SLASH COMMANDS (Available to all members in General Chat, etc.)
    # ==========================================================================

    @app_commands.command(
        name="remin",
        description="Cari materi dan catatan sesi belajar yang pernah dipelajari berdasarkan tag/topik."
    )
    @app_commands.describe(tag="Kata kunci atau tag materi yang dicari (Contoh: aljabar, silogisme, matriks)")
    async def remin(self, interaction: discord.Interaction, tag: str):
        """Allows members to search past study sessions using tags or topic keywords."""
        results = db.search_past_sessions_by_tag(tag)
        embed = get_past_sessions_embed(tag, results)
        await interaction.response.send_message(embed=embed)

    # ==========================================================================
    # ADMINISTRATOR / HOST SLASH COMMANDS (Restricted to dedicated admin channel)
    # ==========================================================================

    @app_commands.command(
        name="logsession",
        description="[Admin/Host] Simpan riwayat materi belajar. Otomatis terbit di channel pengumuman!"
    )
    @app_commands.describe(
        subject="Mata pelajaran / topik utama (Contoh: Penalaran Matematika)",
        tags="Daftar tag materi dipisahkan koma (Contoh: aljabar, persamaan kuadrat, tps)",
        session_date="Tanggal sesi format YYYY-MM-DD (Opsional, otomatis hari ini jika dikosongkan)",
        description="Ringkasan materi, tips, atau latihan soal yang dibahas (Opsional)"
    )
    @app_commands.default_permissions(administrator=True)
    async def log_session(
        self,
        interaction: discord.Interaction,
        subject: str,
        tags: str,
        session_date: Optional[str] = None,
        description: Optional[str] = None
    ):
        """Logs a completed study session and automatically broadcasts notes to announcement channel."""
        if not interaction.guild or not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Anda memerlukan izin Administrator untuk menggunakan perintah ini.", ephemeral=True)
            return

        if not await verify_admin_channel(interaction):
            return

        if session_date:
            parsed_d = parse_date_str(session_date)
            if not parsed_d:
                await interaction.response.send_message("❌ Format tanggal salah. Gunakan format `YYYY-MM-DD` (contoh: `2026-11-29`).", ephemeral=True)
                return
            final_date_str = parsed_d.strftime("%Y-%m-%d")
        else:
            final_date_str = get_today_wib().strftime("%Y-%m-%d")

        creator_name = interaction.user.display_name
        clean_subject = subject.strip()
        clean_tags = tags.strip()
        clean_desc = description.strip() if description else None

        session_id = db.add_past_session(
            session_date=final_date_str,
            subject=clean_subject,
            tags=clean_tags,
            description=clean_desc,
            created_by=creator_name
        )

        # 1. Response confirmation in admin channel
        embed_admin = get_session_logged_embed(
            session_id=session_id,
            session_date=final_date_str,
            subject=clean_subject,
            tags=clean_tags,
            description=clean_desc
        )
        await interaction.response.send_message(embed=embed_admin)

        # 2. Automated Output Broadcast to Announcement Channel (/setchannel)
        announcement_ch_str = db.get_setting("channel_id")
        if announcement_ch_str:
            try:
                announcement_ch_id = int(announcement_ch_str)
                # Avoid double posting if admin channel is the same channel
                if announcement_ch_id != interaction.channel_id:
                    announcement_ch = self.bot.get_channel(announcement_ch_id)
                    if announcement_ch is None:
                        announcement_ch = await self.bot.fetch_channel(announcement_ch_id)

                    if announcement_ch:
                        public_embed = get_past_session_announcement_embed(
                            session_id=session_id,
                            session_date=final_date_str,
                            subject=clean_subject,
                            tags=clean_tags,
                            description=clean_desc,
                            logged_by=creator_name
                        )
                        await announcement_ch.send(embed=public_embed)
                        logger.info(f"Broadcasted completed session log #{session_id} to announcement channel {announcement_ch_id}")
            except Exception as e:
                logger.error(f"Failed to broadcast session log to announcement channel: {e}")

    @app_commands.command(
        name="deletelog",
        description="[Admin] Hapus catatan riwayat belajar berdasarkan ID."
    )
    @app_commands.describe(log_id="ID catatan yang ingin dihapus (lihat di /remin)")
    @app_commands.default_permissions(administrator=True)
    async def delete_log(self, interaction: discord.Interaction, log_id: int):
        """Deletes a past session record."""
        if not interaction.guild or not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Anda memerlukan izin Administrator untuk menggunakan perintah ini.", ephemeral=True)
            return

        if not await verify_admin_channel(interaction):
            return

        if db.delete_past_session(log_id):
            await interaction.response.send_message(f"🗑️ Catatan riwayat belajar `[ID: #{log_id}]` telah dihapus.", ephemeral=True)
        else:
            await interaction.response.send_message(f"❌ Catatan dengan `[ID: #{log_id}]` tidak ditemukan.", ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(JournalCog(bot))
