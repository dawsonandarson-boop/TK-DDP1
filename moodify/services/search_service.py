"""Pencarian lagu lewat iTunes Search API dan normalisasi hasil Moodify."""
import json
import os
import threading
import time
import requests

from moodify.services.gemini_client import get_gemini_client, get_gemini_model

"""
nah ini emang agak banyak tapi konsepnya masih bisa aku pahami. Url yang kita masukkan ke variabel itu digunakan sebagi api untuk menagmbil data
music yang kita butuhkan. Lalu ada fungsi def _prompt_to_keywords(prompt): ini hanya digunakan jika kita belum menggunakan gemini api key untuk
mendapatkan lagu yang kita butuhkan. Nah kalo bagian def understand_prompt(prompt): ini digunakan untuk mengirim ke gemini  
"""

ITUNES_SEARCH_URL = "https://itunes.apple.com/search"
ITUNES_LOOKUP_URL = "https://itunes.apple.com/lookup"
CLIENT_HEADERS = {"User-Agent": "Moodify/0.1 (student music discovery project)"}
SEARCH_CACHE_TTL_SECONDS = 600  # 10 menit
MAX_CACHE_SIZE = 128

_CACHE_LOCK = threading.Lock()
_PROMPT_CACHE = {}
_SEARCH_CACHE = {}
_DETAIL_CACHE = {}
_SESSION = requests.Session()
_SESSION.headers.update(CLIENT_HEADERS)


def _get_cached(cache, key):
    with _CACHE_LOCK:
        entry = cache.get(key)
        if not entry:
            return None
        expires_at, value = entry
        if time.monotonic() > expires_at:
            cache.pop(key, None)
            return None
        return value


def _set_cached(cache, key, value):
    with _CACHE_LOCK:
        if len(cache) >= MAX_CACHE_SIZE:
            cache.pop(next(iter(cache)), None)
        cache[key] = (time.monotonic() + SEARCH_CACHE_TTL_SECONDS, value)


def _artwork_url(item):
    """Naikkan resolusi cover iTunes supaya tidak buram di layar besar."""
    url = item.get("artworkUrl100") or item.get("artworkUrl60") or ""
    return (
        url.replace("100x100bb", "600x600bb")
           .replace("60x60bb", "600x600bb")
    )


def _prompt_to_keywords(prompt):
    """Fallback lokal sederhana jika Gemini belum dikonfigurasi."""
    normalized = prompt.casefold()
    # Kalimat panjang tentang stres biasanya lebih cocok dicari sebagai musik santai.
    if any(word in normalized for word in ("stress", "stres", "tenang", "santai", "relaks", "cemas")):
        return "relaxing"
    if any(word in normalized for word in ("semangat", "memotivasi", "motivasi", "olahraga")):
        return "motivational"
    if any(word in normalized for word in ("belajar", "kuliah", "fokus", "kerja")):
        return "study music"
    ignored = {"lagu", "yang", "buat", "untuk", "aku", "saya", "ingin", "dong", "dengan", "suasana", "hati", "tentang"}
    words = [word.strip(".,!?;:") for word in prompt.split()]
    keywords = [word for word in words if word and word.casefold() not in ignored]
    return " ".join(keywords) or prompt


def understand_prompt(prompt):
    """Pakai Gemini bila dikonfigurasi; selain itu gunakan fallback lokal."""
    clean_prompt = (prompt or "").strip()
    fallback = {
        "keywords": _prompt_to_keywords(clean_prompt),
        "mood": _guess_mood(clean_prompt),
        "energy": "sedang",
        "used_gemini": False,
    }
    if not clean_prompt:
        return fallback

    prompt_key = clean_prompt.casefold()
    cached = _get_cached(_PROMPT_CACHE, prompt_key)
    if cached is not None:
        return dict(cached)

    client = get_gemini_client(timeout_ms=4000)
    if client is None:
        return fallback

    try:
        response = client.models.generate_content(
            model=get_gemini_model(),
            contents=(
                "Ubah prompt pengguna menjadi kata pencarian singkat untuk katalog musik. "
                "Jangan menyebut judul atau artis yang tidak diminta. Pilih mood dari "
                "senang, sedih, tenang, semangat, atau netral; energy dari rendah, sedang, "
                "atau tinggi. Prompt: " + clean_prompt
            ),
            config={
                "response_mime_type": "application/json",
                "response_schema": {
                    "type": "OBJECT",
                    "properties": {
                        "keywords": {"type": "STRING"},
                        "mood": {"type": "STRING", "enum": ["senang", "sedih", "tenang", "semangat", "netral"]},
                        "energy": {"type": "STRING", "enum": ["rendah", "sedang", "tinggi"]},
                    },
                    "required": ["keywords", "mood", "energy"],
                },
                "temperature": 0.2,
                "max_output_tokens": 120,
            },
        )
        parsed = json.loads(response.text)
        keywords = parsed.get("keywords", "").strip()
        if not keywords:
            return fallback
        result = {
            "keywords": keywords[:100],
            "mood": parsed.get("mood", "netral"),
            "energy": parsed.get("energy", "sedang"),
            "used_gemini": True,
        }
        _set_cached(_PROMPT_CACHE, prompt_key, dict(result))
        return result
    except Exception:
        # Pencarian tetap bisa dipakai bila SDK/API/model sedang gagal.
        return fallback


def _guess_mood(text):
    text = text.casefold()
    words_by_mood = {
        "senang": ["senang", "bahagia", "happy", "ceria"],
        "sedih": ["sedih", "galau", "patah hati", "kecewa", "rindu", "kangen"],
        "tenang": ["tenang", "santai", "relaks", "tidur", "belajar", "lelah", "capek"],
        "semangat": ["semangat", "energi", "olahraga", "fokus", "kerja"],
    }
    for mood, words in words_by_mood.items():
        if any(word in text for word in words):
            return mood
    return "netral"


def search_songs(query, search_type="title_artist", selected_mood=""):
    """Cari lagu dan kembalikan (daftar_lagu, pesan_error, info_prompt)."""
    query = query.strip()
    if not query:
        return [], None, None

    cache_key = (query.casefold(), search_type, (selected_mood or "").casefold())
    cached = _get_cached(_SEARCH_CACHE, cache_key)
    if cached is not None:
        cached_songs, cached_prompt = cached
        return (
            [dict(song) for song in cached_songs],
            None,
            dict(cached_prompt) if cached_prompt else None,
        )

    prompt_info = understand_prompt(query) if search_type == "prompt" else None
    search_term = prompt_info["keywords"] if prompt_info else query
    if selected_mood:
        mood_terms = {
            "senang": "happy",
            "sedih": "sad",
            "tenang": "relaxing",
            "semangat": "motivational",
            "fokus": "focus study",
        }
        search_term = f"{mood_terms.get(selected_mood, selected_mood)} {search_term}".strip()
    params = {
        "term": search_term,
        "media": "music",
        "entity": "song",
        "country": "id",
        "limit": 15,
    }

    try:
        response = _SESSION.get(
            ITUNES_SEARCH_URL, params=params, timeout=6
        )
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException:
        return [], "Layanan pencarian iTunes sedang tidak dapat dihubungi. Coba lagi nanti.", prompt_info
    except ValueError:
        return [], "Respons dari layanan pencarian tidak dapat dibaca. Coba lagi nanti.", prompt_info

    songs = []
    for item in payload.get("results", []):
        # Field opsional dapat tidak tersedia untuk sebagian lagu.
        songs.append({
            "id": item.get("trackId"),
            "title": item.get("trackName", "Judul tidak tersedia"),
            "artist": item.get("artistName", "Artis tidak tersedia"),
            "album": item.get("collectionName", "Album tidak tersedia"),
            "cover_url": _artwork_url(item),
            "preview_url": item.get("previewUrl"),
            "listen_url": item.get("trackViewUrl"),
            "source": "iTunes",
        })

    for song in songs:
        song["prompt_info"] = prompt_info
    _set_cached(
        _SEARCH_CACHE,
        cache_key,
        ([dict(song) for song in songs], dict(prompt_info) if prompt_info else None),
    )
    return songs, None, prompt_info


def get_song_detail(track_id):
    """Ambil detail lagu dari iTunes berdasarkan trackId."""
    cached = _get_cached(_DETAIL_CACHE, int(track_id))
    if cached is not None:
        return dict(cached), None

    try:
        response = _SESSION.get(
            ITUNES_LOOKUP_URL,
            params={"id": track_id, "country": "id"},
            timeout=6,
        )
        response.raise_for_status()
        items = response.json().get("results", [])
    except (requests.RequestException, ValueError):
        return None, "Detail lagu sedang tidak dapat dimuat. Coba lagi nanti."

    if not items:
        return None, "Lagu tidak ditemukan di iTunes."

    item = items[0]
    detail = {
        "id": item.get("trackId"),
        "title": item.get("trackName", "Judul tidak tersedia"),
        "artist": item.get("artistName", "Artis tidak tersedia"),
        "album": item.get("collectionName", "Album tidak tersedia"),
        "cover_url": _artwork_url(item),
        "preview_url": item.get("previewUrl"),
        "listen_url": item.get("trackViewUrl"),
        "duration": item.get("trackTimeMillis", 0) // 1000,
        "genre": item.get("primaryGenreName"),
        "release_date": item.get("releaseDate", "")[:10],
        "source": "iTunes",
    }
    _set_cached(_DETAIL_CACHE, int(track_id), dict(detail))
    return detail, None
