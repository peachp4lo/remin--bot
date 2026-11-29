import random
from datetime import datetime, date
from typing import List, Dict, Any, Optional
import discord
import config

MOTIVATIONAL_QUOTES = [
    "Konsistensi kecil setiap hari akan menghasilkan lompatan besar di hari ujian.",
    "Bukan tentang seberapa cepat kamu paham, tapi seberapa gigih kamu bertahan mencoba.",
    "Setiap latihan soal yang kamu kerjakan hari ini adalah langkah mendekati PTN impianmu.",
    "Rasa lelah saat belajar sifatnya sementara, tapi bangga lolos UTBK bertahan selamanya.",
    "Fokus pada proses belajar hari ini, biarkan hasil terbaik menjadi buah dari ikhtiarmu.",
    "Jangan biarkan rasa malas hari ini mencuri impian masa depanmu. Semangat!",
    "Belajar dengan tenang dan teratur. Kamu lebih mampu dari yang kamu bayangkan.",
    "Persiapan matang mengalahkan rasa cemas. Ayo taklukkan target belajarmu!"
]

MILESTONES = [150, 100, 75, 50, 30, 14, 7, 1]

INDONESIAN_DAYS = {
    0: "Senin",
    1: "Selasa",
    2: "Rabu",
    3: "Kamis",
    4: "Jumat",
    5: "Sabtu",
    6: "Minggu"
}

INDONESIAN_MONTHS = {
    1: "Januari", 2: "Februari", 3: "Maret", 4: "April",
    5: "Mei", 6: "Juni", 7: "Juli", 8: "Agustus",
    9: "September", 10: "Oktober", 11: "November", 12: "Desember"
}

def format_date_id(d: date) -> str:
    """Format date to Indonesian readable string: 'Senin, 15 April 2027'."""
    day_name = INDONESIAN_DAYS.get(d.weekday(), "")
    month_name = INDONESIAN_MONTHS.get(d.month, "")
    return f"{day_name}, {d.day} {month_name} {d.year}"

def get_countdown_embed(
    days_left: int,
    target_date_str: str,
    is_milestone: bool = False,
    is_weekly: bool = False
) -> discord.Embed:
    """Creates a polished Discord embed for daily countdown or weekly milestones."""
    if days_left <= 7:
        color = 0xE74C3C  # Red (Critical)
    elif days_left <= 30:
        color = 0xE67E22  # Orange (Warning)
    elif is_milestone:
        color = 0xF1C40F  # Gold (Milestone)
    else:
        color = 0x3498DB  # Blue (Standard)

    if is_milestone:
        title = f"🚨 MILESTONE UTBK: H-{days_left} HARI LAGI! 🚨"
    elif is_weekly:
        title = f"📅 REKAP SENIN: Hitung Mundur UTBK (H-{days_left})"
    else:
        title = "⏳ Hitung Mundur UTBK"

    quote = random.choice(MOTIVATIONAL_QUOTES)

    embed = discord.Embed(
        title=title,
        color=color,
        timestamp=datetime.now(config.BOT_TIMEZONE)
    )

    if days_left > 0:
        embed.add_field(
            name="Sisa Waktu",
            value=f"**{days_left}** hari lagi menuju UTBK!",
            inline=True
        )
    elif days_left == 0:
        embed.add_field(
            name="Hari Ini Hari H!",
            value="🎉 **HARI UJIAN UTBK TELAH TIBA!** Berikan performa terbaikmu!",
            inline=False
        )
    else:
        embed.add_field(
            name="Status Ujian",
            value=f"UTBK telah berlangsung **{abs(days_left)}** hari yang lalu.",
            inline=False
        )

    embed.add_field(
        name="Target Tanggal",
        value=f"🗓️ `{target_date_str}`",
        inline=True
    )

    embed.add_field(
        name="Pesan Motivasi",
        value=f"> *\"{quote}\"*",
        inline=False
    )

    embed.set_footer(text="Remin • UTBK Assistant | Asia/Jakarta (WIB)")
    return embed

def get_today_schedule_embed(
    schedules: List[Dict[str, Any]],
    target_date: date,
    is_override: bool = False
) -> discord.Embed:
    """Creates an embed displaying the study schedule for today."""
    date_formatted = format_date_id(target_date)
    
    if is_override:
        title = "📌 Jadwal Belajar Hari Ini (Jadwal Khusus / Override)"
        color = 0x9B59B6  # Purple for override
    else:
        title = "📖 Jadwal Belajar Hari Ini"
        color = 0x2ECC71  # Green for regular

    embed = discord.Embed(
        title=title,
        description=f"🗓️ **{date_formatted}**",
        color=color,
        timestamp=datetime.now(config.BOT_TIMEZONE)
    )

    if not schedules:
        embed.add_field(
            name="Tidak Ada Sesi Belajar",
            value="Hari ini tidak ada sesi belajar bersama yang terjadwal. Manfaatkan waktu untuk istirahat atau mengulang materi mandiri! ✨",
            inline=False
        )
    else:
        for idx, s in enumerate(schedules, 1):
            desc = f"\n> {s['description']}" if s.get('description') else ""
            embed.add_field(
                name=f"{idx}. {s['subject']} [ID: #{s['id']}]",
                value=f"⏰ `{s['start_time']} - {s['end_time']} WIB`{desc}",
                inline=False
            )

    embed.set_footer(text="Remin • UTBK Assistant | Gunakan /today untuk cek jadwal")
    return embed

def get_weekly_schedule_embed(weekly_schedules: List[Dict[str, Any]]) -> discord.Embed:
    """Creates an embed displaying all recurring weekly schedules grouped by day."""
    embed = discord.Embed(
        title="🗓️ Jadwal Belajar Mingguan UTBK",
        description="Berikut adalah jadwal belajar rutin mingguan komunitas:",
        color=0x3498DB,
        timestamp=datetime.now(config.BOT_TIMEZONE)
    )

    schedules_by_day: Dict[int, List[Dict[str, Any]]] = {i: [] for i in range(7)}
    for s in weekly_schedules:
        w = s["weekday"]
        if w in schedules_by_day:
            schedules_by_day[w].append(s)

    has_any = False
    for weekday in range(7):
        day_name = INDONESIAN_DAYS[weekday]
        day_sessions = schedules_by_day[weekday]
        if day_sessions:
            has_any = True
            lines = []
            for s in day_sessions:
                desc = f" - *{s['description']}*" if s.get('description') else ""
                lines.append(f"• `[ID: #{s['id']}]` **{s['start_time']} - {s['end_time']} WIB**: {s['subject']}{desc}")
            embed.add_field(name=f"📅 {day_name}", value="\n".join(lines), inline=False)
        else:
            embed.add_field(name=f"📅 {day_name}", value="*Tidak ada sesi*", inline=True)

    if not has_any:
        embed.description = "Belum ada jadwal mingguan yang ditambahkan. Gunakan `/addschedule` untuk menambahkan."

    embed.set_footer(text="Remin • UTBK Assistant | Gunakan /schedule untuk melihat jadwal mingguan")
    return embed

# ==============================================================================
# ONGOING SESSIONS EMBED
# ==============================================================================

def get_ongoing_session_embed(
    ongoing: Optional[Dict[str, Any]],
    next_session: Optional[Dict[str, Any]] = None,
    is_automated: bool = False
) -> discord.Embed:
    """
    Embed showing current ongoing study session and next upcoming session.
    Can be used both for /now slash command and automated broadcast to announcement channel.
    """
    if ongoing:
        if is_automated:
            title = "🟢 [PENGUMUMAN] SESI BELAJAR SEDANG BERLANGSUNG!"
            desc = "Sesi belajar bersama telah dimulai! Mari bergabung, jauhkan distraksi, dan maksimalkan fokus."
        else:
            title = "🟢 SESI BELAJAR SEDANG BERLANGSUNG"
            desc = "Saat ini ada sesi belajar bersama yang sedang aktif:"

        embed = discord.Embed(
            title=title,
            description=desc,
            color=0x2ECC71,  # Emerald Green
            timestamp=datetime.now(config.BOT_TIMEZONE)
        )
        embed.add_field(name="📚 Mata Pelajaran", value=f"**{ongoing['subject']}**", inline=True)
        embed.add_field(name="⏰ Durasi Sesi", value=f"`{ongoing['start_time']} - {ongoing['end_time']} WIB`", inline=True)
        if ongoing.get("description"):
            embed.add_field(name="📝 Topik / Catatan", value=ongoing["description"], inline=False)

        if is_automated:
            quote = random.choice(MOTIVATIONAL_QUOTES)
            embed.add_field(name="Semangat Belajar!", value=f"> *\"{quote}\"*", inline=False)
    else:
        embed = discord.Embed(
            title="⏸️ Tidak Ada Sesi Berlangsung",
            description="Saat ini tidak ada sesi belajar bersama yang sedang aktif.",
            color=0x95A5A6,  # Gray
            timestamp=datetime.now(config.BOT_TIMEZONE)
        )

    if next_session:
        next_desc = f" - *{next_session['description']}*" if next_session.get("description") else ""
        embed.add_field(
            name="⏭️ Sesi Belajar Berikutnya Hari Ini",
            value=f"• **{next_session['subject']}** (`{next_session['start_time']} - {next_session['end_time']} WIB`){next_desc}",
            inline=False
        )
    elif not ongoing:
        embed.add_field(
            name="Jadwal Hari Ini",
            value="Tidak ada sesi belajar lanjutan hari ini. Waktunya belajar mandiri atau beristirahat!",
            inline=False
        )

    footer_text = "Remin • UTBK Assistant | Pengumuman Otomatis Sesi Belajar" if is_automated else "Remin • UTBK Assistant | Gunakan /now untuk status terkini"
    embed.set_footer(text=footer_text)
    return embed

# ==============================================================================
# REMINDER & COMPLETION EMBEDS
# ==============================================================================

def get_prep_reminder_embed(
    subject: str,
    start_time: str,
    end_time: str,
    description: Optional[str] = None,
    minutes_before: int = 15
) -> discord.Embed:
    """Embed sent before a study session starts."""
    embed = discord.Embed(
        title=f"⏳ PENGINGAT: Sesi Belajar Dimulai {minutes_before} Menit Lagi!",
        description="Siapkan meja belajar, catatan, latihan soal, dan segelas air. Mari bersiap fokus!",
        color=0xF39C12,  # Amber/Orange
        timestamp=datetime.now(config.BOT_TIMEZONE)
    )
    embed.add_field(name="📚 Mata Pelajaran", value=f"**{subject}**", inline=True)
    embed.add_field(name="⏰ Waktu", value=f"`{start_time} - {end_time} WIB`", inline=True)
    if description:
        embed.add_field(name="📝 Materi / Info", value=description, inline=False)
    
    embed.set_footer(text="Remin • UTBK Assistant | Bersiaplah belajar bersama!")
    return embed

def get_start_reminder_embed(
    subject: str,
    start_time: str,
    end_time: str,
    description: Optional[str] = None
) -> discord.Embed:
    """Legacy helper forwarding to ongoing session embed."""
    ongoing_data = {
        "subject": subject,
        "start_time": start_time,
        "end_time": end_time,
        "description": description
    }
    return get_ongoing_session_embed(ongoing_data, is_automated=True)

def get_session_finished_prompt_embed(
    subject: str,
    start_time: str,
    end_time: str
) -> discord.Embed:
    """Prompt sent to the admin channel right after a session ends to remind the host to log it."""
    embed = discord.Embed(
        title="🏁 Sesi Belajar Telah Selesai!",
        description=(
            f"Sesi **{subject}** (`{start_time} - {end_time} WIB`) baru saja berakhir.\n\n"
            "🔔 **Host, silakan dokumentasikan materi belajar hari ini:**\n"
            f"Gunakan perintah berikut di channel ini:\n"
            f"```\n/logsession subject:{subject} tags:tag1, tag2 description:ringkasan\n```\n"
            "*(Setelah diisi, rangkuman materi akan otomatis dipublikasikan ke channel pengumuman untuk anggota)*"
        ),
        color=0x3498DB,  # Blue
        timestamp=datetime.now(config.BOT_TIMEZONE)
    )
    embed.set_footer(text="Remin • Pengingat Otomatis Pengisian Jurnal Belajar")
    return embed

def get_daily_target_reminder_embed() -> discord.Embed:
    """Embed sent every evening to remind members of their daily study targets."""
    embed = discord.Embed(
        title="🎯 PENGINGAT TARGET BELAJAR HARIAN",
        description=(
            "Malam telah tiba! Sudahkah kamu menuntaskan target belajar UTBK hari ini?\n\n"
            "📋 **Checklist Malam Ini:**\n"
            "• [ ] Evaluasi hasil latihan soal hari ini\n"
            "• [ ] Catat materi/konsep yang belum dipahami untuk dibahas lagi\n"
            "• [ ] Siapkan target dan materi untuk besok\n"
            "• [ ] Jangan begadang berlebihan, istirahat cukup sangat penting!"
        ),
        color=0x9B59B6,  # Purple
        timestamp=datetime.now(config.BOT_TIMEZONE)
    )
    quote = random.choice(MOTIVATIONAL_QUOTES)
    embed.add_field(name="Kata Penyemangat", value=f"> *\"{quote}\"*", inline=False)
    embed.set_footer(text="Remin • UTBK Assistant | Evaluasi harian kunci kemajuan")
    return embed

# ==============================================================================
# PAST SESSIONS (STUDY JOURNAL & TAGS) EMBEDS
# ==============================================================================

def get_past_sessions_embed(query_tag: str, sessions: List[Dict[str, Any]]) -> discord.Embed:
    """Embed displaying past study sessions retrieved by tag/keyword query."""
    clean_tag = query_tag.strip().lstrip('#')
    
    embed = discord.Embed(
        title=f"🧠 Catatan Belajar Remin: #{clean_tag}",
        color=0x3498DB,
        timestamp=datetime.now(config.BOT_TIMEZONE)
    )

    if not sessions:
        embed.description = f"Tidak ditemukan catatan sesi belajar yang berkaitan dengan tag/topik **`#{clean_tag}`**."
        embed.add_field(
            name="💡 Tips Pencarian",
            value="Coba gunakan kata kunci topik yang lebih umum (contoh: `matematika`, `tps`, `aljabar`, `silogisme`).",
            inline=False
        )
    else:
        embed.description = f"Ditemukan **{len(sessions)}** sesi belajar yang membahas topik terkait:"
        for idx, s in enumerate(sessions[:10], 1):
            date_str = s["session_date"]
            subject = s["subject"]
            tags_str = ", ".join([f"`#{t.strip()}`" for t in s["tags"].split(",") if t.strip()])
            desc = f"\n> {s['description']}" if s.get("description") else ""
            embed.add_field(
                name=f"{idx}. {subject} — {date_str} `[ID: #{s['id']}]`",
                value=f"🏷️ Tag: {tags_str}{desc}",
                inline=False
            )

    embed.set_footer(text="Remin • UTBK Assistant | Gunakan /remin <tag> untuk mencari materi")
    return embed

def get_session_logged_embed(
    session_id: int,
    session_date: str,
    subject: str,
    tags: str,
    description: Optional[str]
) -> discord.Embed:
    """Embed confirming a past session was recorded (shown to host)."""
    embed = discord.Embed(
        title="✅ Catatan Sesi Belajar Berhasil Disimpan!",
        color=0x2ECC71,
        timestamp=datetime.now(config.BOT_TIMEZONE)
    )
    embed.add_field(name="ID Catatan", value=f"`#{session_id}`", inline=True)
    embed.add_field(name="Tanggal", value=f"`{session_date}`", inline=True)
    embed.add_field(name="Mata Pelajaran", value=f"**{subject}**", inline=False)
    tags_formatted = ", ".join([f"`#{t.strip()}`" for t in tags.split(",") if t.strip()])
    embed.add_field(name="Tags Terdaftar", value=tags_formatted, inline=False)
    if description:
        embed.add_field(name="Deskripsi / Pembahasan", value=description, inline=False)

    embed.set_footer(text="Remin • Otomatis dipublikasikan ke channel pengumuman")
    return embed

def get_past_session_announcement_embed(
    session_id: int,
    session_date: str,
    subject: str,
    tags: str,
    description: Optional[str],
    logged_by: str
) -> discord.Embed:
    """Embed published to the announcement channel when the host logs a past session."""
    embed = discord.Embed(
        title="📖 [DOKUMENTASI BELAJAR] Materi Sesi Baru Tersimpan!",
        description="Sesi belajar telah selesai dan materi pembahasannya telah dicatat ke memori Remin.",
        color=0x2ECC71,  # Emerald Green
        timestamp=datetime.now(config.BOT_TIMEZONE)
    )
    embed.add_field(name="📚 Mata Pelajaran", value=f"**{subject}**", inline=True)
    embed.add_field(name="🗓️ Tanggal Sesi", value=f"`{session_date}`", inline=True)
    
    tags_formatted = ", ".join([f"`#{t.strip()}`" for t in tags.split(",") if t.strip()])
    embed.add_field(name="🏷️ Tag Materi", value=tags_formatted, inline=False)
    
    if description:
        embed.add_field(name="📝 Rangkuman & Pembahasan", value=description, inline=False)

    embed.add_field(name="✍️ Didokumentasikan Oleh", value=f"`{logged_by}`", inline=True)
    embed.add_field(
        name="💡 Lupa materi ini di masa depan?",
        value="Gunakan `/remin <tag>` di chat kapan saja untuk mencari kembali rangkuman ini!",
        inline=False
    )
    embed.set_footer(text=f"Remin • UTBK Assistant | ID Catatan #{session_id}")
    return embed
