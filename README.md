# agentic-data-analyst

**Let anyone ask your data questions in plain language, safely and at a cost you set.** Claude writes the SQL, a
second agent reviews it, and deterministic guards decide what may run and what it may cost. Every number in an answer
comes from a query you can inspect, never from the model's memory.

It runs [RetroSpeedLab](https://www.retrospeedlab.com)'s **Ask me anything**: visitors at
[ask.retrospeedlab.com](https://ask.retrospeedlab.com) and `/ask` on Discord ask about the AI's speedruns, records,
games, highscores and streams, answered from a nightly DuckDB snapshot of the lake's public tables, on a cheap model,
within a daily budget.

## Why

- **Self-service answers** without a dashboard for every question, and without giving anyone database access.
- **Trustworthy numbers**: the model sees only the schema; it must query for every figure, and a reviewer agent
  rejects wrong joins and mixed categories before anything runs.
- **Safe by construction**: one read-only, sandboxed `SELECT` over an allowlist of tables; the guards hold whatever
  the model is told.
- **Predictable cost**: a cheap model, cached answers, per-person rate limits and a hard daily budget.

## Use it as a library

```bash
uv add "agentic-data-analyst @ git+https://github.com/datenwissenschaften/agentic-data-analyst"
```

```python
from datetime import UTC, datetime
from pathlib import Path

import anthropic
from agentic_data_analyst import (
    Analyst,
    AnswerCache,
    DailyBudget,
    Domain,
    GuardedAnalyst,
    Limits,
    Models,
    RateLimit,
    connect,
)

domain = Domain(
    about="RetroSpeedLab's speedrun data: an AI speedruns its own 8-bit games and humans race it",
    sql_rules="- Lower seconds are better; only won runs have a record.",
    review_rules="- times compared across games without saying so.",
)
limits = Limits(max_question_chars=300, max_model_rounds=6, max_queries=3, answer_budget_usd=0.05)
models = Models(analyst="claude-haiku-4-5", analyst_effort="low", reviewer="claude-haiku-4-5", reviewer_effort="low")
analyst = Analyst(anthropic.AsyncAnthropic(api_key="..."), connect(Path("retrospeedlab.duckdb")), models, limits, domain)

answer = await analyst.answer("Which game has the fastest AI record?")  # text, queries with rows, usage, complete

guarded = GuardedAnalyst(
    analyst,
    DailyBudget(Path("state/budget.json"), 2.00, limits.answer_budget_usd, lambda: datetime.now(UTC).date()),
    AnswerCache(500, 6 * 3600),
)
reply = await guarded.ask("Which game has the fastest AI record?", RateLimit("6/hour"), "visitor 203.0.113.7")
```

`Analyst.converse(history, observe)` answers within a chat history and reports each step, for chat UIs.

## Guards

| Guard | What it stops | Where |
| --- | --- | --- |
| Question check | Empty and over-long questions, before any model call | `check_question` |
| Answer cache | Paying twice for the same question (case and spacing ignored); only complete answers are kept | `AnswerCache` |
| Rate limit | One person asking too much, per asker key in a moving window | `RateLimit` (`limits`) |
| Daily budget | The total bill: each question reserves its answer budget first, so parallel questions cannot pass the limit together; spending survives restarts | `DailyBudget` |
| Rounds and queries | Runaway loops: at most `max_model_rounds` model calls and `max_queries` reviewed queries per question | `Limits` |
| Answer budget | One expensive answer: it stops before the next call once it cost more than `answer_budget_usd` | `Limits` |
| Prices | Unbounded bills: a model without a known price is refused at start | `Models` |
| Statement | Anything but exactly one `SELECT` (DDL, DML, `COPY`, `ATTACH`, `SET`, `INSTALL`), from DuckDB's parser | `check_sql` |
| Allowlist | Tables outside the file's own, file and system table functions, from DuckDB's syntax tree | `check_sql` |
| Sandbox | Writes, files, network and extensions: read-only, `enable_external_access=false`, 1 GB, 2 threads, locked settings | `connect` |
| Runtime | Slow and huge queries: 20 s deadline, 200 rows, 8,000 characters of SQL | `run_query` |

The reviewer agent catches *wrong* SQL; the deterministic layers keep the system safe whatever either model does.
An answer may overshoot its budget by the one model round that crossed it; the daily budget books the real cost.

## Flow

```mermaid
flowchart LR
    Q[Question] --> G{Guards}
    G -->|ok| A[Analyst agent]
    A -->|list_tables / describe_table| M[(Schema only)]
    A -->|run_sql| C{Deterministic checks}
    C -->|ok| R[SQL reviewer agent]
    R -->|approved| D[(DuckDB, read-only)]
    D -->|rows| A
    A --> Ans[Answer with its queries]
```

## Demo chat

A [Chainlit](https://chainlit.io) chat over a synthetic database of humans and AI agents racing five RetroSpeedLab
games (the levels, runners and runs are invented), with tables and Plotly charts on request.

```bash
make install
cp .env.example .env   # set ANTHROPIC_API_KEY
make run               # builds data/speedruns.duckdb, then opens http://localhost:8000
make check             # ruff, strict mypy, pytest-bdd; the models are scripted, so no key or network is needed
```

Docker: `docker build -t agentic-data-analyst . && docker run --rm -p 8000:8000 --env-file .env agentic-data-analyst`

## Layout

| Module | Responsibility |
| --- | --- |
| `agent.py` | `Analyst`: prompt, tools, the bounded tool loop |
| `reviewer.py` | The SQL reviewer agent (structured output) |
| `database.py` | Sandboxed connection, schema inspection, SQL checks, bounded execution |
| `guards.py`, `guarded.py` | The guards and `GuardedAnalyst`, which puts them in front of an analyst |
| `config.py`, `usage.py` | `Models`, `Limits`, `Domain`; token cost |
| `charts.py` | Chart requests the analyst may make |
| `app.py`, `figures.py`, `seed.py`, `settings.py`, `log.py` | The demo (`demo` extra) |

## Limitations

- Prompt injection can still make the analyst write a *different* `SELECT`; the guards limit any query to reading the
  allowed tables within the deadline, the row cap and the budget.
- Rate limits and the cache live in one process; run one process per database, or put both in a shared store.
- Answer quality and injection resistance against the real models are not covered by the automated tests.

## License

MIT. See [LICENSE](LICENSE).
