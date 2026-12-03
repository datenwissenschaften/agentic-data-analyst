"""What an analyst is built from: the models it runs on, the limits it keeps and the data domain it answers about."""

from dataclasses import dataclass
from typing import Any, Literal

from agentic_data_analyst.usage import PRICES_PER_MILLION

Effort = Literal["low", "medium", "high", "xhigh", "max"]
EFFORTS: tuple[Effort, ...] = ("low", "medium", "high", "xhigh", "max")


def effort(value: str) -> Effort:
    for known in EFFORTS:
        if known == value:
            return known
    raise ValueError(f"The effort must be one of {', '.join(EFFORTS)}, not {value!r}")


@dataclass(frozen=True, slots=True)
class Models:
    """The analyst writes the SQL; the reviewer only judges one query, so a cheaper model at low effort is enough."""

    analyst: str
    analyst_effort: Effort
    reviewer: str
    reviewer_effort: Effort

    def __post_init__(self) -> None:
        # The cost budgets need a price; without one every answer would stop after its first tool call.
        for model in (self.analyst, self.reviewer):
            if model not in PRICES_PER_MILLION:
                raise ValueError(f"No price for {model!r}: add it to PRICES_PER_MILLION in agentic_data_analyst/usage.py")


@dataclass(frozen=True, slots=True)
class Limits:
    """Hard bounds per question; they hold whatever the model does."""

    max_question_chars: int
    # Model calls of the analyst; each round may call several tools.
    max_model_rounds: int
    # run_sql calls, each of which costs a reviewer call and a query.
    max_queries: int
    # An answer stops before its next model call once it has cost more than this.
    answer_budget_usd: float

    def __post_init__(self) -> None:
        if min(self.max_question_chars, self.max_model_rounds, self.max_queries) < 1 or self.answer_budget_usd <= 0:
            raise ValueError(f"Every limit must be positive: {self}")


@dataclass(frozen=True, slots=True)
class Domain:
    """What the data is about, in the words the analyst and the reviewer need to get it right."""

    # Completes "You are a data analyst for ...", e.g. "RetroSpeedLab's speedrun data: an AI speedruns 8-bit games".
    about: str
    # Bullet lines with the data's pitfalls, e.g. "- Lower seconds are better."
    sql_rules: str
    # Bullet lines with the concrete problems the reviewer should reject.
    review_rules: str


def request_options(model: str, chosen: Effort) -> dict[str, Any]:
    """The request options a model accepts.

    Haiku 4.5 rejects `effort` and has no safety classifiers, so there is nothing for server-side fallbacks to do.
    The newer models take an effort level and, on a safety decline, re-run on Anthropic's recommended fallback model.
    """
    if model.startswith("claude-haiku-4-5"):
        return {}
    return {"output_config": {"effort": chosen}, "betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
