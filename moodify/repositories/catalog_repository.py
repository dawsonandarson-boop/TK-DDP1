"""Baca dan saring katalog lokal Moodify."""
import json
from pathlib import Path
from typing import Dict, List, Optional, Any

from moodify.models.song import Song

# Mengarah ke Moodify/data/songs.json relatif dari lokasi file ini
DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "songs.json"


def _load_all_songs() -> List[Song]:
    """Memuat seluruh lagu dari file JSON katalog lokal."""
    if not DATA_PATH.exists():
        return []

    with open(DATA_PATH, "r", encoding="utf-8") as file:
        raw_data = json.load(file)

    songs: List[Song] = []
    for item in raw_data:
        songs.append(
            Song(
                id=int(item["id"]),
                title=item["title"],
                artist=item["artist"],
                mood=item.get("mood"),
                energy=int(item["energy"]) if item.get("energy") is not None else None,
                activity=item.get("activity"),
                preview_url=item.get("preview_url"),
                listen_url=item.get("listen_url"),
                youtube_id=item.get("youtube_id"),
            )
        )
    return songs


def list_songs(filters: Optional[Dict[str, Any]] = None) -> List[Song]:
    """Ambil daftar lagu dari katalog lokal dengan opsi penyaringan."""
    songs = _load_all_songs()
    if not filters:
        return songs

    filtered = songs

    # Filter berdasarkan mood (exact match, case-insensitive)
    mood = filters.get("mood")
    if mood:
        mood_clean = mood.strip().lower()
        filtered = [
            s for s in filtered if s.mood and s.mood.lower() == mood_clean
        ]

    # Filter berdasarkan aktivitas (exact match, case-insensitive)
    activity = filters.get("activity")
    if activity:
        activity_clean = activity.strip().lower()
        filtered = [
            s for s in filtered if s.activity and s.activity.lower() == activity_clean
        ]

    # Filter berdasarkan rentang energi (opsional)
    min_energy = filters.get("min_energy")
    if min_energy is not None and str(min_energy).isdigit():
        filtered = [
            s for s in filtered if s.energy is not None and s.energy >= int(min_energy)
        ]

    max_energy = filters.get("max_energy")
    if max_energy is not None and str(max_energy).isdigit():
        filtered = [
            s for s in filtered if s.energy is not None and s.energy <= int(max_energy)
        ]

    # Filter pencarian teks judul/artis di katalog
    query = filters.get("q")
    if query:
        q_clean = query.strip().lower()
        filtered = [
            s
            for s in filtered
            if q_clean in s.title.lower() or q_clean in s.artist.lower()
        ]

    return filtered


def get_song(song_id: int) -> Optional[Song]:
    """Ambil satu lagu katalog berdasarkan ID."""
    songs = _load_all_songs()
    for song in songs:
        if song.id == int(song_id):
            return song
    return None