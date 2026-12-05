from collections import OrderedDict
import os
import time
import threading
from typing import Any, Callable, Dict, Tuple
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), '..', '..', '.env'))
load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))


def _parse_positive_int(env_name: str, default: int) -> int:
    raw = (os.getenv(env_name) or "").strip()
    if not raw:
        return default
    try:
        val = int(raw)
        return val if val > 0 else default
    except ValueError:
        return default


class RepoCache:
    """Thread-safe in-memory TTL + LRU-bounded cache with request deduplication."""

    def __init__(self, default_ttl: int = 10800, max_entries: int = 200):
        self.default_ttl = default_ttl
        self.max_entries = max_entries
        self._cache: OrderedDict[str, Dict[str, Any]] = OrderedDict()
        self._lock = threading.Lock()
        self._key_locks: Dict[str, threading.Lock] = {}
        self._registry_lock = threading.Lock()

    def _get_key_lock(self, key: str) -> threading.Lock:
        with self._registry_lock:
            if key not in self._key_locks:
                if len(self._key_locks) > self.max_entries * 2:
                    stale = [k for k, lk in self._key_locks.items() if k not in self._cache and not lk.locked()]
                    for k in stale[: self.max_entries]:
                        self._key_locks.pop(k, None)
                self._key_locks[key] = threading.Lock()
            return self._key_locks[key]

    def get(self, key: str) -> Tuple[bool, Any]:
        """Returns (hit, value)."""
        with self._lock:
            if key in self._cache:
                item = self._cache[key]
                if time.time() < item["expires_at"]:
                    self._cache.move_to_end(key)
                    return True, item["value"]
                del self._cache[key]
            return False, None

    def set(self, key: str, value: Any, ttl: int = None) -> None:
        ttl = ttl if ttl is not None else self.default_ttl
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
            self._cache[key] = {
                "value": value,
                "expires_at": time.time() + ttl,
            }
            while len(self._cache) > self.max_entries:
                self._cache.popitem(last=False)

    def get_or_fetch(
        self,
        key: str,
        fetch_fn: Callable[[], Any],
        ttl: int = None,
        cache_hit_callback: Callable[[], None] = None,
    ) -> Any:
        hit, val = self.get(key)
        if hit:
            if cache_hit_callback:
                cache_hit_callback()
            return val

        key_lock = self._get_key_lock(key)
        with key_lock:
            hit, val = self.get(key)
            if hit:
                if cache_hit_callback:
                    cache_hit_callback()
                return val

            val = fetch_fn()
            self.set(key, val, ttl)
            return val


CACHE_TTL = _parse_positive_int("CACHE_TTL", 21600)
CACHE_MAX_ENTRIES = _parse_positive_int("CACHE_MAX_ENTRIES", 200)

global_cache = RepoCache(default_ttl=CACHE_TTL, max_entries=CACHE_MAX_ENTRIES)
