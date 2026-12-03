"""Guards for a public analyst: they answer before the model does, so a refused question costs nothing.

- `check_question`: empty and over-long questions.
- `RateLimit`: questions per key in a moving window: per asker (a visitor's address, a chat user), per network
  (`network_key`) or for everyone at once (a burst cap).
- `DailyBudget`: a global spend limit per UTC day, released hour by hour, that survives restarts.
- `AnswerCache`: identical questions are answered once.
"""

import ipaddress
import json
import time
from collections.abc import Callable
from datetime import datetime
from math import ceil
from pathlib import Path
from typing import Literal

from cachetools import TTLCache
from limits import RateLimitItem, parse
from limits.storage import MemoryStorage
from limits.strategies import MovingWindowRateLimiter

from agentic_data_analyst.agent import Answer

SECONDS_PER_MINUTE = 60
HOURS_PER_DAY = 24
# One host usually holds a whole IPv4 /24 or IPv6 /64, so changing addresses within it does not reset its limit.
IPV4_PREFIX = 24
IPV6_PREFIX = 64

Reservation = Literal["reserved", "hour_used_up", "day_used_up"]


def check_question(text: str, max_chars: int) -> str | None:
    """A reply that rejects the question, or None if it may go to the model."""
    if not text.strip():
        return "Please type a question about the data."
    if len(text) > max_chars:
        return f"Please keep your question under {max_chars:,} characters."
    return None


def network_key(address: str) -> str:
    """The network of a client address: its IPv4 /24 or IPv6 /64, e.g. "203.0.113.0/24"; raises ValueError for anything else."""
    ip = ipaddress.ip_address(address)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    prefix = IPV4_PREFIX if ip.version == 4 else IPV6_PREFIX
    return str(ipaddress.ip_network(f"{ip}/{prefix}", strict=False))


class RateLimit:
    """At most `rate` questions per asker, e.g. "5/hour"; one limiter per front end, keyed by who asks."""

    def __init__(self, rate: str):
        self.item: RateLimitItem = parse(rate)
        self.limiter = MovingWindowRateLimiter(MemoryStorage())

    def allow(self, asker: str) -> bool:
        return self.limiter.hit(self.item, asker)

    def minutes_left(self, asker: str) -> int:
        reset = self.limiter.get_window_stats(self.item, asker).reset_time
        return max(1, ceil((reset - time.time()) / SECONDS_PER_MINUTE))


class DailyBudget:
    """Spending in USD per UTC day, kept in a JSON file so a restart does not reset it.

    The day's budget is released in 24 equal hourly shares, and what an hour leaves unspent rolls forward within the
    day, so a flood of questions can only spend what has been released so far. Each question reserves the most one
    answer may cost before it starts, so questions running at the same time cannot together pass the limit; the real
    cost replaces the reservation when the answer is done.
    """

    def __init__(self, path: Path, limit_usd: float, reserve_usd: float, now: Callable[[], datetime]):
        share_usd = limit_usd / HOURS_PER_DAY
        if reserve_usd > share_usd:
            raise ValueError(f"One answer may cost up to ${reserve_usd}, more than the hourly share ${share_usd:.4f} of ${limit_usd}")
        self.path = path
        self.limit_usd = limit_usd
        self.reserve_usd = reserve_usd
        # The current time in UTC.
        self.now = now
        self.reserved_usd = 0.0

    def spent_usd(self) -> float:
        if not self.path.is_file():
            return 0.0
        kept = json.loads(self.path.read_text(encoding="utf-8"))
        return float(kept["spent_usd"]) if kept["day"] == self.now().date().isoformat() else 0.0

    def released_usd(self) -> float:
        return self.limit_usd * (self.now().hour + 1) / HOURS_PER_DAY

    def reserve(self) -> Reservation:
        """Reserve one answer's budget, unless the day's budget or the share released so far cannot cover it."""
        needed = self.spent_usd() + self.reserved_usd + self.reserve_usd
        if needed > self.limit_usd:
            return "day_used_up"
        if needed > self.released_usd():
            return "hour_used_up"
        self.reserved_usd += self.reserve_usd
        return "reserved"

    def settle(self, cost_usd: float | None) -> None:
        """Replace one reservation with the real cost; an unknown cost counts as the whole reservation."""
        spent = self.spent_usd() + (self.reserve_usd if cost_usd is None else cost_usd)
        self.reserved_usd -= self.reserve_usd
        self.path.parent.mkdir(parents=True, exist_ok=True)
        written = self.path.with_suffix(".tmp")
        written.write_text(json.dumps({"day": self.now().date().isoformat(), "spent_usd": spent}), encoding="utf-8")
        written.replace(self.path)


class AnswerCache:
    """Complete answers by question, ignoring case and spacing; cleared when the data changes."""

    def __init__(self, size: int, seconds: float):
        self.answers: TTLCache[str, Answer] = TTLCache(maxsize=size, ttl=seconds)

    @staticmethod
    def key(question: str) -> str:
        return " ".join(question.casefold().split())

    def get(self, question: str) -> Answer | None:
        return self.answers.get(self.key(question))

    def put(self, question: str, answer: Answer) -> None:
        if answer.complete:
            self.answers[self.key(question)] = answer

    def clear(self) -> None:
        self.answers.clear()
