"""Guards for a public analyst: they answer before the model does, so a refused question costs nothing.

- `check_question`: empty and over-long questions.
- `RateLimit`: questions per asker (a visitor's address, a chat user) in a moving window.
- `DailyBudget`: a global spend limit per UTC day that survives restarts.
- `AnswerCache`: identical questions are answered once.
"""

import json
import time
from collections.abc import Callable
from datetime import date
from math import ceil
from pathlib import Path

from cachetools import TTLCache
from limits import RateLimitItem, parse
from limits.storage import MemoryStorage
from limits.strategies import MovingWindowRateLimiter

from agentic_data_analyst.agent import Answer

SECONDS_PER_MINUTE = 60


def check_question(text: str, max_chars: int) -> str | None:
    """A reply that rejects the question, or None if it may go to the model."""
    if not text.strip():
        return "Please type a question about the data."
    if len(text) > max_chars:
        return f"Please keep your question under {max_chars:,} characters."
    return None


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

    Each question reserves the most one answer may cost before it starts, so questions running at the same time
    cannot together pass the limit; the real cost replaces the reservation when the answer is done.
    """

    def __init__(self, path: Path, limit_usd: float, reserve_usd: float, today: Callable[[], date]):
        if reserve_usd > limit_usd:
            raise ValueError(f"One answer may cost up to ${reserve_usd}, more than the daily budget of ${limit_usd}")
        self.path = path
        self.limit_usd = limit_usd
        self.reserve_usd = reserve_usd
        self.today = today
        self.reserved_usd = 0.0

    def spent_usd(self) -> float:
        if not self.path.is_file():
            return 0.0
        kept = json.loads(self.path.read_text(encoding="utf-8"))
        return float(kept["spent_usd"]) if kept["day"] == self.today().isoformat() else 0.0

    def reserve(self) -> bool:
        """Reserve one answer's budget; False when today's budget cannot cover it."""
        if self.spent_usd() + self.reserved_usd + self.reserve_usd > self.limit_usd:
            return False
        self.reserved_usd += self.reserve_usd
        return True

    def settle(self, cost_usd: float | None) -> None:
        """Replace one reservation with the real cost; an unknown cost counts as the whole reservation."""
        spent = self.spent_usd() + (self.reserve_usd if cost_usd is None else cost_usd)
        self.reserved_usd -= self.reserve_usd
        self.path.parent.mkdir(parents=True, exist_ok=True)
        written = self.path.with_suffix(".tmp")
        written.write_text(json.dumps({"day": self.today().isoformat(), "spent_usd": spent}), encoding="utf-8")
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
