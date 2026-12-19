from collections import OrderedDict
from threading import Lock
from time import monotonic
from typing import Any
from app.core.config import CACHE_TTL_SECONDS

MAX_CACHE_ENTRIES = 512
_cache: OrderedDict[str, tuple[float, Any]] = OrderedDict()
_lock = Lock()


def get(key: str):
    with _lock:
        item = _cache.get(key)
        if not item:
            return None
        if monotonic() - item[0] > CACHE_TTL_SECONDS:
            _cache.pop(key, None)
            return None
        _cache.move_to_end(key)
        return item[1]


def cache_set(key: str, value: Any):
    with _lock:
        _cache[key] = (monotonic(), value)
        _cache.move_to_end(key)
        while len(_cache) > MAX_CACHE_ENTRIES:
            _cache.popitem(last=False)
    return value


def set(key: str, value: Any):  # backward-compatible alias
    return cache_set(key, value)


def clear():
    with _lock:
        _cache.clear()
