"""Pencarian lagu lewat iTunes Search API dan normalisasi hasil Moodify."""
import json
import os
import threading
import time
import requests

from moodify.services.gemini_client import get_gemini_client, get_gemini_model
from moodify.services.recommendation_service import (
    ACTIVITY_KEYWORDS,
    MOOD_KEYWORDS,
    _estimate_energy,
    _tokenize,
)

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


SEARCH_STOPWORDS = {
    "lagu", "musik", "music", "song", "yang", "dan", "atau", "untuk", "buat",
    "aku", "saya", "kamu", "dia", "lagi", "sedang", "ingin", "mau", "pengen",
    "butuh", "cari", "carikan", "dong", "deh", "ya", "nih", "sih", "di", "ke",
    "dari", "dengan", "tentang", "suasana", "perasaan", "hati", "rasa", "juga",
    "biar", "supaya", "bisa", "tolong", "sesuatu", "apa", "aja", "saja", "ini",
    "itu", "ada", "gak", "nggak", "tidak", "banget", "sekali", "paling",
    "merasa", "perasaanmu", "perasaanku", "saat", "waktu", "pagi", "siang",
    "sore", "malam", "hari", "sekarang", "nanti", "putar", "mainkan",
    "dengarkan", "dengerin", "play", "nyalakan", "cariin", "karena", "karna",
    "gara", "gara-gara", "cocok", "berikan", "beri", "sebuah", "membuat",
    "setelah", "supaya", "agar", "percaya", "kalo", "kalau", "bahwa", "masa",
    "depan", "kesempatan", "nyata", "bikin", "temani", "menemani", "nikmati",
    "coba", "buatkan", "hal",
}

MOOD_LABEL_WORDS = {
    "sedih", "senang", "bahagia", "semangat", "tenang", "fokus", "galau",
    "santai", "lelah", "capek", "happy", "sad", "calm", "relax", "relaxed",
    "stres", "stress", "cemas", "kecewa", "patah", "hati", "kangen", "rindu",
    "mantan", "seseorang", "putus", "cinta", "ceria", "gembira", "menangis",
    "nangis", "kehilangan", "sepi", "murung", "hampa", "seru", "tertawa",
    "asyik", "damai", "adem", "nyaman", "rileks", "menenangkan",
    "menyejukkan", "antusias", "optimis", "bangkit",
}

ACTIVITY_LABEL_WORDS = {
    "belajar", "olahraga", "perjalanan", "santai", "tidur", "kerja",
    "kuliah", "sekolah", "nugas", "gym", "lari", "jogging", "workout",
    "ngegym", "nyetir", "mengemudi", "kemudi", "kantor", "senam",
    "jalan-jalan", "jalan",
}

# Genre yang sering disebut langsung oleh pengguna, termasuk salah ketik umum.
GENRE_ALIASES = {
    "rohani": "rohani",
    "roahani": "rohani",
    "rohany": "rohani",
    "kristen": "rohani",
    "gereja": "rohani",
    "worship": "rohani",
    "gospel": "rohani",
    "kpop": "kpop",
    "k-pop": "kpop",
    "dangdut": "dangdut",
    "jazz": "jazz",
    "akustik": "akustik",
    "acoustic": "akustik",
    "rock": "rock",
    "lofi": "lofi",
    "lo-fi": "lofi",
}

GENRE_LABEL_WORDS = set(GENRE_ALIASES)

GENRE_QUERY_TERMS = {
    "rohani": ["lagu rohani indonesia", "christian worship indonesia", "lagu kristen indonesia"],
    "kpop": ["kpop", "k-pop hits", "kpop songs"],
    "dangdut": ["dangdut indonesia", "lagu dangdut", "dangdut koplo"],
    "jazz": ["jazz indonesia", "jazz standards", "smooth jazz"],
    "akustik": ["acoustic indonesia", "acoustic pop indonesia", "acoustic folk indonesia"],
    "rock": ["rock indonesia", "pop rock indonesia", "indie rock indonesia"],
    "lofi": ["lofi study", "lofi indonesia", "lofi chill"],
}

GENRE_SCORE_HINTS = {
    "rohani": ("christian", "worship", "gospel", "praise"),
    "kpop": ("k-pop", "kpop"),
    "dangdut": ("dangdut",),
    "jazz": ("jazz",),
    "akustik": ("acoustic", "folk", "singer"),
    "rock": ("rock",),
    "lofi": ("hip-hop", "electronic", "instrumental", "ambient"),
}

# Query iTunes yang terbukti memberi lagu Indonesia relevan untuk tiap mood.
MOOD_QUERY_TERMS = {
    "sedih": ["sad acoustic indonesia", "galau indonesia"],
    "senang": ["lagu bahagia indonesia", "indie pop indonesia"],
    "semangat": ["rock indonesia", "pop rock indonesia"],
    "tenang": ["chill acoustic indonesia", "lagu tenang indonesia"],
    "fokus": ["lofi study", "lofi indonesia"],
    "netral": ["indie pop indonesia", "acoustic indonesia"],
}

# Query untuk aktivitas tertentu, dipakai lebih dulu bila prompt tidak punya kata konkret.
ACTIVITY_QUERY_TERMS = {
    "belajar": ["lofi study", "instrumental study"],
    "olahraga": ["rock indonesia", "pop rock indonesia"],
    "perjalanan": ["chill indonesia", "lagu jalan-jalan"],
    "tidur": ["musik tidur", "lagu relaksasi"],
    "santai": ["lagu santai indonesia", "chill indonesia"],
}

# Aktivitas tanpa mood eksplisit tetap punya nuansa yang masuk akal.
ACTIVITY_DEFAULT_MOOD = {
    "belajar": "fokus",
    "olahraga": "semangat",
    "perjalanan": "tenang",
    "tidur": "tenang",
    "santai": "tenang",
}

MOOD_GENRE_HINTS = {
    "sedih": ("pop", "folk", "singer", "acoustic", "alternative"),
    "senang": ("pop", "dance", "asia", "soundtrack"),
    "semangat": ("rock", "hip-hop", "electronic", "alternative"),
    "tenang": ("acoustic", "folk", "ambient", "new age", "instrumental", "indie"),
    "fokus": ("electronic", "hip-hop", "ambient", "instrumental", "new age", "dance"),
    "netral": ("pop", "indie", "alternative", "folk"),
}

MOOD_SEED_ARTISTS = {
    "sedih": (
        "tulus", "nadin amizah", "mahalini", "feby putri", "kunto aji",
        "pendarra", "hindia", "yura yunita", "sal priadi", "pamungkas",
    ),
    "senang": (
        "sheila on 7", "jaz", "raisa", "rizky febrian", "tiara andini",
        "gac", "ran", "maliq", "j-rocks", "nidji",
    ),
    "semangat": (
        "nidji", "dewa 19", "j-rocks", ".feast", "padi", "barasuara",
        "theovertunes", "endank soekamti", "sheila on 7",
    ),
    "tenang": (
        "nadin amizah", "hindia", "payung teduh", "kunto aji",
        "ardhito pramono", "yura yunita", "pamungkas", "fourtwnty",
    ),
    "fokus": (),
    "netral": ("hindia", "pamungkas", "yura yunita", "sheila on 7", "tulus"),
}

MOOD_SIGNAL_WORDS = {
    "sedih": ("sedih", "galau", "patah hati", "rindu", "sad", "lonely", "hurt", "pilu"),
    "senang": ("bahagia", "senang", "happy", "ceria", "joy", "smile", "sunshine"),
    "semangat": ("semangat", "energi", "juara", "bangkit", "fire", "fight", "power"),
    "tenang": ("tenang", "santai", "chill", "calm", "relax", "sleep", "rain", "acoustic", "lullaby"),
    "fokus": ("lofi", "lo-fi", "study", "focus", "instrumental", "ambient", "concentration"),
    "netral": (),
}

PENALIZED_PHRASES = (
    "karaoke", "tribute", "in the style of", "made famous", "cover version",
    "sped up", "slowed", "nightcore", "8d audio",
)

# Judul yang jelas bertolak belakang dengan mood yang dicari.
TITLE_CONFLICT_WORDS = {
    "sedih": ("bahagia", "ceria", "senang", "happy"),
    "senang": ("sedih", "pilu", "runtuh", "galau", "hampa", "kecewa", "perih", "hancur"),
    "semangat": ("sedih", "pilu", "runtuh", "galau", "hampa", "kecewa", "perih", "hancur"),
    "tenang": ("sedih", "pilu", "runtuh", "galau", "hampa", "kecewa", "perih", "hancur", "sial"),
    "fokus": ("sedih", "pilu", "runtuh", "galau", "hampa", "kecewa", "perih", "hancur"),
}


def _guess_mood(text):
    """Pilih mood dengan skor kecocokan kata kunci terbanyak."""
    normalized = _tokenize(text)
    scores = {}
    for mood, words in MOOD_KEYWORDS.items():
        scores[mood] = sum(1 for word in words if word in normalized)
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "netral"


def _guess_activity(text):
    """Tebak aktivitas hanya jika ada kata kunci yang benar-benar muncul."""
    normalized = _tokenize(text)
    scores = {}
    for activity, words in ACTIVITY_KEYWORDS.items():
        scores[activity] = sum(1 for word in words if word in normalized)
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else ""


def _guess_genre(text):
    """Kenali genre yang disebut langsung, termasuk salah ketik seperti 'roahani'."""
    for word in _tokenize(text).split():
        genre = GENRE_ALIASES.get(word)
        if genre:
            return genre
    return ""


def _energy_label(value):
    if value <= 4:
        return "rendah"
    if value >= 7:
        return "tinggi"
    return "sedang"


def _prompt_tokens(normalized_text):
    """Ambil kata konkret dari cerita, buang kata umum dan label mood."""
    tokens = []
    seen = set()
    for word in normalized_text.split():
        if len(word) < 3 or word in seen:
            continue
        if word in SEARCH_STOPWORDS:
            continue
        if word in MOOD_LABEL_WORDS or word in ACTIVITY_LABEL_WORDS:
            continue
        if word in GENRE_LABEL_WORDS:
            continue
        if word.isdigit():
            continue
        seen.add(word)
        tokens.append(word)
    return tokens[:4]


def _build_local_prompt_info(prompt):
    normalized = _tokenize(prompt)
    mood = _guess_mood(normalized)
    activity = _guess_activity(normalized)
    genre = _guess_genre(normalized)
    if mood == "netral" and activity:
        mood = ACTIVITY_DEFAULT_MOOD.get(activity, "netral")
    energy_value = _estimate_energy(
        normalized,
        mood if mood != "netral" else "tenang",
        activity or "santai",
    )
    tokens = _prompt_tokens(normalized)
    if genre:
        primary_query = GENRE_QUERY_TERMS[genre][0]
    elif tokens:
        primary_query = " ".join(tokens)
    elif activity:
        primary_query = ACTIVITY_QUERY_TERMS.get(activity, [""])[0] or MOOD_QUERY_TERMS[mood][0]
    else:
        primary_query = MOOD_QUERY_TERMS.get(mood, MOOD_QUERY_TERMS["netral"])[0]
    return {
        "keywords": primary_query,
        "mood": mood,
        "energy": _energy_label(energy_value),
        "activity": activity,
        "genre": genre,
        "tokens": tokens,
        "gemini_keywords": "",
        "used_gemini": False,
    }


def _prompt_to_keywords(prompt):
    """Kompatibilitas: fallback lokal untuk kata pencarian prompt."""
    return _build_local_prompt_info(prompt)["keywords"]


def understand_prompt(prompt):
    """Pakai Gemini bila dikonfigurasi; selain itu gunakan fallback lokal."""
    clean_prompt = (prompt or "").strip()
    fallback = _build_local_prompt_info(clean_prompt)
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
                "senang, sedih, tenang, semangat, fokus, atau netral; energy dari rendah, "
                "sedang, atau tinggi. Prompt: " + clean_prompt
            ),
            config={
                "response_mime_type": "application/json",
                "response_schema": {
                    "type": "OBJECT",
                    "properties": {
                        "keywords": {"type": "STRING"},
                        "mood": {"type": "STRING", "enum": ["senang", "sedih", "tenang", "semangat", "fokus", "netral"]},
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
        mood = parsed.get("mood", "netral")
        if mood not in MOOD_QUERY_TERMS:
            mood = fallback["mood"]
        result = {
            "keywords": keywords[:100],
            "mood": mood,
            "energy": parsed.get("energy", "sedang"),
            "activity": fallback["activity"],
            "genre": fallback["genre"],
            "tokens": fallback["tokens"],
            "gemini_keywords": keywords[:100],
            "used_gemini": True,
        }
        _set_cached(_PROMPT_CACHE, prompt_key, dict(result))
        return result
    except Exception:
        # Pencarian tetap bisa dipakai bila SDK/API/model sedang gagal.
        return fallback


def _build_search_queries(prompt_info, mood):
    """Susun maksimal tiga query iTunes: kata spesifik/genre, aktivitas, lalu mood."""
    queries = []
    genre = prompt_info.get("genre") or ""
    if genre:
        for term in GENRE_QUERY_TERMS.get(genre, []):
            if term not in queries:
                queries.append(term)
            if len(queries) >= 3:
                break
        if len(queries) < 3:
            for term in MOOD_QUERY_TERMS.get(mood, []):
                if term not in queries:
                    queries.append(term)
                if len(queries) >= 3:
                    break
        return queries[:3]

    gemini_keywords = (prompt_info.get("gemini_keywords") or "").strip()
    if gemini_keywords:
        queries.append(gemini_keywords)
    tokens = prompt_info.get("tokens") or []
    if tokens:
        token_query = " ".join(tokens[:4])
        if token_query not in queries:
            queries.append(token_query)
    activity = prompt_info.get("activity") or ""
    for term in ACTIVITY_QUERY_TERMS.get(activity, []):
        if term not in queries:
            queries.append(term)
        if len(queries) >= 3:
            break
    for term in MOOD_QUERY_TERMS.get(mood, MOOD_QUERY_TERMS["netral"]):
        if term not in queries:
            queries.append(term)
        if len(queries) >= 3:
            break
    return queries[:3]


def _fetch_itunes(term, limit=15):
    """Ambil hasil iTunes; None berarti request gagal."""
    params = {
        "term": term,
        "media": "music",
        "entity": "song",
        "country": "id",
        "limit": limit,
    }
    try:
        response = _SESSION.get(ITUNES_SEARCH_URL, params=params, timeout=6)
        response.raise_for_status()
        return response.json().get("results", [])
    except (requests.RequestException, ValueError):
        return None


def _normalize_item(item):
    return {
        "id": item.get("trackId"),
        "title": item.get("trackName", "Judul tidak tersedia"),
        "artist": item.get("artistName", "Artis tidak tersedia"),
        "album": item.get("collectionName", "Album tidak tersedia"),
        "genre": item.get("primaryGenreName") or "",
        "cover_url": _artwork_url(item),
        "preview_url": item.get("previewUrl"),
        "listen_url": item.get("trackViewUrl"),
        "source": "iTunes",
    }


def _score_song(song, prompt_info, mood, source_rank):
    title = (song.get("title") or "").casefold()
    artist = (song.get("artist") or "").casefold()
    genre = (song.get("genre") or "").casefold()
    haystack = f"{title} {artist} {(song.get('album') or '').casefold()} {genre}"

    score = 0.0
    for token in prompt_info.get("tokens") or []:
        if token in title:
            score += 8
        elif token in artist:
            score += 6
        elif token in haystack:
            score += 3

    if mood and mood != "netral":
        if mood in haystack:
            score += 2
        if any(word in haystack for word in MOOD_SIGNAL_WORDS.get(mood, ())):
            score += 2
        if any(hint in genre for hint in MOOD_GENRE_HINTS.get(mood, ())):
            score += 2
        if not prompt_info.get("genre") and any(
            seed in artist for seed in MOOD_SEED_ARTISTS.get(mood, ())
        ):
            score += 3
    elif not prompt_info.get("genre") and any(
        seed in artist for seed in MOOD_SEED_ARTISTS["netral"]
    ):
        score += 1

    activity = prompt_info.get("activity")
    if activity and activity in haystack:
        score += 1

    genre_request = prompt_info.get("genre") or ""
    if genre_request:
        if any(hint in genre for hint in GENRE_SCORE_HINTS.get(genre_request, ())):
            score += 7
        if genre_request == "rohani" and any(
            word in haystack for word in ("yesus", "tuhan", "worship", "rohani", "praise")
        ):
            score += 2

    if any(phrase in haystack for phrase in PENALIZED_PHRASES):
        score -= 8

    if any(word in title for word in TITLE_CONFLICT_WORDS.get(mood, ())):
        score -= 3

    # Hasil urutan awal iTunes tetap sedikit diunggulkan.
    score += max(0.0, 1.5 - source_rank * 0.06)
    return score


def _rank_prompt_songs(raw_items, prompt_info, mood, limit=15):
    best = {}
    for song, source_rank in raw_items:
        key = (
            (song.get("title") or "").casefold(),
            (song.get("artist") or "").casefold(),
        )
        score = _score_song(song, prompt_info, mood, source_rank)
        previous = best.get(key)
        if previous is None or score > previous[0]:
            best[key] = (score, song)

    ranked = sorted(best.values(), key=lambda entry: entry[0], reverse=True)
    selected = []
    overflow = []
    per_artist = {}
    tokens = prompt_info.get("tokens") or []
    for _, song in ranked:
        artist_key = (song.get("artist") or "").casefold()
        artist_cap = 6 if any(token in artist_key for token in tokens) else 2
        if per_artist.get(artist_key, 0) >= artist_cap:
            overflow.append(song)
            continue
        selected.append(song)
        per_artist[artist_key] = per_artist.get(artist_key, 0) + 1
        if len(selected) >= limit:
            break
    if len(selected) < limit:
        selected.extend(overflow[: limit - len(selected)])
    return selected[:limit]


def search_songs(query, search_type="title_artist", selected_mood=""):
    """Cari lagu dan kembalikan (daftar_lagu, pesan_error, info_prompt)."""
    query = (query or "").strip()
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

    if search_type == "prompt":
        prompt_info = understand_prompt(query)
        mood = selected_mood or prompt_info.get("mood") or "netral"
        prompt_info["mood"] = mood
        queries = _build_search_queries(prompt_info, mood)
        prompt_info["queries"] = queries
        prompt_info["keywords"] = queries[0] if queries else prompt_info.get("keywords", "")

        raw_items = []
        for term in queries:
            items = _fetch_itunes(term, limit=25)
            if items is None:
                continue
            for source_rank, item in enumerate(items):
                raw_items.append((_normalize_item(item), source_rank))

        if not raw_items:
            return [], "Layanan pencarian iTunes sedang tidak dapat dihubungi. Coba lagi nanti.", prompt_info
        songs = _rank_prompt_songs(raw_items, prompt_info, mood)
    else:
        search_term = query
        if selected_mood:
            mood_terms = MOOD_QUERY_TERMS.get(selected_mood) or [selected_mood]
            search_term = f"{mood_terms[0]} {search_term}".strip()
        items = _fetch_itunes(search_term, limit=15)
        if items is None:
            return [], "Layanan pencarian iTunes sedang tidak dapat dihubungi. Coba lagi nanti.", None
        songs = [_normalize_item(item) for item in items]
        prompt_info = None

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
