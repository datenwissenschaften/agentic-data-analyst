"""An analyst for the public: every question passes the guards before it may cost anything."""

from dataclasses import dataclass
from typing import Literal

import anthropic

from agentic_data_analyst.agent import Analyst, Answer
from agentic_data_analyst.guards import AnswerCache, DailyBudget, RateLimit, check_question

Outcome = Literal["answered", "cached", "invalid", "rate_limited", "network_limited", "burst", "hour_budget", "budget", "unavailable"]
USED_UP = "Today's questions are used up. Please come back tomorrow."
BUSY = "The assistant is busy right now. Please try again in a few minutes."
BURST = "Many people are asking right now. Please try again in a minute."
UNAVAILABLE = "The analyst cannot answer right now. Please try again in a moment."
# The burst cap counts every question under one key.
EVERYONE = "everyone"


@dataclass(frozen=True, slots=True)
class Reply:
    text: str
    # None when a guard replied instead of the analyst.
    answer: Answer | None
    outcome: Outcome


class GuardedAnalyst:
    """Question check, cache, rate limits per asker and per network, burst cap and budget, in that order, in front of
    one analyst.

    `burst` caps the questions of everyone together, e.g. RateLimit("20/minute"); `networks` caps the questions per
    network (`network_key`), e.g. RateLimit("15/hour"). The per-asker rate comes with each question, per front end.
    """

    def __init__(self, analyst: Analyst, budget: DailyBudget, cache: AnswerCache, burst: RateLimit, networks: RateLimit):
        self.analyst = analyst
        self.budget = budget
        self.cache = cache
        self.burst = burst
        self.networks = networks

    def renew(self, analyst: Analyst) -> None:
        """Answer from new data from now on; answers from the old data are dropped."""
        self.analyst = analyst
        self.cache.clear()

    async def ask(self, question: str, rate: RateLimit, asker: str, network: str | None) -> Reply:
        """`network` is the asker's `network_key`, or None where askers have no address, such as chat users."""
        rejection = check_question(question, self.analyst.limits.max_question_chars)
        if rejection is not None:
            return Reply(rejection, None, "invalid")
        cached = self.cache.get(question)
        if cached is not None:
            return Reply(cached.text, cached, "cached")
        # The narrowest limit counts first, so one asker over their own limit uses up no one else's share.
        if not rate.allow(asker):
            minutes = rate.minutes_left(asker)
            return Reply(f"You have asked a lot of questions. Please try again in {minutes} minutes.", None, "rate_limited")
        if network is not None and not self.networks.allow(network):
            minutes = self.networks.minutes_left(network)
            return Reply(f"Many questions came from your network. Please try again in {minutes} minutes.", None, "network_limited")
        if not self.burst.allow(EVERYONE):
            return Reply(BURST, None, "burst")
        match self.budget.reserve():
            case "day_used_up":
                return Reply(USED_UP, None, "budget")
            case "hour_used_up":
                return Reply(BUSY, None, "hour_budget")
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
