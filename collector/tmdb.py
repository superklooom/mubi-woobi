"""Minimal TMDB API client — standard library only (no pip install needed).

Works with either the short "API Key" (v3) or the long "API Read Access Token"
(starts with "eyJ"). Includes a global rate limiter and retries on 429 / 5xx.
"""
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.themoviedb.org/3"


class TMDBAuthError(SystemExit):
    pass


class TMDB:
    def __init__(self, key: str, requests_per_second: float = 25):
        self.key = (key or "").strip()
        if not self.key:
            raise TMDBAuthError("חסר מפתח TMDB: הגדר את הסוד TMDB_API_KEY")
        self.bearer = self.key.startswith("eyJ")
        self.min_interval = 1.0 / requests_per_second
        self._lock = threading.Lock()
        self._next_slot = 0.0
        self.calls = 0

    def _throttle(self):
        with self._lock:
            now = time.monotonic()
            slot = max(now, self._next_slot)
            self._next_slot = slot + self.min_interval
        wait = slot - time.monotonic()
        if wait > 0:
            time.sleep(wait)

    def get(self, path: str, **params):
        """GET a TMDB endpoint. Returns parsed JSON, or None on 404."""
        params = {k: v for k, v in params.items() if v is not None}
        headers = {"Accept": "application/json", "User-Agent": "mubi-global-explorer/1.0"}
        if self.bearer:
            headers["Authorization"] = f"Bearer {self.key}"
        else:
            params["api_key"] = self.key
        url = f"{API}{path}?{urllib.parse.urlencode(params)}"

        last_error = None
        for attempt in range(6):
            self._throttle()
            try:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=30) as resp:
                    with self._lock:
                        self.calls += 1
                    return json.load(resp)
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    return None
                if e.code == 401:
                    raise TMDBAuthError("TMDB החזיר 401: המפתח לא תקין")
                if e.code == 429 or e.code >= 500:
                    retry_after = e.headers.get("Retry-After")
                    delay = float(retry_after) if retry_after else 2 ** attempt
                    time.sleep(min(delay, 60))
                    last_error = e
                    continue
                raise
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                last_error = e
                time.sleep(min(2 ** attempt, 60))
        raise RuntimeError(f"TMDB request failed after retries: {path} ({last_error})")
