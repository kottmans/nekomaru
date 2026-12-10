"""Per-site request limits shared by every thread of the server (ARC-001).

A caller reserves the next free slot atomically and waits for it; a caller
that would wait longer than MAX_WAIT reserves nothing. A rate-limit answer
from a site starts a cooldown that every caller sees, including callers that
reserved a slot before the answer arrived.
"""

import email.utils
import threading
import time
from typing import Dict, Optional

MAX_WAIT = 5.0
DEFAULT_COOLDOWN = 60.0
MAX_COOLDOWN = 600.0


class Busy(Exception):
    pass


class CoolingDown(Exception):
    def __init__(self, seconds: float) -> None:
        super().__init__(seconds)
        self.seconds = seconds


# Seams for tests.
now = time.monotonic
sleep = time.sleep

_lock = threading.Lock()
_next_slot: Dict[str, float] = {}
_cooldown_until: Dict[str, float] = {}


def reset() -> None:
    with _lock:
        _next_slot.clear()
        _cooldown_until.clear()


def _check_cooldown(site: str, current: float) -> None:
    until = _cooldown_until.get(site, 0.0)
    if until > current:
        raise CoolingDown(until - current)


def reserve(site: str, interval: float) -> None:
    """Wait for this site's next free slot, or fail at once."""
    with _lock:
        current = now()
        _check_cooldown(site, current)
        slot = max(current, _next_slot.get(site, 0.0))
        if slot - current > MAX_WAIT:
            raise Busy()
        _next_slot[site] = slot + interval
    if slot > current:
        sleep(slot - current)
    with _lock:
        _check_cooldown(site, now())


def retry_after_seconds(value: Optional[str]) -> float:
    """Seconds from a Retry-After header, defaulting and capped."""
    seconds = DEFAULT_COOLDOWN
    if value:
        value = value.strip()
        if value.isdigit():
            seconds = float(value)
        else:
            try:
                when = email.utils.parsedate_to_datetime(value)
                seconds = when.timestamp() - time.time()
            except (TypeError, ValueError, OverflowError):
                pass
    return min(max(seconds, 1.0), MAX_COOLDOWN)


def cool_down(site: str, seconds: float) -> None:
    with _lock:
        until = now() + seconds
        _cooldown_until[site] = max(_cooldown_until.get(site, 0.0), until)
