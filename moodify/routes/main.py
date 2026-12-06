"""Route halaman Moodify."""
from concurrent.futures import ThreadPoolExecutor
from flask import Blueprint, redirect, render_template, request, url_for
from moodify.services.search_service import search_songs, get_song_detail
from moodify.services.lyrics_service import find_lyrics_snippet
from moodify.services.motivation_service import create_message
from moodify.services.recommendation_service import recommend_from_story
from moodify.services.youtube_service import find_youtube_video
from moodify.repositories import catalog_repository, session_repository

"""
Jadi Flask itu sebuah framework python yang digunakan untuk membuat sebuah web sederhana, dalam membuat sebuah web di Flask kita perlu untuk
mendefinisikan sebuah varibel yang menjadi app menggunakan main_bp = Blueprint, membuat kelompok route bernama main, __name__ berguna untuk
memberi tahu flask lokasi dari bluprint in. Ada beberapa fungsi yang cukup banyak digunakan dalam flask contohnya render_template untuk
merender html yang diberikan, ada juga request yang digunakan untuk membuat http request dan juga response (form.get untuk mengambil req dari kita
, ) 
"""
# mengambil fungsi dari file lain

main_bp = Blueprint("main", __name__)


@main_bp.get("/")
def home():
    return render_template("home.html")


@main_bp.route("/search", methods=["GET", "POST"])
def search():
    source = request.form if request.method == "POST" else request.args
    query = source.get("query", "").strip()
    search_type = source.get("search_type", "title_artist")
    selected_mood = source.get("mood", "").strip()

    results = []
    error = None
    prompt_info = None
    if query:
        results, error, prompt_info = search_songs(query, search_type, selected_mood)
        if prompt_info and selected_mood:
            prompt_info["mood"] = selected_mood

    return render_template(
        "search_results.html",
        results=results,
        query=query,
        error=error,
        prompt_info=prompt_info,
        selected_mood=selected_mood,
        itunes_favorite_ids=session_repository.get_itunes_favorite_ids(),
    )


@main_bp.route("/recommend", methods=["GET", "POST"])
def recommend():
    story = ""
    detected = None
    recommendations = None
    error = None

    if request.method == "POST":
        story = request.form.get("story", "").strip()
        if not story:
            error = "Silakan tulis ceritamu terlebih dahulu untuk mendapatkan rekomendasi."
    else:
        story = request.args.get("story", "").strip()

    if story:
        result = recommend_from_story(story, catalog_repository)
        detected = result["detected"]
        recommendations = result["recommendations"]

        # Riwayat hanya disimpan saat POST, supaya refresh/back tidak dobel.
        if request.method == "POST":
            top_songs_summary = [
                {
                    "id": item["song"].id,
                    "title": item["song"].title,
                    "artist": item["song"].artist,
                    "score": item["score"],
                }
                for item in recommendations[:3]
            ]
            session_repository.add_mood_history(
                story=story,
                detected_mood=detected["mood"],
                detected_energy=detected["energy"],
                detected_activity=detected["activity"],
                top_songs=top_songs_summary,
            )

    return render_template(
        "recommendations.html",
        story=story,
        detected=detected,
        recommendations=recommendations,
        favorite_ids=session_repository.get_favorites(),
        error=error,
    )


def _build_catalog_itunes_query(filters):
    """Tentukan kata kunci pencarian iTunes dari filter halaman katalog."""
    if filters["q"]:
        return filters["q"]

    mood_terms = {
        "senang": "happy",
        "sedih": "sad",
        "tenang": "relaxing",
        "semangat": "motivational",
        "fokus": "focus study",
    }
    activity_terms = {
        "belajar": "study",
        "olahraga": "workout",
        "perjalanan": "road trip",
        "santai": "chill",
        "tidur": "sleep",
    }
    parts = []
    if filters["mood"]:
        parts.append(mood_terms.get(filters["mood"], filters["mood"]))
    if filters["activity"]:
        parts.append(activity_terms.get(filters["activity"], filters["activity"]))
    return " ".join(parts).strip()


@main_bp.get("/catalog")
def catalog():
    filters = {
        "q": request.args.get("q", "").strip(),
        "mood": request.args.get("mood", "").strip(),
        "activity": request.args.get("activity", "").strip(),
    }
    songs = catalog_repository.list_songs(filters=filters)
    favorite_ids = session_repository.get_favorites()

    has_active_filter = any(filters.values())
    itunes_results = []
    itunes_error = None
    itunes_query = _build_catalog_itunes_query(filters) if has_active_filter else ""
    if itunes_query:
        itunes_results, itunes_error, _ = search_songs(itunes_query, search_type="title_artist")

    return render_template(
        "catalog.html",
        songs=songs,
        filters=filters,
        favorite_ids=favorite_ids,
        itunes_favorite_ids=session_repository.get_itunes_favorite_ids(),
        has_active_filter=has_active_filter,
        itunes_results=itunes_results,
        itunes_error=itunes_error,
    )


def _safe_internal_path(candidate, fallback):
    """Hanya izinkan path internal agar aman dari open redirect."""
    if candidate and candidate.startswith("/") and not candidate.startswith("//"):
        return candidate
    return fallback


@main_bp.post("/favorites/toggle/<int:song_id>")
def toggle_favorite(song_id):
    session_repository.toggle_favorite(song_id)
    next_url = _safe_internal_path(
        request.form.get("next") or request.referrer,
        url_for("main.catalog"),
    )
    return redirect(next_url)


@main_bp.post("/favorites/itunes/toggle/<int:song_id>")
def toggle_itunes_favorite(song_id):
    session_repository.toggle_itunes_favorite(
        song_id=song_id,
        title=request.form.get("title", ""),
        artist=request.form.get("artist", ""),
        listen_url=request.form.get("listen_url", ""),
    )
    next_url = _safe_internal_path(
        request.form.get("next") or request.referrer,
        url_for("main.favorites"),
    )
    return redirect(next_url)


@main_bp.get("/favorites")
def favorites():
    favorite_ids = session_repository.get_favorites()
    favorite_songs = []
    for song_id in favorite_ids:
        song = catalog_repository.get_song(song_id)
        if song:
            favorite_songs.append(song)

    return render_template(
        "favorites.html",
        songs=favorite_songs,
        itunes_songs=session_repository.get_itunes_favorites(),
    )


@main_bp.get("/history")
def history():
    entries = session_repository.get_mood_history()
    return render_template("history.html", entries=entries)


def _build_song_detail_context(song, mood_hint=""):
    """Siapkan lirik, pesan motivasi, dan pemutar YouTube secara paralel."""
    mood_value = song.get("mood") or mood_hint or ""
    with ThreadPoolExecutor(max_workers=3) as executor:
        lyrics_future = executor.submit(
            find_lyrics_snippet,
            song["title"],
            song["artist"],
            song.get("album") or "",
            song.get("duration") or 0,
        )
        youtube_future = executor.submit(
            find_youtube_video,
            song["title"],
            song["artist"],
            song.get("youtube_id"),
        )
        message_future = executor.submit(
            create_message,
            mood_value,
            True,
            song["title"],
            song["artist"],
        )
        lyrics = lyrics_future.result()
        youtube = youtube_future.result()
        message = message_future.result()
    return lyrics, youtube, message


@main_bp.get("/song/<int:song_id>")
def song_detail(song_id):
    song, error = get_song_detail(song_id)
    mood_hint = request.args.get("mood", "").strip()
    back_url = _safe_internal_path(
        request.args.get("back"),
        request.referrer or url_for("main.home"),
    )
    lyrics = None
    youtube = None
    message = None
    is_favorite = False
    if song:
        if mood_hint and not song.get("mood"):
            song["mood"] = mood_hint
        lyrics, youtube, message = _build_song_detail_context(song, mood_hint=mood_hint)
        is_favorite = song_id in session_repository.get_itunes_favorite_ids()
    return render_template(
        "song_detail.html",
        song=song,
        song_id=song_id,
        lyrics=lyrics,
        youtube=youtube,
        message=message,
        error=error,
        is_favorite=is_favorite,
        is_catalog=False,
        back_url=back_url,
    )


@main_bp.get("/catalog/<int:song_id>")
def catalog_song_detail(song_id):
    back_url = _safe_internal_path(
        request.args.get("back"),
        request.referrer or url_for("main.catalog"),
    )
    catalog_song = catalog_repository.get_song(song_id)
    if not catalog_song:
        return render_template(
            "song_detail.html",
            song=None,
            song_id=song_id,
            lyrics=None,
            youtube=None,
            message=None,
            error="Lagu tidak ditemukan di katalog lokal.",
            is_favorite=False,
            is_catalog=True,
            back_url=back_url,
        )

    song = {
        "id": catalog_song.id,
        "title": catalog_song.title,
        "artist": catalog_song.artist,
        "album": None,
        "cover_url": None,
        "preview_url": catalog_song.preview_url,
        "listen_url": catalog_song.listen_url,
        "duration": 0,
        "genre": None,
        "release_date": None,
        "mood": catalog_song.mood,
        "energy": catalog_song.energy,
        "activity": catalog_song.activity,
        "youtube_id": catalog_song.youtube_id,
        "source": "Katalog lokal",
    }
    lyrics, youtube, message = _build_song_detail_context(song)
    return render_template(
        "song_detail.html",
        song=song,
        song_id=song_id,
        lyrics=lyrics,
        youtube=youtube,
        message=message,
        error=None,
        is_favorite=song_id in session_repository.get_favorites(),
        is_catalog=True,
        back_url=back_url,
    )