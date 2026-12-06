"""Penyimpanan favorit dan riwayat yang terikat sesi browser."""
from datetime import datetime
from typing import Any, Dict, List
from flask import session

FAVORITES_KEY = "moodify_favorites"
ITUNES_FAVORITES_KEY = "moodify_itunes_favorites"
HISTORY_KEY = "moodify_mood_history"

MAX_ITUNES_FAVORITES = 12
MAX_HISTORY_ENTRIES = 8
MAX_STORY_CHARS = 220


def _truncate_text(value: str, limit: int) -> str:
    clean = (value or "").strip()
    if len(clean) <= limit:
        return clean
    return clean[: limit - 3].rstrip() + "..."


def get_favorites() -> List[int]:
    """Baca daftar ID lagu favorit dari sesi Flask."""
    favorites = session.get(FAVORITES_KEY, [])
    return [int(song_id) for song_id in favorites]


def add_favorite(song_id: int) -> List[int]:
    """Tambahkan ID lagu katalog ke daftar favorit sesi."""
    favorites = get_favorites()
    song_id = int(song_id)
    if song_id not in favorites:
        favorites.append(song_id)
        session[FAVORITES_KEY] = favorites
        session.modified = True
    return favorites


def remove_favorite(song_id: int) -> List[int]:
    """Hapus ID lagu dari daftar favorit sesi."""
    favorites = get_favorites()
    song_id = int(song_id)
    if song_id in favorites:
        favorites.remove(song_id)
        session[FAVORITES_KEY] = favorites
        session.modified = True
    return favorites


def toggle_favorite(song_id: int) -> bool:
    """Toggle status favorit lagu. Mengembalikan True jika ditambahkan, False jika dihapus."""
    song_id = int(song_id)
    if song_id in get_favorites():
        remove_favorite(song_id)
        return False
    add_favorite(song_id)
    return True


def get_itunes_favorites() -> List[Dict[str, Any]]:
    """Baca daftar ringkas lagu iTunes favorit dari sesi Flask."""
    items = session.get(ITUNES_FAVORITES_KEY, [])
    return [item for item in items if isinstance(item, dict) and item.get("id")]


def get_itunes_favorite_ids() -> List[int]:
    """Baca daftar ID lagu iTunes yang tersimpan di favorit sesi."""
    return [int(item["id"]) for item in get_itunes_favorites()]


def toggle_itunes_favorite(
    song_id: int,
    title: str,
    artist: str,
    listen_url: str = "",
) -> bool:
    """Toggle lagu iTunes pada favorit sesi (maksimal 12 lagu agar cookie tetap ringan)."""
    song_id = int(song_id)
    items = get_itunes_favorites()
    remaining = [item for item in items if int(item["id"]) != song_id]
    if len(remaining) < len(items):
        session[ITUNES_FAVORITES_KEY] = remaining
        session.modified = True
        return False

    new_item = {
        "id": song_id,
        "title": _truncate_text(title, 80) or "Judul tidak tersedia",
        "artist": _truncate_text(artist, 60) or "Artis tidak tersedia",
        "listen_url": (listen_url or "")[:200],
    }
    updated = [new_item] + remaining
    session[ITUNES_FAVORITES_KEY] = updated[:MAX_ITUNES_FAVORITES]
    session.modified = True
    return True


def get_mood_history() -> List[Dict[str, Any]]:
    """Baca riwayat rekomendasi ringkas dari sesi Flask."""
    return session.get(HISTORY_KEY, [])


def add_mood_history(
    story: str,
    detected_mood: str,
    detected_energy: int,
    detected_activity: str,
    top_songs: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Simpan ringkasan hasil rekomendasi terbaru ke sesi dengan batas aman ukuran cookie."""
    history = get_mood_history()
    compact_songs = [
        {
            "id": item.get("id"),
            "title": _truncate_text(str(item.get("title", "")), 60),
            "artist": _truncate_text(str(item.get("artist", "")), 50),
            "score": item.get("score"),
        }
        for item in top_songs[:3]
    ]
    entry = {
        "timestamp": datetime.now().strftime("%d %b %Y, %H:%M"),
        "story": _truncate_text(story, MAX_STORY_CHARS),
        "mood": detected_mood,
        "energy": detected_energy,
        "activity": detected_activity,
        "recommendations": compact_songs,
    }
    history.insert(0, entry)
    session[HISTORY_KEY] = history[:MAX_HISTORY_ENTRIES]
    session.modified = True
    return session[HISTORY_KEY]