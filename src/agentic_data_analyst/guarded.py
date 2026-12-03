"""An analyst for the public: every question passes the guards before it may cost anything."""

from dataclasses import dataclass
from typing import Literal

import anthropic

from agentic_data_analyst.agent import Analyst, Answer
from agentic_data_analyst.guards import AnswerCache, DailyBudget, RateLimit, check_question

Outcome = Literal["answered", "cached", "invalid", "rate_limited", "budget", "unavailable"]
USED_UP = "Today's questions are used up. Please come back tomorrow."
UNAVAILABLE = "The analyst cannot answer right now. Please try again in a moment."


@dataclass(frozen=True, slots=True)
class Reply:
    text: str
    # None when a guard replied instead of the analyst.
    answer: Answer | None
    outcome: Outcome


class GuardedAnalyst:
    """Question check, cache, rate limit and daily budget, in that order, in front of one analyst."""

    def __init__(self, analyst: Analyst, budget: DailyBudget, cache: AnswerCache):
        self.analyst = analyst
        self.budget = budget
        self.cache = cache

    def renew(self, analyst: Analyst) -> None:
        """Answer from new data from now on; answers from the old data are dropped."""
        self.analyst = analyst
        self.cache.clear()

    async def ask(self, question: str, rate: RateLimit, asker: str) -> Reply:
        rejection = check_question(question, self.analyst.limits.max_question_chars)
        if rejection is not None:
            return Reply(rejection, None, "invalid")
        cached = self.cache.get(question)
        if cached is not None:
            return Reply(cached.text, cached, "cached")
        if not rate.allow(asker):
            minutes = rate.minutes_left(asker)
            return Reply(f"You have asked a lot of questions. Please try again in {minutes} minutes.", None, "rate_limited")
        if not self.budget.reserve():
            return Reply(USED_UP, None, "budget")
        return await self._answered(question)

    async def _answered(self, question: str) -> Reply:
        # Unknown until the answer is back: a failed answer counts as its whole reservation.
        cost_usd: float | None = None
        try:
            answer = await self.analyst.answer(question)
            cost_usd = answer.usage.cost_usd
        except (anthropic.APIConnectionError, anthropic.APIStatusError):
            return Reply(UNAVAILABLE, None, "unavailable")
        finally:
            self.budget.settle(cost_usd)
        self.cache.put(question, answer)
        return Reply(answer.text, answer, "answered")
