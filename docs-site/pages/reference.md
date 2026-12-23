# Reference

Every part in the workshop, generated from the code. The library reads no environment and has no hidden defaults: you pass every setting to the objects below, all importable from `agentic_data_analyst`.

## Analyst

::: agentic_data_analyst.agent.Analyst
    options:
      members: [answer, converse]

::: agentic_data_analyst.agent.Answer

::: agentic_data_analyst.agent.Query

::: agentic_data_analyst.database.QueryResult

::: agentic_data_analyst.usage.Usage

## Configuration

::: agentic_data_analyst.config.Models

::: agentic_data_analyst.config.Limits

::: agentic_data_analyst.config.Domain

::: agentic_data_analyst.config.Mode

## Data and docs

::: agentic_data_analyst.database.connect

::: agentic_data_analyst.docs.read_pages

::: agentic_data_analyst.docs.index_docs

::: agentic_data_analyst.docs.Page

::: agentic_data_analyst.docs.Passage

## Guards

::: agentic_data_analyst.guarded.GuardedAnalyst
    options:
      members: [ask, renew]

::: agentic_data_analyst.guarded.Reply

::: agentic_data_analyst.guards.check_question

::: agentic_data_analyst.guards.RateLimit

::: agentic_data_analyst.guards.network_key

::: agentic_data_analyst.guards.DailyBudget
    options:
      members: [reserve, settle]

::: agentic_data_analyst.guards.AnswerCache
    options:
      members: [get, put, clear]

## Prices

`Models` accepts only models with a price in `PRICES_PER_MILLION` (USD per million input, output, cache-write and cache-read tokens), so every cost budget can be enforced. Add a model there to use it.

## Demo chat settings

Only the Chainlit demo reads the environment, from `.env` (see [`.env.example`](https://github.com/datenwissenschaften/agentic-data-analyst/blob/main/.env.example)). Every variable is required.

| Variable | Meaning |
| --- | --- |
| `ANTHROPIC_API_KEY` | The Anthropic API key |
| `ANALYST_MODEL`, `ANALYST_EFFORT` | The model that writes the SQL and the answer, and its effort (`low` to `max`) |
| `ANALYST_REVIEWER_MODEL`, `ANALYST_REVIEWER_EFFORT` | The model that reviews each query, and its effort |
| `ANALYST_ANSWER_BUDGET_USD` | The most one answer may cost |
| `ANALYST_SESSION_BUDGET_USD` | The most one chat may cost |
| `ANALYST_DATABASE` | The DuckDB file that `make data` writes |
| `LOG_LEVEL` | The console and log file level, e.g. `INFO` |
