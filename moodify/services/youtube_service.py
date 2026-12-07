"""Layanan pencarian video YouTube untuk pemutar embed lagu penuh."""
import html
import json
import os
import re
import threading
import time
from typing import Any, Dict, Iterator, List, Optional, Tuple
from urllib.parse import urlencode

import requests

YOUTUBE_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
YOUTUBE_EMBED_BASE = "https://www.youtube-nocookie.com/embed/"
YOUTUBE_WATCH_BASE = "https://www.youtube.com/watch?v="
YOUTUBE_SEARCH_BASE = "https://www.youtube.com/results?"

CACHE_TTL_SECONDS = 60 * 60 * 24  # 24 jam
MAX_CACHE_SIZE = 256

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "id-ID,id;q=0.9,en;q=0.8",
}

_INITIAL_DATA_RE = re.compile(r"var ytInitialData\s*=\s*(\{.+?\});</script>", re.S)

# Kanal label resmi yang tidak selalu memakai nama artis di judul video.
OFFICIAL_CHANNEL_HINTS = (
    "vevo", "topic", "gp records", "aquarius", "musica",
    "sony music", "hits records", "sun eater", "demajors", "nagaswara",
    "universal music", "warner music", "trinity optima",
)

_CACHE_LOCK = threading.Lock()
_VIDEO_CACHE: Dict[Tuple[str, str], Tuple[float, Dict[str, Any]]] = {}
_SESSION = requests.Session()
_SESSION.headers.update(BROWSER_HEADERS)


def build_youtube_search_url(title: str, artist: str = "") -> str:
    """Bangun URL pencarian YouTube sebagai tautan cadangan."""
    query = f"{title} {artist}".strip()
    return f"{YOUTUBE_SEARCH_BASE}{urlencode({'search_query': query})}"


def _runs_text(value: Any) -> str:
    """Ambil teks dari format runs/simpleText milik YouTube."""
    if not isinstance(value, dict):
        return ""
    if value.get("simpleText"):
        return html.unescape(value["simpleText"])
    runs = value.get("runs") or []
    return html.unescape("".join(str(run.get("text") or "") for run in runs))


def _iter_video_renderers(node: Any) -> Iterator[Dict[str, Any]]:
    """Telusuri ytInitialData dan hasilkan semua videoRenderer."""
    if isinstance(node, dict):
        renderer = node.get("videoRenderer")
        if isinstance(renderer, dict):
            yield renderer
        for value in node.values():
            yield from _iter_video_renderers(value)
    elif isinstance(node, list):
        for value in node:
            yield from _iter_video_renderers(value)


def _search_youtube_html(query: str) -> Optional[List[Dict[str, Any]]]:
    """Cadangan tanpa API key: baca hasil pencarian publik YouTube."""
    try:
        response = _SESSION.get(
            YOUTUBE_SEARCH_BASE,
            params={"search_query": query, "hl": "id", "gl": "ID"},
            cookies={"CONSENT": "YES+1"},
            timeout=8,
        )
        response.raise_for_status()
    except requests.RequestException:
        return None

    match = _INITIAL_DATA_RE.search(response.text)
    if not match:
        return None
    try:
        initial_data = json.loads(match.group(1))
    except ValueError:
        return None

    items: List[Dict[str, Any]] = []
    for renderer in _iter_video_renderers(initial_data):
        video_id = renderer.get("videoId")
        if not video_id:
            continue
        # Lewati siaran langsung dan video yang belum tayang.
        badges = renderer.get("badges") or []
        labels = " ".join(
            str((badge.get("metadataBadgeRenderer") or {}).get("label") or "")
            for badge in badges
        ).upper()
        if "LIVE" in labels or renderer.get("upcomingEventData"):
            continue
        items.append(
            {
                "id": {"videoId": video_id},
                "snippet": {
                    "title": _runs_text(renderer.get("title")),
                    "channelTitle": _runs_text(renderer.get("ownerText"))
                    or _runs_text(renderer.get("longBylineText")),
                },
            }
        )
        if len(items) >= 8:
            break
    return items


def _build_result(
    *,
    status: str,
    search_url: str,
    video_id: Optional[str] = None,
    video_title: Optional[str] = None,
    channel_title: Optional[str] = None,
) -> Dict[str, Any]:
    if video_id:
        return {
            "status": status,
            "video_id": video_id,
            "embed_url": f"{YOUTUBE_EMBED_BASE}{video_id}?rel=0",
            "watch_url": f"{YOUTUBE_WATCH_BASE}{video_id}",
            "search_url": search_url,
            "video_title": video_title,
            "channel_title": channel_title,
        }
    return {
        "status": status,
        "video_id": None,
        "embed_url": None,
        "watch_url": None,
        "search_url": search_url,
        "video_title": None,
        "channel_title": None,
    }


def _score_candidate(item: Dict[str, Any], title: str, artist: str) -> int:
    """Beri skor kandidat video supaya audio/video resmi lebih diprioritaskan."""
    snippet = item.get("snippet") or {}
    video_title = html.unescape(snippet.get("title") or "").casefold()
    channel = html.unescape(snippet.get("channelTitle") or "").casefold()
    song_title = title.casefold().strip()
    song_artist = artist.casefold().strip()
    artist_parts = [
        part.strip()
        for part in re.split(r"\s*(?:&|,|ft\.?|feat\.?|\bx\b)\s*", song_artist)
        if len(part.strip()) >= 3
    ]

    score = 0
    title_position = video_title.find(song_title) if song_title else -1
    if title_position >= 0:
        score += 3

    artist_positions = [
        video_title.find(part) for part in artist_parts if part in video_title
    ]
    if artist_positions:
        artist_position = min(artist_positions)
        if title_position >= 0 and artist_position < title_position:
            # Judul diawali nama artis, pola paling umum untuk audio resmi.
            score += 3
        elif title_position >= 0 and artist_position > title_position:
            # Artis hanya disebut di kurung, biasanya cover atau versi orang lain.
            score += 1
        else:
            score += 2
    elif song_artist and song_artist in video_title:
        score += 2

    if any(tag in video_title for tag in ("official audio", "official music video", "official video")):
        score += 3

    channel_is_official = (
        any(part in channel for part in artist_parts)
        or any(hint in channel for hint in OFFICIAL_CHANNEL_HINTS)
    )
    if channel_is_official:
        score += 5

    is_lyric = "lyrics" in video_title or "lirik" in video_title
    if is_lyric:
        score += 1
        if not channel_is_official:
            score -= 2

    if ("lirik" in channel or "lyric" in channel) and not channel_is_official:
        score -= 3

    for penalty in ("cover", "karaoke", "reaction", "tutorial", "sped up", "slowed"):
        if penalty in video_title and penalty not in song_title:
            score -= 3
    return score


def _pick_best_video(items: List[Dict[str, Any]], title: str, artist: str) -> Optional[Dict[str, str]]:
    """Pilih kandidat video embeddable terbaik dari hasil YouTube."""
    candidates: List[Tuple[int, int, Dict[str, str]]] = []
    for index, item in enumerate(items):
        video_id = (item.get("id") or {}).get("videoId")
        if not video_id:
            continue
        snippet = item.get("snippet") or {}
        score = _score_candidate(item, title, artist)
        # Gunakan -index agar urutan asli API tetap menang saat skor seri.
        candidates.append((
            score,
            -index,
            {
                "video_id": video_id,
                "video_title": html.unescape(snippet.get("title") or ""),
                "channel_title": html.unescape(snippet.get("channelTitle") or ""),
            },
        ))

    if not candidates:
        return None
    candidates.sort(key=lambda entry: (entry[0], entry[1]), reverse=True)
    return candidates[0][2]


def _get_cached(cache_key: Tuple[str, str]) -> Optional[Dict[str, Any]]:
    with _CACHE_LOCK:
        cached = _VIDEO_CACHE.get(cache_key)
        if not cached:
            return None
        expires_at, payload = cached
        if time.monotonic() > expires_at:
            _VIDEO_CACHE.pop(cache_key, None)
            return None
        return dict(payload)


def _set_cached(cache_key: Tuple[str, str], payload: Dict[str, Any]) -> None:
    with _CACHE_LOCK:
        if len(_VIDEO_CACHE) >= MAX_CACHE_SIZE:
            oldest_key = next(iter(_VIDEO_CACHE))
            _VIDEO_CACHE.pop(oldest_key, None)
        _VIDEO_CACHE[cache_key] = (time.monotonic() + CACHE_TTL_SECONDS, dict(payload))


def find_youtube_video(
    title: str,
    artist: str = "",
    preferred_video_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Cari video YouTube yang bisa di-embed untuk judul dan artis lagu."""
    clean_title = (title or "").strip()
    clean_artist = (artist or "").strip()
    search_url = build_youtube_search_url(clean_title, clean_artist)

    if preferred_video_id:
        return _build_result(
            status="ok",
            search_url=search_url,
            video_id=preferred_video_id.strip(),
        )

    if not clean_title:
        return _build_result(status="not_found", search_url=search_url)

    cache_key = (clean_title.casefold(), clean_artist.casefold())
    cached = _get_cached(cache_key)
    if cached:
        return cached

    api_key = os.getenv("YOUTUBE_API_KEY", "").strip()
    query = f"{clean_title} - {clean_artist}".strip(" -")

    if api_key:
        params = {
            "part": "snippet",
            "q": query,
            "type": "video",
            "videoEmbeddable": "true",
            "maxResults": 5,
            "key": api_key,
        }
        try:
            response = _SESSION.get(YOUTUBE_SEARCH_URL, params=params, timeout=5)
            response.raise_for_status()
            payload = response.json()
        except (requests.RequestException, ValueError):
            return _build_result(status="unavailable", search_url=search_url)
        items = payload.get("items") or []
    else:
        # Tanpa API key, coba pencarian publik sebagai cadangan yang tetap ramah pengguna.
        items = _search_youtube_html(query)
        if items is None:
            return _build_result(status="missing_api_key", search_url=search_url)

    best = _pick_best_video(items, clean_title, clean_artist)
    if not best:
        result = _build_result(status="not_found", search_url=search_url)
        _set_cached(cache_key, result)
        return result

    result = _build_result(
        status="ok",
        search_url=search_url,
        video_id=best["video_id"],
        video_title=best["video_title"],
        channel_title=best["channel_title"],
    )
    _set_cached(cache_key, result)
    return result
