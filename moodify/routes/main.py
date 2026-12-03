"""Route halaman Moodify."""
from flask import Blueprint, redirect, render_template, request, url_for
from moodify.services.search_service import search_songs, get_song_detail
from moodify.services.lyrics_service import find_lyrics_snippet
from moodify.services.motivation_service import create_message
<<<<<<< HEAD
from moodify.services.recommendation_service import recommend_from_story
from moodify.repositories import catalog_repository, session_repository
=======
"""
Jadi Flask itu sebuah framework python yang digunakan untuk membuat sebuah web sederhana, dalam membuat sebuah web di Flask kita perlu untuk
mendefinisikan sebuah varibel yang menjadi app menggunakan main_bp = Blueprint, membuat kelompok route bernama main, __name__ berguna untuk
memberi tahu flask lokasi dari bluprint in. Ada beberapa fungsi yang cukup banyak digunakan dalam flask contohnya render_template untuk
merender html yang diberikan, ada juga request yang digunakan untuk membuat http request dan juga response (form.get untuk mengambil req dari kita
, ) 
"""
# mengambil fungsi dari file lain
>>>>>>> 6d849fbd26b2d5bd98ec2cc8cad11b9adacb107e

main_bp = Blueprint("main", __name__)


@main_bp.get("/")
def home():
    return render_template("home.html")


@main_bp.route("/search", methods=["GET", "POST"])
def search():
    query = ""
    results = []
    error = None
    selected_mood = ""

    if request.method == "POST":
        query = request.form.get("query", "").strip()
        search_type = request.form.get("search_type", "title_artist")
        selected_mood = request.form.get("mood", "")
        results, error, prompt_info = search_songs(query, search_type, selected_mood)
<<<<<<< HEAD
=======
        if prompt_info and selected_mood:
            prompt_info["mood"] = selected_mood
>>>>>>> 6d849fbd26b2d5bd98ec2cc8cad11b9adacb107e
    else:
        prompt_info = None

    return render_template(
<<<<<<< HEAD
        "search_results.html",
        results=results,
        query=query,
        error=error,
        prompt_info=prompt_info,
=======
        "search_results.html", results=results, query=query, error=error,
        prompt_info=prompt_info, selected_mood=selected_mood,
>>>>>>> 6d849fbd26b2d5bd98ec2cc8cad11b9adacb107e
    )


@main_bp.route("/recommend", methods=["GET", "POST"])
def recommend():
    story = ""
    detected = None
    recommendations = None
    error = None

    if request.method == "POST":
        story = request.form.get("story", "").strip()
    else:
        story = request.args.get("story", "").strip()

    if story:
        result = recommend_from_story(story, catalog_repository)
        detected = result["detected"]
        recommendations = result["recommendations"]

        # Simpan ringkasan 3 lagu teratas ke riwayat sesi browser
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
    elif request.method == "POST":
        error = "Silakan tulis ceritamu terlebih dahulu untuk mendapatkan rekomendasi."

    return render_template(
        "recommendations.html",
        story=story,
        detected=detected,
        recommendations=recommendations,
        favorite_ids=session_repository.get_favorites(),
        error=error,
    )


@main_bp.get("/catalog")
def catalog():
    filters = {
        "q": request.args.get("q", "").strip(),
        "mood": request.args.get("mood", "").strip(),
        "activity": request.args.get("activity", "").strip(),
    }
    songs = catalog_repository.list_songs(filters=filters)
    favorite_ids = session_repository.get_favorites()

    return render_template(
        "catalog.html",
        songs=songs,
        filters=filters,
        favorite_ids=favorite_ids,
    )


@main_bp.post("/favorites/toggle/<int:song_id>")
def toggle_favorite(song_id):
    session_repository.toggle_favorite(song_id)
    next_url = request.form.get("next") or request.referrer or url_for("main.catalog")
    return redirect(next_url)


@main_bp.get("/favorites")
def favorites():
    favorite_ids = session_repository.get_favorites()
    favorite_songs = []
    for song_id in favorite_ids:
        song = catalog_repository.get_song(song_id)
        if song:
            favorite_songs.append(song)

    return render_template("favorites.html", songs=favorite_songs)


@main_bp.get("/history")
def history():
    entries = session_repository.get_mood_history()
    return render_template("history.html", entries=entries)


@main_bp.get("/song/<int:song_id>")
def song_detail(song_id):
    song, error = get_song_detail(song_id)
    lyrics = None
    message = None
    if song:
        lyrics = find_lyrics_snippet(
            song["title"], song["artist"], song["album"], song["duration"]
        )
        message = create_message("")
    return render_template(
        "song_detail.html",
        song=song,
        song_id=song_id,
        lyrics=lyrics,
        message=message,
        error=error,
    )