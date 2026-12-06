"""Client Gemini bersama dengan timeout singkat dan reuse koneksi."""
import os
import threading

_CLIENT_LOCK = threading.Lock()
_CLIENTS = {}


def get_gemini_model() -> str:
    """Ambil nama model Gemini dari env atau default."""
    return os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip() or "gemini-3.8-flash"


def get_gemini_client(timeout_ms: int = 4000):
    """Buat atau ambil ulang genai.Client dengan timeout singkat dan tanpa retry panjang."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    cache_key = (api_key, timeout_ms)
    with _CLIENT_LOCK:
        cached = _CLIENTS.get(cache_key)
        if cached is not None:
            return cached

        from google import genai
        from google.genai import types

        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=timeout_ms,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )
        _CLIENTS[cache_key] = client
        return client
