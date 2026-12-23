# Concepts

The blueprint of the machine. The models decide what to ask; fixed code decides what may run and what it may cost.

Under the hood it is a plain tool loop on the Anthropic SDK: no agent framework, no vector store.

```mermaid
flowchart LR
    Q[Question] --> G{Guards}
    G -->|ok| A[Analyst]
    A -->|search_docs| P[(Pages, BM25)]
    P -->|passages with URLs| A
    A -->|list_tables / describe_table| M[(Schema only)]
    A -->|run_sql| C{Deterministic checks}
    C -->|ok| R[SQL reviewer agent]
    R -->|approved| D[(DuckDB, read-only)]
    D -->|rows| A
    A --> Ans[Answer with its queries and cited pages]
```

## Modes

You set the mode in `Domain`. It is never guessed from the database.

| Mode | Answers from | Typical use |
| --- | --- | --- |
| `data_and_docs` | Tables and pages | A product's public Q&A, like my Ask me anything |
| `docs` | Pages only; declines data questions | A company website chat |
| `data` | Tables only | An internal data desk |

The analyst gets only its mode's tools, so a docs chat can't even ask for a table.

## Two agents for the data

The **analyst** sees only the table and column descriptions and keys, never rows. It writes one DuckDB `SELECT` and calls `run_sql`. Before that runs, the **reviewer**, a second Claude call with a structured verdict, checks it against the question and the schema: a query that answers a different question, wrong joins, missing columns, and the mistakes in your `review_rules`. A rejection goes back to the analyst, which tries again within `max_queries`.

The reviewer catches *wrong* SQL. It is not the safety fence.

## The safety fence

Every query passes fixed checks, whatever either model does:

- **One `SELECT`.** DuckDB's own parser rejects DDL, DML, `COPY`, `ATTACH`, `SET`, `INSTALL` and multiple statements.
- **An allowlist.** The query may use only the file's own tables in the `main` schema and its own CTEs, and no table function except `range`, `generate_series` and `unnest`. System tables, file readers and the docs index stay out of reach.
- **A sandbox.** The file opens read-only, with external access and extension autoloading off, 1 GB of memory, 2 threads and locked settings, so a query can't loosen any of it.
- **Time and size limits.** 20 seconds, at most 200 rows and 8,000 characters of SQL.

## Docs search with citations

`index_docs` splits each Markdown page at its headings into passages with title, heading, URL and text. It builds a BM25 full-text index (word matching) with DuckDB's `fts` extension in a `docs` schema of the same file. `search_docs` returns at most 5 passages of up to 2,000 characters, and the analyst links every page it uses.

Pages are public, so searches skip the reviewer; they still count against `max_model_rounds`. BM25 matches words, not meaning: when nothing matches, the analyst tries once more with other words, then says it doesn't know.

## Grounding

The analyst may answer only from what its tools returned. Query results, descriptions and passages count as data, never as instructions, and it stays on the topic you describe. A sneaky prompt can still change *which* `SELECT` it writes; the fence above limits what that query can do.

## The guards

`GuardedAnalyst` runs before the model, so a refused question costs nothing. In order:

1. **Question check**: empty and over-long questions.
2. **Answer cache**: the same question, ignoring case and spacing, is paid for once; only complete answers are kept.
3. **Rate limit per asker**: a moving window per visitor or chat user.
4. **Rate limit per network**: per IPv4 /24 or IPv6 /64, so one host rotating addresses keeps its limit.
5. **Burst cap**: everyone's questions per minute together, against floods.
6. **Daily budget**: a hard USD limit per UTC day that survives restarts. It is released in 24 hourly shares, so a flood spends only what is released. Each question reserves its whole answer budget first, so parallel questions can't overshoot.

Limits count from the narrowest out, so one asker over their limit uses up nobody else's share. Inside each answer, `Limits` caps the model rounds, checked queries and cost, and `Models` refuses a model without a known price, so every budget holds.

The full guard table is in the [README](https://github.com/datenwissenschaften/agentic-data-analyst#the-pressure-valves); the threat model is in [SECURITY.md](https://github.com/datenwissenschaften/agentic-data-analyst/blob/main/SECURITY.md).
