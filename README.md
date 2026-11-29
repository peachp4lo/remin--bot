# Remin — UTBK Assistant Discord Bot

**Remin** adalah bot Discord asisten belajar otomatis yang didesain khusus untuk mendukung komunitas pejuang UTBK. Dibangun dengan fokus pada *clean architecture*, keandalan tinggi, penggunaan memori minimal, dan kemudahan pemeliharaan (*beginner-friendly*).

Seluruh sistem beroperasi dalam zona waktu **Asia/Jakarta (WIB, UTC+7)**.

---

## 🌟 Fitur Utama

1. **Sistem Hitung Mundur UTBK (Countdown System)**
   - **Daily Countdown**: Pengumuman hitung mundur otomatis setiap hari pada jam yang dapat dikonfigurasi (default: `06:00 WIB`) lengkap dengan sisa hari dan kutipan motivasi belajar.
   - **Weekly Milestone**: Pengumuman mingguan setiap hari Senin yang menyoroti milestone krusial: `150, 100, 75, 50, 30, 14, 7, dan 1 hari lagi`.
   - **Pencegahan Duplikasi**: Setiap pengumuman dicatat dalam tabel `sent_logs` SQLite dengan *unique constraint* sehingga pesan tidak akan pernah terkirim dua kali meskipun bot di-restart.

2. **Sistem Jadwal Belajar (Study Schedule System)**
   - **Weekly Schedule**: Jadwal rutin mingguan dari Senin sampai Minggu dengan mata pelajaran, jam mulai, jam selesai, dan deskripsi.
   - **Daily Override**: Jadwal khusus untuk tanggal tertentu (contoh: Tryout Akbar, Libur Nasional). Override ini otomatis menggantikan dan membatalkan jadwal mingguan pada tanggal tersebut untuk mencegah konflik.
   - **Multi-session Support**: Mendukung beberapa sesi belajar dalam satu hari.
   - **Pengumuman Pagi Otomatis**: Menyiarkan jadwal belajar hari ini setiap pagi (default: `07:00 WIB`).

3. **Sistem Pengingat (Reminder System)**
   - **Pengingat Persiapan (Preparation Reminder)**: Otomatis dikirim **15 menit** sebelum sesi belajar dimulai agar anggota menyiapkan alat tulis, catatan, dan fokus.
   - **Siaran Sesi Berlangsung (Ongoing Session Broadcast)**: Otomatis disiarkan ke channel pengumuman saat sesi dimulai dengan status hijau `🟢 SESI BELAJAR SEDANG BERLANGSUNG`.
   - **Pengingat Target Harian (Daily Target Reminder)**: Pengingat evaluasi belajar harian setiap malam (default: `20:00 WIB`).

4. **Jurnal Belajar & Pencarian Tag (Past Sessions & Reminting)**
   - **Prompt Otomatis Pasca-Sesi**: Saat sesi berakhir, Remin otomatis mengingatkan Host di channel admin untuk mengisi rangkuman materi.
   - **Log Materi & Tag**: Host mencatat topik dan tag materi (`/logsession`).
   - **Publikasi Otomatis**: Catatan materi otomatis diterbitkan ke channel pengumuman.
   - **Pencarian Tag (`/remin <tag>`)**: Anggota dapat mencari kembali catatan materi yang pernah dipelajari di masa lalu menggunakan kata kunci atau tag topik (contoh: `/remin tag:aljabar`).

5. **Channel Khusus Pengaturan & Akses General Chat**
   - **Dedicated Setup Channel (`/setadminchannel`)**: Perintah konfigurasi administrator hanya dapat dijalankan di channel khusus (contoh: `#remin-settings`) agar tidak mengotori channel utama.
   - **General Chat Friendly**: Anggota biasa dapat menggunakan perintah publik (`/ping`, `/countdown`, `/today`, `/schedule`, `/now`, `/remin`) di channel mana saja (termasuk `#general-chat`).

---

## 📋 Daftar Perintah Slash (Slash Commands)

### Perintah Publik (Dapat Digunakan Seluruh Anggota di Channel Mana Saja)
| Perintah | Deskripsi |
| :--- | :--- |
| `/ping` | Cek ketersediaan bot dan latensi gateway Discord (ms). |
| `/countdown` | Tampilkan sisa hari menuju UTBK dan kata motivasi. |
| `/now` | Tampilkan sesi belajar yang sedang aktif saat ini dan sesi berikutnya. |
| `/today` | Tampilkan daftar sesi belajar untuk hari ini (termasuk override). |
| `/schedule` | Tampilkan jadwal belajar rutin mingguan (Senin - Minggu). |
| `/remin <tag>` | Cari materi belajar yang pernah dibahas berdasarkan tag atau topik. |

### Perintah Administrator (Wajib Izin Admin & Channel Khusus Pengaturan)
| Perintah | Deskripsi |
| :--- | :--- |
| `/setcountdown <YYYY-MM-DD>` | Atur tanggal pelaksanaan target UTBK. |
| `/setchannel <#channel>` | Atur text channel untuk siaran pengumuman otomatis. |
| `/setadminchannel <#channel>` | Kunci seluruh perintah admin ke channel setup khusus ini. |
| `/setreminder <tipe> <nilai>` | Atur jam target harian (`HH:MM`) atau menit persiapan (`15`). |
| `/addschedule <tipe> ...` | Tambah jadwal baru (Weekly atau Daily Override). |
| `/editschedule <tipe> <id> ...` | Edit jadwal belajar yang sudah ada berdasarkan ID. |
| `/deleteschedule <tipe> <id>` | Hapus jadwal belajar berdasarkan ID. |
| `/logsession ...` | Simpan riwayat materi sesi belajar yang selesai beserta tags. |
| `/deletelog <id>` | Hapus catatan riwayat belajar berdasarkan ID. |

---

## 🗄️ Struktur Database SQLite (`database/study_data.db`)

Remin menggunakan SQLite lokal yang otomatis diinisialisasi saat bot pertama kali dijalankan:

1. **`settings`**: Pasangan `key`-`value` konfigurasi bot (`target_date`, `channel_id`, `admin_channel_id`, `countdown_time`, `schedule_announcement_time`, `daily_reminder_time`, `prep_reminder_minutes`).
2. **`weekly_schedule`**: Jadwal rutin mingguan (`weekday` 0=Senin s/d 6=Minggu, `subject`, `start_time`, `end_time`, `description`, `is_active`).
3. **`daily_schedule`**: Jadwal khusus/override per tanggal (`schedule_date`, `subject`, `start_time`, `end_time`, `description`, `is_active`).
4. **`past_sessions`**: Memori riwayat belajar (`session_date`, `subject`, `description`, `tags`, `created_by`, `created_at`).
5. **`sent_logs`**: Rekaman log siaran dengan constraint `UNIQUE(event_type, reference_id, scheduled_datetime)` untuk garansi 100% bebas duplikasi.

---

## 🚀 Panduan Instalasi & Menjalankan Lokal (Windows)

### 1. Prasyarat
- Python 3.11 atau lebih baru
- Akun Discord & Bot Token dari [Discord Developer Portal](https://discord.com/developers/applications)

### 2. Setup Virtual Environment & Dependencies
Buka PowerShell di folder project:
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Konfigurasi File `.env`
Salin template `.env.example` menjadi `.env`:
```powershell
Copy-Item .env.example .env
```
Isi variabel berikut:
```env
DISCORD_TOKEN=your_bot_token_here
DEV_GUILD_ID=your_test_server_id_here
```
*(Catatan: Mengisi `DEV_GUILD_ID` membuat slash command langsung tersinkronisasi instan dalam hitungan detik).*

### 4. Jalankan Bot
- **Manual (Development):**
  ```powershell
  .\venv\Scripts\python.exe main.py
  ```
- **Satu Klik dengan Auto-Restart (Windows):**
  Klik ganda file [run_bot.bat](file:///c:/Ale's%20Project/Discord/Remin/run_bot.bat). File ini akan otomatis me-restart bot jika terjadi crash jaringan atau error.

---

## ☁️ Panduan Hosting & Deployment 24/7

### Opsi A: Docker & Docker Compose (Direkomendasikan)
Remin sudah dilengkapi `Dockerfile` dan `docker-compose.yml` dengan volume mounting persisten agar database SQLite tidak terhapus saat container restart.

```bash
# Build dan jalankan di background
docker compose up -d --build

# Cek logs
docker compose logs -f
```

### Opsi B: Linux VPS (Ubuntu / Debian dengan systemd)
1. Clone project ke VPS:
   ```bash
   git clone <repo_url> /home/ubuntu/Remin
   cd /home/ubuntu/Remin
   python3 -m venv venv
   ./venv/bin/pip install -r requirements.txt
   ```
2. Buat file `.env` di server.
3. Pasang systemd service:
   ```bash
   sudo cp remin.service /etc/systemd/system/remin.service
   sudo systemctl daemon-reload
   sudo systemctl enable remin
   sudo systemctl start remin
   ```
4. Cek status bot:
   ```bash
   sudo systemctl status remin
   journalctl -u remin -f
   ```

### Opsi C: Cloud PaaS (Railway / Render / Fly.io)
1. Push kode ke repository GitHub pribadi.
2. Hubungkan ke Railway atau Render.
3. Tambahkan environment variable `DISCORD_TOKEN`.
4. **Penting**: Tambahkan Persistent Volume dan mount ke direktori `/app/database` agar data jadwal dan log tidak hilang saat redeploy.

---

## 🧪 Menjalankan Unit & Integration Test

Seluruh modul dilengkapi test suite otomatis:

```powershell
# Test Database CRUD & Constraints
.\venv\Scripts\python.exe test_db.py

# Test Countdown & Milestone
.\venv\Scripts\python.exe test_countdown.py

# Test Jadwal & Prioritas Override
.\venv\Scripts\python.exe test_schedule.py

# Test Reminder & Offset Waktu
.\venv\Scripts\python.exe test_reminder.py

# Test Fitur Baru (Ongoing, Tag Search, Admin Channel)
.\venv\Scripts\python.exe test_new_features.py

# Test Integrasi Menyeluruh (End-to-End)
.\venv\Scripts\python.exe test_integration.py
```

---

## 🛡️ Desain Keamanan & Keandalan
- **Token Isolation**: Token bot dibaca murni melalui variabel environment `.env` dan tidak pernah di-hardcode.
- **Fail-Safe Scheduling**: Menggunakan `tasks.loop` asinkron native dari `discord.py` yang tidak memblokir event loop.
- **Graceful Error Handling**: Error handler global menangani kegagalan eksekusi dan merespons dengan pesan yang ramah kepada pengguna.
- **Data Persistence**: Menggunakan SQLite ACID compliant dengan row factory `sqlite3.Row` yang aman dan efisien untuk komputer lokal maupun server hosting.
