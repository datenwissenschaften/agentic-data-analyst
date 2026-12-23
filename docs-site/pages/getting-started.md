# Getting started

Five levels from nothing to a public question box. You need Python 3.12+, [uv](https://docs.astral.sh/uv/) and an Anthropic API key in `ANTHROPIC_API_KEY`.

## Bonus level: try the demo

A [Chainlit](https://chainlit.io) chat over made-up runs of humans and AI agents in five RetroSpeedLab games, plus two demo pages:

```bash
git clone https://github.com/datenwissenschaften/agentic-data-analyst
cd agentic-data-analyst
make install
cp .env.example .env   # set ANTHROPIC_API_KEY
make run               # builds data/speedruns.duckdb, then opens http://localhost:8000
```

Try "How does the speedrun search work?" (docs), "Which game has the fastest AI record?" (data), or both at once. `.env.example` lists the demo's models and budgets.

## Level 1: Install

```bash
uv add agentic-data-analyst
```

The docs search uses DuckDB's `fts` extension. The locked-down connection can only load it, so install it once where the app runs, such as at image build:

```bash
python -c "import duckdb; duckdb.install_extension('fts')"
```

## Level 2: Build the DuckDB file

Write your tables into the `main` schema of one DuckDB file with your own pipeline. The analyst learns them from table and column comments (`COMMENT ON`) and primary and foreign keys. Then index your Markdown pages into the same file, once per snapshot:

```python
from pathlib import Path

from agentic_data_analyst import index_docs, read_pages

pages = read_pages(Path("docs/pages"), lambda page: f"https://docs.example.com/{page.with_suffix('.html').as_posix()}")
index_docs(Path("company.duckdb"), pages, "porter")  # the stemmer for the pages' language, e.g. "german"
```

Pages from elsewhere go in as `Page(url, markdown)`.

## Level 3: Describe your world

You set the [mode](concepts.md#modes); it is never guessed. With data, tell the analyst your tables' traps and the reviewer the mistakes to reject:

```python
from agentic_data_analyst import Domain

domain = Domain(
    about="Example Ltd., a bakery chain with 40 shops",
    mode="data_and_docs",
    sql_rules="- Revenue is in cents; divide by 100 for euros.\n- Closed shops have closed_on set.",
    review_rules="- revenue shown in cents;\n- closed shops counted as open.",
)
```

## Level 4: Ask

```python
import anthropic
from agentic_data_analyst import Analyst, Limits, Models, connect

analyst = Analyst(
    anthropic.AsyncAnthropic(),
    connect(Path("company.duckdb")),
    Models(analyst="claude-haiku-5-5", analyst_effort="low", reviewer="claude-haiku-5-5", reviewer_effort="low"),
    Limits(max_question_chars=300, max_model_rounds=6, max_queries=3, answer_budget_usd=0.05),
    domain,
)
answer = await analyst.answer("Which shop sold the most last month, and how do I order a cake?")
```

`answer.queries` holds each query with its rows, `answer.passages` the pages found, `answer.usage` tokens and cost, and `answer.complete` whether it finished within its limits. For a chat UI, `Analyst.converse(history, observe)` answers within a conversation and reports each step.

Unlocked: your first answer with receipts.

## Level 5: Put the guards in front

Anything public goes through `GuardedAnalyst`. It checks the question, cache, rate limits and budget before the model costs a cent:

```python
from datetime import UTC, datetime

from agentic_data_analyst import AnswerCache, DailyBudget, GuardedAnalyst, RateLimit, network_key

guarded = GuardedAnalyst(
    analyst,
    DailyBudget(Path("state/budget.json"), 2.00, 0.05, lambda: datetime.now(UTC)),
    AnswerCache(500, 6 * 3600),
    burst=RateLimit("20/minute"),
    networks=RateLimit("15/hour"),
)
visitors = RateLimit("5/hour")
reply = await guarded.ask(question, visitors, f"web:{address}", network_key(address))
```

`reply.outcome` says what happened (`answered`, `cached`, `rate_limited`, `budget`, ...); `reply.text` is always ready to show. When the data changes, `guarded.renew(new_analyst)` switches over and clears the cache.

**Continue?** See [how it works](concepts.md).
