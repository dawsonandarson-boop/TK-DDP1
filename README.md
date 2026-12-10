# Moodify — “rasa.”

> Dengarkan perasaanmu. Temukan lagu yang tepat.

Moodify adalah aplikasi web Flask untuk menemukan lagu berdasarkan perasaan, cerita, atau suasana hati. Antarmuka memakai nama **rasa.**, sedangkan **Moodify** adalah nama proyek/repository-nya.

Aplikasi ini bukan sekadar kotak pencarian. Ada dua jalur yang sengaja dipisahkan:

1. **Pencarian prompt** — pengguna menulis cerita bebas, lalu Moodify menerjemahkannya menjadi mood, aktivitas, energi, dan genre untuk mencari lagu lewat iTunes.
2. **Rekomendasi katalog** — cerita pengguna dicocokkan dengan katalog lokal yang sudah dikurasi, lalu setiap lagu diberi skor dan alasan yang bisa dilihat pengguna.

Pemisahan ini membuat hasil pencarian tetap luas dan selalu baru, sementara rekomendasi katalog tetap terkurasi dan transparan.

## Versi Online Vercel

Versi online: https://tk-ddp-1.vercel.app/

## Latar belakang masalah

Saat ingin menenangkan diri atau sedang bosan, banyak orang tahu *suasana* yang mereka cari, tetapi tidak tahu *lagu apa* yang cocok. Pencarian musik umumnya menuntut judul atau nama artis, sedangkan playlist umum belum tentu sesuai dengan kondisi saat itu. Akibatnya pengguna menghabiskan waktu memutar, melewati, dan mengganti lagu berulang kali.

**Pengguna sasaran:** orang yang mendengarkan musik untuk menemani aktivitas (belajar, olahraga, perjalanan, santai, tidur) atau untuk menenangkan diri.

**Dampak solusi:** pengguna cukup menulis perasaannya. Moodify menerjemahkannya menjadi mood, aktivitas, dan energi, lalu menampilkan lagu beserta alasan kecocokannya, sehingga proses mencari lagu diharapkan menjadi lebih singkat.

| Masalah | Jawaban Moodify |
|---|---|
| Tidak tahu judul atau artis yang dicari | Pencarian lewat cerita, bukan judul |
| Playlist umum terasa generik | Mood, aktivitas, dan energi dibaca dari cerita pengguna |
| Tidak tahu mengapa sebuah lagu direkomendasikan | Skor dan alasan kecocokan ditampilkan |

### Bukti dari survei

Kelompok menjalankan survei untuk memastikan masalah ini benar-benar dialami pengguna.

| Keterangan | Riset permasalahan tentang memilih lagu sesuai mood di masyarakat |
|---|---|
| Metode | Google Form |
| Jumlah responden | 15 |
| Karakteristik responden | Semua Usia |

Temuan utama:

- [Persentase responden yang kesulitan memilih lagu saat ingin tenang atau bosan adalah 80%]
- [Cara responden mencari lagu saat ini adalah mencari berdasarkan judul atau nama penyanyi]
- [Satu atau dua kutipan jawaban responden yang menggambarkan masalahnya adalah Bingung mau dengerin lagu apa / perlu rekomendasi dan Yah kadang harus ngeskip terus kalo ga nemu lagu yang cocok]

<!--
Link G form = https://docs.google.com/forms/d/e/1FAIpQLSfuxufO14_0Ee1XSy5BpHc2kL5ISYdcg63insZuqxFHFKJOKg/viewform?usp=sharing&ouid=115128082000961872448
-->


## Daftar isi

- [Latar belakang masalah](#latar-belakang-masalah)
- [Konsep aplikasi](#konsep-aplikasi)
- [Fitur utama](#fitur-utama)
- [Alur pengguna](#alur-pengguna)
- [Cara kerja](#cara-kerja)
- [Integrasi eksternal](#integrasi-eksternal)
- [Struktur folder](#struktur-folder)
- [Route aplikasi](#route-aplikasi)
- [Data katalog](#data-katalog)
- [Penyimpanan sesi](#penyimpanan-sesi)
- [Konfigurasi](#konfigurasi)
- [Menjalankan proyek](#menjalankan-proyek)
- [Pemeriksaan cepat](#pemeriksaan-cepat)
- [Batasan dan catatan](#batasan-dan-catatan)
- [Ide pengembangan](#ide-pengembangan)
- [Teknologi](#teknologi)
- [Anggota kelompok](#anggota-kelompok)

## Konsep aplikasi

### Satu pertanyaan, dua jawaban

| Aspek | Pencarian prompt | Rekomendasi katalog |
|---|---|---|
| Input | Cerita bebas atau pilihan mood cepat | Cerita yang lebih panjang |
| Sumber lagu | iTunes Search API (storefront Indonesia) | `data/songs.json` |
| Cara memilih | Parsing mood/aktivitas/genre + skor relevansi | Aturan skor mood, aktivitas, dan energi |
| Jumlah hasil | Maksimal 15 lagu | Seluruh katalog, diurutkan |
| Yang ditampilkan | Preview 30 detik, tautan dengar, detail | Skor dan alasan kecocokan |
| Butuh internet | Ya | Tidak, kecuali membuka detail |
| Cocok untuk | Eksplorasi lagu baru | Rekomendasi terkurasi dan mudah dijelaskan |

Hasil iTunes **tidak otomatis masuk katalog lokal**. Katalog diisi manual supaya kualitas dan data lagunya tetap terkontrol.

### Prinsip yang dijaga

- **Perasaan dulu, bukan judul.** Pengguna tidak perlu tahu nama lagu atau artisnya.
- **Transparan.** Halaman rekomendasi menunjukkan mood, energi, aktivitas, skor, dan alasan pemilihan lagu.
- **API opsional.** Aplikasi tetap berjalan tanpa Gemini atau YouTube API key.
- **Tanpa akun.** Favorit dan riwayat disimpan di sesi browser, bukan database pengguna.
- **Tetap ringan.** Hasil pencarian dan video di-cache agar tidak memanggil API berulang kali.

## Fitur utama

- **Pencarian lewat cerita/prompt**
  - Mengenali mood: sedih, senang, semangat, tenang, fokus, dan netral.
  - Mengenali aktivitas: belajar, olahraga, perjalanan, tidur, dan santai.
  - Mengenali genre yang disebut langsung: rohani/kristen, kpop, dangdut, jazz, akustik, rock, dan lofi.
  - Toleran terhadap salah ketik umum, misalnya `roahani` tetap dibaca sebagai `rohani`.
  - Menggabungkan beberapa query iTunes, lalu memberi skor, membuang duplikat, dan membatasi lagu per artis.
- **Pilihan mood cepat**
  - Chip “Rindu”, “Patah hati”, “Bahagia”, “Lelah”, dan “Jatuh cinta”.
  - Preview warna mood langsung berubah saat pengguna mengetik.
- **Rekomendasi dari katalog lokal**
  - Mood (bobot 50), aktivitas (bobot 30), dan energi (maksimal 20).
  - Setiap lagu mendapat alasan seperti “Mood cocok (sedih)” atau “Tingkat energi pas (3/10)”.
- **Katalog dan filter**
  - Filter berdasarkan teks, mood, dan aktivitas.
  - Saat filter aktif, Moodify juga menampilkan hasil iTunes sebagai pelengkap.
- **Halaman detail lagu**
  - Preview audio 30 detik dari iTunes jika tersedia.
  - Pemutar lagu penuh lewat YouTube embed.
  - Kutipan lirik singkat dari LRCLIB.
  - Pesan kecil sesuai mood.
  - Tombol favorit.
- **Favorit dan riwayat**
  - Favorit lagu katalog dan lagu iTunes disimpan terpisah.
  - Riwayat menyimpan cerita, mood/energi/aktivitas yang terdeteksi, dan tiga lagu teratas.
- **Tampilan**
  - Tema terang/gelap dengan preferensi sistem dan tombol manual.
  - Warna aksen berbeda untuk setiap mood.
  - Layout responsif dan label aksesibilitas pada kontrol utama.

## Alur pengguna

1. Pengguna membuka beranda dan menulis cerita, misalnya:
   > “Aku mau lagu buat nyetir malam.”
2. Moodify membaca cerita tersebut, menentukan mood `tenang`, aktivitas `perjalanan`, dan energi `rendah`.
3. Beberapa query iTunes dijalankan, hasilnya digabung dan diberi peringkat.
4. Halaman hasil menampilkan catatan “Kata kunci / Genre / Aktivitas / Energi / Mood” beserta 15 lagu.
5. Pengguna bisa:
   - memutar preview 30 detik,
   - membuka detail untuk memutar lagu penuh lewat YouTube,
   - menyimpan lagu ke favorit,
   - atau membuka halaman rekomendasi katalog untuk hasil yang lebih terkurasi.

## Cara kerja

### Arsitektur

```text
Browser
   │  form / link
   ▼
Flask route  (moodify/routes/main.py)
   │
   ├── search_service ──────────► iTunes Search API
   ├── recommendation_service ──► catalog_repository ──► data/songs.json
   ├── youtube_service ─────────► YouTube Data API / pencarian publik YouTube
   ├── lyrics_service ──────────► LRCLIB
   ├── motivation_service ──────► Gemini (opsional)
   └── session_repository ──────► cookie sesi Flask
   │
   ▼
Template + CSS  (templates/, static/css/style.css)
```

Route hanya mengatur alur request. Logika pencarian, rekomendasi, lirik, YouTube, dan pesan berada di folder `moodify/services/`. Akses data katalog dan sesi berada di `moodify/repositories/`.

### 1. Pencarian prompt

Alurnya ada di `moodify/services/search_service.py`:

```text
Prompt
  ↓ normalisasi huruf kecil + buang tanda baca
  ↓ deteksi mood, aktivitas, genre, energi
  ↓ ambil kata konkret (buang kata umum)
  ↓ susun maksimal 3 query iTunes
  ↓ ambil maksimal 25 hasil per query
  ↓ normalisasi data iTunes
  ↓ skor + deduplikasi + batas per artis
  ↓ 15 lagu terbaik
```

Urutan prioritas query:

1. Genre, jika pengguna menyebutkannya.
2. Kata konkret dari cerita, misalnya nama artis atau kata khusus.
3. Aktivitas, misalnya `lofi study` untuk belajar atau `rock indonesia` untuk olahraga.
4. Mood, misalnya `sad acoustic indonesia` atau `galau indonesia`.

Skor relevansi memakai aturan sederhana, bukan model machine learning:

| Sinyal | Pengaruh |
|---|---|
| Kata kunci ada di judul | +8 |
| Kata kunci ada di nama artis | +6 |
| Kata kunci ada di album/genre | +3 |
| Genre yang diminta cocok | +7 |
| Judul mengandung sinyal mood | +2 |
| Artis termasuk rekomendasi mood | +3, hanya jika tidak ada genre eksplisit |
| Aktivitas disebut di metadata | +1 |
| Terindikasi karaoke/cover/remix | −8 |
| Judul bertolak belakang dengan mood | −3 |
| Urutan awal iTunes | bonus kecil |

Setelah diberi skor, lagu dideduplikasi berdasarkan judul + artis. Umumnya satu artis dibatasi dua lagu, kecuali pengguna memang menyebut artis tersebut (maksimal enam lagu). Jika hasil unik belum mencapai 15, sisa slot diisi dari lagu yang sebelumnya ditahan.

Hasil pencarian di-cache selama **10 menit** dengan batas 128 entri per cache.

#### Peran Gemini

`GEMINI_API_KEY` bersifat opsional. Jika tersedia, Gemini dapat membantu mengubah prompt menjadi `keywords`, `mood`, dan `energy`. Jika tidak tersedia atau gagal, Moodify memakai parser lokal yang deterministik. Parser lokal tetap menjadi dasar untuk mengenali aktivitas, genre, dan kata kunci.

### 2. Rekomendasi katalog

Alurnya ada di `moodify/services/recommendation_service.py`:

- Mood dan aktivitas dideteksi dari kamus kata kunci.
- Energi diperkirakan dari mood, aktivitas, dan kata intensitas seperti “banget”, “lelah”, atau “ngantuk”.
- Setiap lagu katalog diberi skor:

| Komponen | Bobot |
|---|---|
| Mood sama | 50 |
| Aktivitas sama | 30 |
| Energi | Maksimal 20, turun 2 poin untuk setiap selisih 1 level |

- Alasan skor disimpan bersama lagu dan ditampilkan di halaman rekomendasi.
- Riwayat hanya disimpan saat form dikirim (POST), agar refresh tidak membuat entri ganda.

### 3. Detail lagu dan pemutar penuh

`moodify/services/youtube_service.py` mencari video dengan urutan:

1. `youtube_id` yang tersimpan di katalog, jika ada.
2. YouTube Data API, jika `YOUTUBE_API_KEY` tersedia.
3. Pencarian publik YouTube sebagai cadangan tanpa API key.
4. Tautan pencarian manual di YouTube, jika video tidak ditemukan.

Pemutar memakai `youtube-nocookie.com/embed/<id>?rel=0`. Kandidat video diberi skor agar kanal resmi, VEVO, label, atau kanal artis lebih dipilih; kanal lirik pihak ketiga dan cover diturunkan. Hasil pencarian video di-cache selama **24 jam**.

Status yang mungkin muncul di halaman detail:

- `ok` — video ditemukan dan pemutar ditampilkan.
- `missing_api_key` — pencarian otomatis gagal dan API key belum diatur.
- `unavailable` — layanan YouTube sedang tidak bisa dihubungi.
- `not_found` — tidak ada video yang cocok.

### 4. Lirik dan pesan kecil

- **Lirik:** `lyrics_service.py` meminta lirik ke LRCLIB, lalu hanya menampilkan maksimal dua baris atau 160 karakter.
- **Pesan:** `motivation_service.py` punya pesan bawaan untuk setiap mood. Jika Gemini aktif, pesan bisa dibuat secara personal dan di-cache selama satu jam. Jika gagal, pesan bawaan tetap dipakai.

### 5. Tema dan warna mood

- Tema disimpan di `localStorage` dengan kunci `rasa-theme`.
- Tanpa pilihan manual, tema mengikuti `prefers-color-scheme`.
- Mood halaman ditulis pada `body[data-mood]`, lalu CSS memilih palet warna yang sesuai.
- Preview mood di beranda memakai kamus kata kunci yang disamakan dengan `MOOD_KEYWORDS` di backend.

## Integrasi eksternal

| Layanan | Dipakai untuk | Wajib? | Fallback |
|---|---|---|---|
| iTunes Search API | Mencari lagu, cover, preview 30 detik | Ya, untuk pencarian | Pesan error yang ramah |
| LRCLIB | Kutipan lirik | Tidak | “Lirik belum tersedia” |
| YouTube Data API | Mencari video lagu penuh | Tidak | Pencarian publik YouTube |
| Gemini API | Memahami prompt dan membuat pesan | Tidak | Parser lokal dan pesan bawaan |

Semua permintaan keluar memakai timeout singkat. Jika layanan eksternal lambat atau gagal, halaman tetap dirender dengan data yang tersedia.

## Struktur folder

```text
Moodify/
├── app.py                      # Entry point: python app.py
├── requirements.txt
├── README.md
├── .env.example                # Contoh konfigurasi opsional
├── moodify/
│   ├── __init__.py             # create_app(), registrasi blueprint
│   ├── config.py               # Konfigurasi + pembacaan .env
│   ├── routes/
│   │   └── main.py             # Semua route halaman dan aksi
│   ├── services/
│   │   ├── search_service.py   # Prompt → iTunes → ranking
│   │   ├── recommendation_service.py
│   │   ├── youtube_service.py
│   │   ├── lyrics_service.py
│   │   ├── motivation_service.py
│   │   └── gemini_client.py    # Client Gemini bersama (opsional)
│   ├── repositories/
│   │   ├── catalog_repository.py
│   │   └── session_repository.py
│   └── models/
│       └── song.py             # Dataclass Song
├── templates/                  # base, home, hasil, katalog, detail, dll.
├── static/css/style.css        # Tema, palet mood, layout
└── data/
    ├── README.md
    └── songs.json              # Katalog lokal
```

## Route aplikasi

| Route | Method | Fungsi |
|---|---|---|
| `/` | GET | Beranda, form prompt, dan chip mood |
| `/search` | GET/POST | Pencarian prompt atau judul/artis |
| `/recommend` | GET/POST | Rekomendasi dari cerita pengguna |
| `/catalog` | GET | Katalog lokal + filter + hasil iTunes pelengkap |
| `/catalog/<id>` | GET | Detail lagu katalog |
| `/song/<id>` | GET | Detail lagu iTunes |
| `/favorites` | GET | Daftar favorit katalog dan iTunes |
| `/favorites/toggle/<id>` | POST | Toggle favorit lagu katalog |
| `/favorites/itunes/toggle/<id>` | POST | Toggle favorit lagu iTunes |
| `/history` | GET | Riwayat rekomendasi dari sesi |

Parameter penting di `/search`:

- `query` — teks pencarian atau cerita.
- `search_type` — `prompt` atau `title_artist`.
- `mood` — mood pilihan pengguna, opsional.

## Data katalog

Katalog saat ini berisi **10 lagu** di `data/songs.json`:

| Field | Tipe | Keterangan |
|---|---|---|
| `id` | integer | ID unik lagu |
| `title` | string | Judul lagu |
| `artist` | string | Nama artis |
| `mood` | string | `sedih`, `senang`, `semangat`, `tenang`, atau `fokus` |
| `energy` | integer 1–10 | Perkiraan energi lagu |
| `activity` | string | `belajar`, `olahraga`, `perjalanan`, `santai`, atau `tidur` |
| `preview_url` | string/null | Preview audio; saat ini `null` |
| `listen_url` | string | Tautan mendengarkan lagu |
| `youtube_id` | string/null | ID video untuk pemutar lagu penuh |

Menambah lagu cukup dengan menambahkan objek baru dan `id` unik. Jika `youtube_id` kosong, Moodify akan mencoba mencari videonya secara otomatis saat halaman detail dibuka.

## Penyimpanan sesi

Aplikasi tidak memakai akun atau database pengguna. Data disimpan di cookie sesi Flask:

- Favorit katalog: daftar ID lagu.
- Favorit iTunes: maksimal **12** lagu, berisi ID, judul, artis, dan tautan.
- Riwayat: maksimal **8** entri, masing-masing menyimpan cerita (maksimal 220 karakter) dan tiga lagu teratas.
- Menghapus cookie browser akan menghapus favorit dan riwayat.

## Konfigurasi

`moodify/config.py` membaca file `.env` di root proyek jika ada. Nilai dari environment sistem tidak ditimpa.

| Variabel | Wajib? | Default | Fungsi |
|---|---|---|---|
| `MOODIFY_SECRET_KEY` | Untuk produksi | `development-only-change-me` | Kunci sesi Flask |
| `GEMINI_API_KEY` | Tidak | kosong | Mengaktifkan Gemini |
| `GEMINI_MODEL` | Tidak | `gemini-3.8-flash` | Model Gemini |
| `YOUTUBE_API_KEY` | Tidak | kosong | Pencarian video resmi |

Contoh `.env`:

```env
MOODIFY_SECRET_KEY=ganti-dengan-string-acak
GEMINI_API_KEY=
GEMINI_MODEL=gemini-3.8-flash
YOUTUBE_API_KEY=
```

Atau salin `.env.example` menjadi `.env`, lalu isi bagian yang diperlukan. Jangan commit file `.env` karena berisi rahasia.

## Menjalankan proyek (jika mau local)

Dari folder proyek di PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Jika aktivasi virtual environment diblokir PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Atau jalankan dengan Flask:

```powershell
.\.venv\Scripts\python.exe -m flask --app app:app run --port 5000
```

Di macOS atau Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Buka `http://127.0.0.1:5000`.

## Pemeriksaan cepat

Beberapa prompt yang bisa dicoba:

- `Aku lagi sedih dan ingin lagu yang tenang`
- `Aku mau lagu buat nyetir malam`
- `Lagu buat olahraga pagi`
- `Lagu buat belajar dan fokus`
- `lagu rohani`
- `lagu kpop buat semangat`
- `lagu dangdut santai`

Yang perlu terlihat:

1. Catatan mood/aktivitas/energi muncul di halaman hasil.
2. Hasil sesuai tema prompt, bukan sekadar kata pertama.
3. Halaman detail menampilkan preview atau tombol pemutar YouTube.
4. Tema terang/gelap bisa diganti dan pilihannya bertahan setelah refresh.
5. Tidak ada error di console browser.


## Batasan dan catatan

- Katalog lokal baru berisi 10 lagu, dan hasil iTunes tidak otomatis masuk ke katalog.
- Mood dan aktivitas dikenali dari kamus kata kunci, bukan model machine learning. Cerita tanpa kata kunci yang dikenal dibaca sebagai netral.
- Bobot mood (50) lebih besar daripada aktivitas (30), sehingga lagu dengan mood cocok tetapi aktivitas berbeda bisa mengungguli lagu yang aktivitasnya cocok.
- Favorit dan riwayat disimpan di cookie sesi. Data hilang jika cookie dihapus, dan batas ukuran cookie browser (sekitar 4 KB) bisa terlampaui jika riwayat penuh dan favorit iTunes banyak.
- Cache berada di memori proses sehingga tidak permanen, terutama di Vercel.
- `preview_url` di katalog masih kosong; preview 30 detik hanya tersedia untuk lagu dari iTunes.
- Aplikasi bergantung pada layanan eksternal (iTunes, LRCLIB, YouTube, Gemini), sehingga hasil bisa berubah atau sementara tidak tersedia.
- Belum ada pengujian otomatis; pengujian dilakukan manual lewat bagian Pemeriksaan cepat.

## Ide pengembangan

- Memindahkan favorit dan riwayat ke database (misalnya SQLite atau PostgreSQL) agar permanen, dengan akun opsional.
- Menambah katalog lagu, termasuk fitur menyimpan lagu iTunes yang disukai ke katalog.
- Membuat pengenalan mood lebih fleksibel, misalnya dengan bantuan model bahasa untuk semua jalur.
- Menambahkan pengujian otomatis dengan pytest.
- Membagikan hasil rekomendasi lewat tautan.

## Teknologi

- **Backend:** Python, Flask 3
- **HTTP client:** `requests`
- **AI opsional:** `google-genai`
- **Frontend:** HTML Jinja2, CSS vanilla, JavaScript vanilla
- **Data:** JSON lokal + cookie sesi Flask
- **Sumber data:** iTunes Search API, LRCLIB, YouTube
- **Deploy:** Vercel

## Anggota kelompok

| Anggota | Bagian utama |
|---|---|
| Dawson Andarson Butar-Butar | Pencarian iTunes, parser prompt dan ranking, integrasi YouTube, LRCLIB, dan Gemini |
| Ricardo Taruli Tua Banjarnahor  | Katalog lokal, favorit dan riwayat (sesi), mesin rekomendasi |
| Mikhael Tobias Ezra Simanjuntak | Front-end: template HTML dan CSS |

---