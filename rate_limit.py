"""Small in-memory sliding-window limiter. Counts are per server process."""
import threading
import time
from collections import defaultdict, deque

_hits = defaultdict(deque)
_lock = threading.Lock()


def allow(key, limit, seconds, now=None):
    now = time.monotonic() if now is None else now
    with _lock:
        hits = _hits[key]
        while hits and hits[0] <= now - seconds:
            hits.popleft()
        if len(hits) >= limit:
            return False
        hits.append(now)
        return True
