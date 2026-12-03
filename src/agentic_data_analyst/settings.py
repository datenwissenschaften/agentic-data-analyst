"""The demo chat's settings, from the environment (`.env`), so models, budgets and the database change without code edits.

The library itself reads no environment: an application passes `Models`, `Limits` and `Domain` explicitly.
"""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

from agentic_data_analyst.config import Limits, Models, effort

# A chat question fits in a few hundred characters; the limit bounds cost per turn and the room for injected text.
MAX_QUESTION_CHARS = 2000
# Bounds the tool loop so a misbehaving conversation cannot run forever; leaves room to fix a failing query.
MAX_MODEL_ROUNDS = 8
MAX_QUERIES = 6


def required(name: str) -> str:
    if name not in os.environ:
        raise SystemExit(f"Set {name} in .env (see .env.example)")
    return os.environ[name]


@dataclass(frozen=True, slots=True)
class DemoSettings:
    models: Models
    limits: Limits
    # A chat stops taking questions once it has cost more than this.
    session_budget_usd: float
    database: Path
    log_level: str


def demo_settings() -> DemoSettings:
    load_dotenv()
    return DemoSettings(
        models=Models(
            analyst=required("ANALYST_MODEL"),
            analyst_effort=effort(required("ANALYST_EFFORT")),
            reviewer=required("ANALYST_REVIEWER_MODEL"),
            reviewer_effort=effort(required("ANALYST_REVIEWER_EFFORT")),
        ),
        limits=Limits(
            max_question_chars=MAX_QUESTION_CHARS,
            max_model_rounds=MAX_MODEL_ROUNDS,
            max_queries=MAX_QUERIES,
            answer_budget_usd=float(required("ANALYST_ANSWER_BUDGET_USD")),
        ),
        session_budget_usd=float(required("ANALYST_SESSION_BUDGET_USD")),
        database=Path(required("ANALYST_DATABASE")),
        log_level=required("LOG_LEVEL"),
    )
