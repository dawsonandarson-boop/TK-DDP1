"""Pesan motivasi sesuai mood dengan dukungan opsional Gemini dan fallback lokal."""
import random
import threading
import time

from moodify.services.gemini_client import get_gemini_client, get_gemini_model

_FALLBACK_MESSAGES = {
    "senang": [
        "Nikmati momen baik ini dan biarkan musik menemanimu.",
        "Simpan rasa hangat hari ini baik-baik—kamu pantas merayakannya.",
    ],
    "sedih": [
        "Pelan-pelan saja. Kamu tidak harus menyelesaikan semuanya hari ini.",
        "Tidak apa-apa merasa berat hari ini. Biarkan lagu ini menemanimu bernapas sejenak.",
    ],
    "tenang": [
        "Ambil waktu untuk bernapas dan menikmati jeda ini.",
        "Pelankan langkah sebentar. Suasana tenang ini milikmu untuk dinikmati.",
    ],
    "semangat": [
        "Satu langkah kecil tetap membawamu maju. Teruskan!",
        "Energi baikmu hari ini sudah cukup untuk mulai melangkah.",
    ],
    "fokus": [
        "Satu hal dalam satu waktu. Kamu sedang berada di jalur yang baik.",
        "Jaga ritme pelan dan konsisten—sedikit demi sedikit semuanya akan selesai.",
    ],
}
_DEFAULT_MESSAGE = "Semoga lagu ini menemani harimu dengan baik."

_CACHE_LOCK = threading.Lock()
_MESSAGE_CACHE = {}
_CACHE_TTL_SECONDS = 3600


def create_message(mood, use_gemini=False, song_title="", artist=""):
    """Buat pesan kecil sesuai mood; pakai Gemini jika diminta & tersedia, selain itu fallback."""
    clean_mood = (mood or "").casefold().strip()
    options = _FALLBACK_MESSAGES.get(clean_mood)
    fallback = random.choice(options) if options else _DEFAULT_MESSAGE

    if not use_gemini:
        return fallback

    cache_key = (clean_mood, song_title.casefold().strip(), artist.casefold().strip())
    with _CACHE_LOCK:
        cached = _MESSAGE_CACHE.get(cache_key)
        if cached and time.monotonic() < cached[0]:
            return cached[1]

    client = get_gemini_client(timeout_ms=4000)
    if client is None:
        return fallback

    try:
        mood_label = clean_mood or "netral"
        song_hint = f" yang sedang mendengarkan '{song_title}' oleh {artist}" if song_title else ""
        prompt = (
            f"Tulis 1 sampai 2 kalimat pesan hangat dan menenangkan dalam bahasa Indonesia "
            f"untuk seseorang dengan suasana hati {mood_label}{song_hint}. "
            "Jangan pakai emoji, jangan menggurui, cukup singkat dan empatik."
        )
        response = client.models.generate_content(
            model=get_gemini_model(),
            contents=prompt,
            config={"temperature": 0.7, "max_output_tokens": 120},
        )
        text = (response.text or "").strip().strip('"')
        if not text:
            return fallback
        with _CACHE_LOCK:
            if len(_MESSAGE_CACHE) >= 128:
                _MESSAGE_CACHE.pop(next(iter(_MESSAGE_CACHE)), None)
            _MESSAGE_CACHE[cache_key] = (time.monotonic() + _CACHE_TTL_SECONDS, text)
        return text
    except Exception:
        return fallback
