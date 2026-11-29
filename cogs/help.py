import logging
import discord
from discord import app_commands
from discord.ext import commands

logger = logging.getLogger("remin.help")

class HelpCog(commands.Cog, name="Help"):
    """Cog yang menyediakan perintah `/help` untuk menampilkan semua slash command Remin."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="help", description="Tampilkan daftar semua slash command Remin.")
    async def help(self, interaction: discord.Interaction):
        """Mengirim embed yang berisi nama & deskripsi setiap slash command top‑level.
        Daftar dihasilkan secara dinamis dari ``self.bot.tree.get_commands()`` sehingga
        setiap command yang ditambahkan di cog lain otomatis muncul di sini.
        """
        commands = self.bot.tree.get_commands()
        embed = discord.Embed(
            title="📖 Daftar Slash Command Remin",
            description="Gunakan perintah di server Discord kamu.",
            color=0x00FFAA,
        )
        for cmd in commands:
            # Hanya tampilkan perintah yang bukan khusus admin
            # Banyak admin command ditandai dengan default_permissions.administrator=True
            # atau deskripsi yang diawali dengan "[Admin]". Kami menyaring keduanya.
            if getattr(cmd, "default_permissions", None) and getattr(cmd.default_permissions, "administrator", False):
                continue
            if isinstance(cmd, app_commands.Command) and cmd.description and cmd.description.startswith("[Admin]"):
                continue
            if isinstance(cmd, app_commands.Command):
                name = f"/{cmd.name}"
                desc = cmd.description or "Tidak ada deskripsi"
                embed.add_field(name=name, value=desc, inline=False)
            # Hanya menampilkan command tingkat atas (bukan grup/sub‑command)
        await interaction.response.send_message(embed=embed, ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(HelpCog(bot))
