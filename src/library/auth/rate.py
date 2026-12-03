"""How many requests one API key may make (API keys plan, task 8).

A sliding minute per key: at most `KEY_REQUESTS_PER_MINUTE` accepted requests in any 60 s; the next is a 429 with
`code: rate_limited` and `Retry-After`, the seconds until the oldest accepted one leaves the window. Only accepted
requests count, so a client that keeps hammering gets room back exactly when its oldest request ages out, and no
count of refusals ever switches the limit off (abuser-controlled-exemption). Per key: another key of the same owner,
and the owner's session in the panel, have their own room.

120 a minute (two a second on average) is the plan's figure: well above what a script or an AI agent following
`/llms.txt` needs (list, read the state, resolve, add, build, follow the job), and low enough that one leaked key
cannot keep the app busy. What a key costs at Modrinth is limited apart, by the Modrinth limiter
(`src/library/api/limiter.py`, `quota_user`).

**In process.** The windows live in this process's memory: the app runs as a single uvicorn process (the same premise
as the Modrinth limiter, in-process-guarantees). A second worker would give each key twice the room; a restart
forgets the windows. Both only loosen a courtesy limit, never a permission: what a key may do is checked in the
services on every request.
"""
import math
import time
from collections import deque
from collections.abc import Callable

from src.exceptions import HTTP_429_TOO_MANY_REQUESTS

KEY_REQUESTS_PER_MINUTE = 120
WINDOW = 60.0


class KeyRateLimited(HTTP_429_TOO_MANY_REQUESTS):
    """A key past its requests of the minute: `Retry-After` says when there is room for one more."""
    code = "rate_limited"

    def __init__(self, seconds: float, per_minute: int) -> None:
        wait = max(1, math.ceil(seconds))
        super().__init__(f"Too many requests with this API key: at most {per_minute} a minute; try again in "
                         f"{wait} s", seconds, code="rate_limited")
        self.headers = {"Retry-After": str(wait)}


class KeyRate:
    """The sliding minute of every key that made a request, by the key's id. `ApiKeyService.key_resolve` counts a
    key only once it resolved, so only real keys (at most 10 per user) ever take a place here, never a guessed one."""

    def __init__(self, per_minute: int = KEY_REQUESTS_PER_MINUTE,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.per_minute = per_minute
        self.clock = clock
        self.sent: dict[str, deque[float]] = {}

    def take(self, key_id: str) -> None:
        """Count one request of `key_id`, or refuse it with KeyRateLimited (then it does not count)."""
        now = self.clock()
        window = self.sent.setdefault(key_id, deque())
        while window and window[0] <= now - WINDOW:
            window.popleft()
        if len(window) >= self.per_minute:
            raise KeyRateLimited(window[0] + WINDOW - now, self.per_minute)
        window.append(now)
