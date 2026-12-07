# Data katalog

TODO: Tentukan apakah katalog awal memakai SQLite/CSV/JSON. Lagu katalog harus dikelola terpisah dari hasil pencarian iTunes.

Field awal yang disarankan: `id`, `title`, `artist`, `mood`, `energy`, `activity`, `preview_url`, `listen_url`, `youtube_id`.

`youtube_id` berisi ID video YouTube (bagian setelah `watch?v=`) untuk memutar lagu penuh lewat pemutar embed di halaman detail. Jika kosong, Moodify mencoba mencari video yang cocok secara otomatis.
