"""Rekomendasi katalog lokal dengan aturan/skor milik Moodify."""
import re
from typing import Any, Dict, List

# Kamus kata kunci untuk memperkirakan mood dari cerita pengguna
MOOD_KEYWORDS: Dict[str, List[str]] = {
    "sedih": [
        "sedih", "galau", "patah hati", "kecewa", "menangis", "nangis",
        "rindu", "kangen", "kehilangan", "putus", "sepi", "murung", "hampa",
    ],
    "senang": [
        "senang", "bahagia", "gembira", "ceria", "seru", "tertawa",
        "asyik", "menang", "lulus", "berhasil", "suka", "rayakan",
    ],
    "semangat": [
        "semangat", "termotivasi", "bangkit", "gas", "optimis", "percaya diri",
        "juara", "berjuang", "energi", "gebu", "heboh", "antusias",
    ],
    "tenang": [
        "tenang", "damai", "santai", "lelah", "capek", "istirahat",
        "nyaman", "rileks", "adem", "hujan", "senja", "ngantuk",
    ],
    "fokus": [
        "fokus", "konsentrasi", "serius", "ujian", "tugas", "deadline",
        "skripsi", "coding", "ngoding", "baca", "mikir", "belajar",
    ],
}

# Kamus kata kunci untuk memperkirakan aktivitas dari cerita pengguna
ACTIVITY_KEYWORDS: Dict[str, List[str]] = {
    "belajar": [
        "belajar", "tugas", "ujian", "kuliah", "sekolah", "baca",
        "nugas", "skripsi", "coding", "ngoding", "kerja", "kantor",
    ],
    "olahraga": [
        "olahraga", "lari", "jogging", "gym", "workout", "sepeda",
        "futsal", "basket", "angkat beban", "keringat", "latihan",
        "ngegym", "senam",
    ],
    "perjalanan": [
        "jalan", "perjalanan", "kereta", "krl", "stasiun", "bus", "mobil",
        "motor", "macet", "pulang", "berangkat", "traveling", "liburan",
        "nyetir", "mengemudi", "kemudi", "jalan-jalan",
    ],
    "tidur": [
        "tidur", "ngantuk", "rebahan", "malam", "kasur", "begadang",
        "merem", "istirahat malam", "mimpi",
    ],
    "santai": [
        "santai", "nongkrong", "kopi", "ngopi", "sore", "hujan",
        "duduk", "me time", "gabut", "akhir pekan", "weekend",
    ],
}

# Nilai energi bawaan (skala 1-10) berdasarkan mood jika tidak ada kata kunci energi khusus
DEFAULT_ENERGY_BY_MOOD: Dict[str, int] = {
    "sedih": 3,
    "tenang": 3,
    "fokus": 4,
    "senang": 7,
    "semangat": 9,
}


def _tokenize(text: str) -> str:
    """Normalisasi teks cerita menjadi huruf kecil tanpa tanda baca berlebih."""
    cleaned = re.sub(r"[^\w\s]", " ", text.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def _detect_category(
    normalized_text: str, keyword_map: Dict[str, List[str]], default_value: str
) -> str:
    """Hitung kecocokan kata kunci terbanyak untuk menentukan kategori."""
    scores: Dict[str, int] = {category: 0 for category in keyword_map}
    for category, keywords in keyword_map.items():
        for kw in keywords:
            if kw in normalized_text:
                scores[category] += 1

    best_category = max(scores, key=lambda k: scores[k])
    return best_category if scores[best_category] > 0 else default_value


def _estimate_energy(normalized_text: str, detected_mood: str, detected_activity: str) -> int:
    """Perkirakan tingkat energi (1-10) berdasarkan kata kunci intensitas, aktivitas, dan mood."""
    base_energy = DEFAULT_ENERGY_BY_MOOD.get(detected_mood, 5)

    if detected_activity == "olahraga":
        base_energy = max(base_energy, 8)
    elif detected_activity == "tidur":
        base_energy = min(base_energy, 3)

    high_energy_words = ["sangat", "banget", "heboh", "kencang", "lari", "semangat", "berapi"]
    low_energy_words = ["lemas", "capek", "lelah", "pelan", "ngantuk", "sunyi", "sepi"]

    for word in high_energy_words:
        if word in normalized_text:
            base_energy += 1
    for word in low_energy_words:
        if word in normalized_text:
            base_energy -= 1

    return max(1, min(10, base_energy))


def recommend_from_story(story: str, catalog_repository: Any) -> Dict[str, Any]:
    """Perkirakan mood, energi, aktivitas, lalu beri skor lagu katalog."""
    normalized_text = _tokenize(story or "")

    detected_mood = _detect_category(normalized_text, MOOD_KEYWORDS, default_value="tenang")
    detected_activity = _detect_category(normalized_text, ACTIVITY_KEYWORDS, default_value="santai")
    detected_energy = _estimate_energy(normalized_text, detected_mood, detected_activity)

    songs = catalog_repository.list_songs()
    scored_results: List[Dict[str, Any]] = []

    for song in songs:
        score = 0
        reasons: List[str] = []

        # 1. Penilaian Mood (bobot 50)
        if song.mood and song.mood.lower() == detected_mood:
            score += 50
            reasons.append(f"Mood cocok ({song.mood})")

        # 2. Penilaian Aktivitas (bobot 30)
        if song.activity and song.activity.lower() == detected_activity:
            score += 30
            reasons.append(f"Aktivitas sesuai ({song.activity})")

        # 3. Penilaian Energi (bobot maksimal 20)
        if song.energy is not None:
            energy_diff = abs(detected_energy - song.energy)
            energy_score = max(0, 20 - (energy_diff * 2))
            score += energy_score
            if energy_diff <= 1:
                reasons.append(f"Tingkat energi pas ({song.energy}/10)")
            elif energy_score > 0:
                reasons.append(f"Energi cukup mendekati ({song.energy}/10)")

        if not reasons:
            reasons.append("Pilihan alternatif dari katalog lokal")

        scored_results.append(
            {
                "song": song,
                "score": score,
                "reasons": reasons,
            }
        )

    # Urutkan dari skor tertinggi ke terendah
    scored_results.sort(key=lambda item: item["score"], reverse=True)

    return {
        "detected": {
            "mood": detected_mood,
            "energy": detected_energy,
            "activity": detected_activity,
        },
        "recommendations": scored_results,
    }