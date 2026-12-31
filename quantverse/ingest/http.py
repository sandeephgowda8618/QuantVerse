"""Polite downloads: rate limited per host, retried, and cached on disk so a rerun resumes."""
import hashlib
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from ..config import settings

# Seconds between requests, from each site's published limits.
SPACING = {"data.sec.gov": 0.12, "www.sec.gov": 0.12, "api.gdeltproject.org": 5.5}
_locks: dict[str, threading.Lock] = {}
_last: dict[str, float] = {}
_guard = threading.Lock()


class NotFound(Exception):
    """The site has no such page."""


def _wait(host: str) -> None:
    with _guard:
        lock = _locks.setdefault(host, threading.Lock())
    with lock:
        pause = _last.get(host, 0) + SPACING.get(host, 0.25) - time.monotonic()
        if pause > 0:
            time.sleep(pause)
        _last[host] = time.monotonic()


def get(url: str, params: dict | None = None, headers: dict | None = None, max_age: float | None = None,
        timeout: float = 25) -> str:
    """Fetch text. `max_age` seconds: how old a cached copy may be (None = keep forever)."""
    full = str(httpx.URL(url, params=params) if params else url)
    path: Path = settings.data_dir / "cache" / f"{hashlib.sha256(full.encode()).hexdigest()[:32]}.txt"
    if path.exists() and (max_age is None or time.time() - path.stat().st_mtime < max_age):
        return path.read_text()
    host, error = urlsplit(full).netloc, None
    for attempt in range(4):
        _wait(host)
        try:
            r = httpx.get(full, headers={"User-Agent": "Market research client"} | (headers or {}),
                          timeout=timeout, follow_redirects=True)
            if r.status_code == 429 or r.status_code >= 500:
                error = httpx.HTTPStatusError(f"{host} returned {r.status_code}", request=r.request, response=r)
            elif r.status_code == 404:
                raise NotFound(full)
            else:
                r.raise_for_status()
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_suffix(f".{threading.get_ident()}")
                tmp.write_text(r.text)
                tmp.replace(path)
                return r.text
        except httpx.TransportError as e:
            error = e
        time.sleep(2 ** attempt)
    raise error
