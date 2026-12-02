"""Penyimpanan favorit dan riwayat yang terikat sesi browser."""
from datetime import datetime
from typing import Any, Dict, List
from flask import session

FAVORITES_KEY = "moodify_favorites"
HISTORY_KEY = "moodify_mood_history"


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
    """Simpan ringkasan hasil rekomendasi terbaru ke sesi (maksimal 10 riwayat terakhir)."""
    history = get_mood_history()
    entry = {
        "timestamp": datetime.now().strftime("%d %b %Y, %H:%M"),
        "story": story.strip(),
        "mood": detected_mood,
        "energy": detected_energy,
        "activity": detected_activity,
        "recommendations": top_songs[:3],  # Simpan ringkasan 3 lagu teratas
    }
    history.insert(0, entry)
    session[HISTORY_KEY] = history[:10]
    session.modified = True
    return session[HISTORY_KEY]