# Data katalog

Katalog lokal Moodify disimpan di `songs.json` dan dibaca oleh `moodify/repositories/catalog_repository.py`. Katalog ini sengaja dipisahkan dari hasil pencarian iTunes: lagu iTunes tidak otomatis masuk ke sini.

Field yang dipakai:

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
| `youtube_id` | string/null | ID video YouTube untuk pemutar lagu penuh |

`youtube_id` adalah bagian setelah `watch?v=`, misalnya `https://www.youtube.com/watch?v=9II3OGZETo4` menjadi `9II3OGZETo4`. Jika kosong, Moodify mencoba mencari video yang cocok secara otomatis.

Untuk menambah lagu, tambahkan satu objek baru dengan `id` unik. Setelah mengubah file, muat ulang halaman katalog atau restart server Flask.
