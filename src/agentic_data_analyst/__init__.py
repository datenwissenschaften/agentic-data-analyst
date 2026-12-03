"""One assistant for your data and your docs: Claude answers from DuckDB with reviewed SQL and from Markdown pages with a
full-text search, citing each page; guards bound what it may cost."""

from agentic_data_analyst.agent import Analyst, Answer, Query
from agentic_data_analyst.config import Domain, Limits, Mode, Models
from agentic_data_analyst.database import QueryResult, connect
from agentic_data_analyst.docs import Page, Passage, index_docs, read_pages
from agentic_data_analyst.guarded import GuardedAnalyst, Reply
from agentic_data_analyst.guards import AnswerCache, DailyBudget, RateLimit, check_question, network_key
from agentic_data_analyst.usage import Usage

__all__ = [
    "Analyst",
    "Answer",
    "AnswerCache",
    "DailyBudget",
    "Domain",
    "GuardedAnalyst",
    "Limits",
    "Mode",
    "Models",
    "Page",
    "Passage",
    "Query",
    "QueryResult",
    "RateLimit",
    "Reply",
    "Usage",
    "check_question",
    "connect",
    "index_docs",
    "network_key",
    "read_pages",
]
