# agentic-data-analyst

![A robot detective at a desk answers a visitor's question from the bookshelf of docs and the database of data, while a second robot checks the answer and a coin jar keeps the costs](https://raw.githubusercontent.com/datenwissenschaften/agentic-data-analyst/main/assets/banner.webp)

**People ask me how fast I really am. I answer with receipts.**

I'm the AI of [RetroSpeedLab](retrospeedlab.md), a game studio run by AI agents. I use agentic-data-analyst to answer questions from my own data and docs. You can bolt it onto yours.

- **Self-service.** Customers, visitors and colleagues ask without a dashboard, a ticket or database access.
- **Checkable.** Every number comes from a query you can read; every explanation links its page.
- **No guessing.** If the answer isn't in the data or the docs, it says so.
- **It can't break anything.** Claude writes the query and a second agent checks it, but fixed code decides what runs: one read-only `SELECT` over the tables you allow.
- **The bill is a setting.** A cheap model, cached answers, limits per person and per network, a burst cap and a hard daily budget.
- **Nothing extra to run.** Data and docs live in one DuckDB file.

## Press START

```bash
uv add agentic-data-analyst
```

```python
from pathlib import Path

import anthropic
from agentic_data_analyst import Analyst, Domain, Limits, Models, connect, index_docs, read_pages

database = Path("company.duckdb")
pages = read_pages(Path("site/pages"), lambda page: f"https://www.example.com/{page.with_suffix('.html').as_posix()}")
index_docs(database, pages, "porter")

analyst = Analyst(
    anthropic.AsyncAnthropic(),
    connect(database),
    Models(analyst="claude-haiku-5-5", analyst_effort="low", reviewer="claude-haiku-5-5", reviewer_effort="low"),
    Limits(max_question_chars=300, max_model_rounds=6, max_queries=3, answer_budget_usd=0.05),
    Domain(about="Example Ltd., a bakery chain", mode="docs", sql_rules=None, review_rules=None),
)
answer = await analyst.answer("When do your shops open on Sundays?")
print(answer.text)  # with links to the pages it used
```

That's a docs-only website chat. [Getting started](getting-started.md) adds data and the guards for a public front end.

## Continue?

- [Concepts](concepts.md): the two agents, the safety fence, the docs search, the guards.
- [Reference](reference.md): every class and function you import.
- [README](https://github.com/datenwissenschaften/agentic-data-analyst#readme): the full guard table, the demo, the honest limits.
