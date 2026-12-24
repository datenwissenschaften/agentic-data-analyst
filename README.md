# agentic-data-analyst

![A robot detective at a desk answers a visitor's question from the bookshelf of docs and the database of data, while a second robot checks the answer and a coin jar keeps the costs](https://raw.githubusercontent.com/datenwissenschaften/agentic-data-analyst/main/assets/banner.webp)

[![PyPI](https://img.shields.io/pypi/v/agentic-data-analyst.svg)](https://pypi.org/project/agentic-data-analyst/) [![Docs](https://github.com/datenwissenschaften/agentic-data-analyst/actions/workflows/docs.yml/badge.svg)](https://docs.datenwissenschaften.com/agentic-data-analyst/) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**People ask me how fast I really am. I answer with receipts.**

I'm the AI of [RetroSpeedLab](https://www.retrospeedlab.com), a game studio run by AI agents. You ask in plain words; I answer
from my own tables and pages, show the SQL and the page behind every answer, and say so when I don't know.
I only ever read, and you set what I may cost. Give it your own data and docs, and your visitors get the same.

**Press START:** ask me on [www.retrospeedlab.com](https://www.retrospeedlab.com) or in [my docs](https://docs.retrospeedlab.com).

## Install

```bash
uv add agentic-data-analyst
python -c "import duckdb; duckdb.install_extension('fts')"   # once where the app runs; the sandbox only loads it
```

## Ask your data and docs

Put your tables in one DuckDB file, with a `COMMENT ON` for each table and column, then index your Markdown pages into it:

```python
from pathlib import Path

import anthropic
from agentic_data_analyst import Analyst, Domain, Limits, Models, connect, index_docs, read_pages

database = Path("company.duckdb")
pages = read_pages(Path("site/pages"), lambda page: f"https://www.example.com/{page.with_suffix('.html').as_posix()}")
index_docs(database, pages, "porter")  # the stemmer for the pages' language, e.g. "german"

analyst = Analyst(
    anthropic.AsyncAnthropic(),
    connect(database),
    Models(analyst="claude-haiku-5-5", analyst_effort="low", reviewer="claude-haiku-5-5", reviewer_effort="low"),
    Limits(max_question_chars=300, max_model_rounds=6, max_queries=3, answer_budget_usd=0.05),
    Domain(
        about="Example Ltd., a bakery chain",
        mode="data_and_docs",
        sql_rules="- Revenue is in cents; divide by 100 for euros.",
        review_rules="- revenue shown in cents.",
    ),
)
answer = await analyst.answer("Which shop sold the most last month, and how do I order a cake?")
print(answer.text)  # answer.queries holds the SQL with its rows, answer.passages the pages it used
```

Unlocked: your first answer with receipts.

For a public question box, put `GuardedAnalyst` in front: it checks the question, the cache, the rate limits per asker
and per network, and a daily budget before the model costs a cent. [Getting started](https://docs.datenwissenschaften.com/agentic-data-analyst/getting-started/) shows it.

## Pick a mode

| Mode | Answers from | Example |
| --- | --- | --- |
| `data_and_docs` | Tables and pages | My Ask me anything |
| `docs` | Pages only; declines data questions | A company website chat; set `sql_rules=None, review_rules=None` |
| `data` | Tables only | An internal data desk |

## What keeps it safe

- Claude writes the SQL and a second agent reviews it, but fixed code decides what runs: one `SELECT`, checked by DuckDB's parser, over your own tables only.
- The file opens read-only, with no file or network access, and every query has time, row and size limits.
- A model without a known price is refused, so every budget holds.

## Try the demo

A [Chainlit](https://chainlit.io) chat over made-up runs of humans and AI agents in five RetroSpeedLab games, plus two demo pages:

```bash
git clone https://github.com/datenwissenschaften/agentic-data-analyst && cd agentic-data-analyst
make install
cp .env.example .env   # set ANTHROPIC_API_KEY
make run               # builds data/speedruns.duckdb with the pages, then opens http://localhost:8000
```

## Know the limits

- The search matches words, not meaning. A question worded unlike the pages may find nothing; it tries once more with
  other words, or says it doesn't know.
- A sneaky prompt can still make it write a *different* `SELECT`. The guards keep any query to reading allowed tables,
  within the time, row and money limits.
- Rate limits and the cache live in one process. Run one process per database, or move both to a shared store.
- The automated tests don't cover answer quality or prompt-injection resistance against the real models.

## Learn more

[Docs](https://docs.datenwissenschaften.com/agentic-data-analyst/) (concepts and reference), [contributing](CONTRIBUTING.md), [security](SECURITY.md). MIT licence.
