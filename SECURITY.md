# Security policy

## Supported versions

Security fixes go into the latest minor release only. Upgrade to it to receive them.

## Reporting a vulnerability

Report vulnerabilities privately through
[GitHub private vulnerability reporting](https://github.com/datenwissenschaften/agentic-data-analyst/security/advisories/new).
Do not open a public issue. Include the affected version, the reproduction steps, the impact and any suggested
mitigation; leave out API keys and real data.

## Threat model

User questions, model output (generated SQL, chart choices, replies) and query results are untrusted. The DuckDB file
with its data tables and indexed docs pages, the application code, its configuration and the DuckDB library are
trusted operator inputs.

The security boundary is deterministic and lives in `src/agentic_data_analyst/database.py`. It holds whatever the
analyst or the reviewer model decides:

- Generated SQL must parse to exactly one `SELECT`. Its syntax tree may reference only the file's own tables in the
  `main` schema (and its own CTEs) and no table functions except `range`, `generate_series` and `unnest`. The docs
  index lives in its own schema, which the assistant reads only through `search_docs`.
- The database file is opened read-only, with external access disabled (no other files, no network), extension
  autoloading and installing disabled, memory and threads bounded, and the configuration locked so a query cannot
  loosen any of this.
- Every query has a deadline (interrupted after 20 s) and returns at most 200 rows.
- The analyst loop is bounded in model rounds, reviewed queries and cost per answer.
- `GuardedAnalyst` checks the question, rate limits per asker and per network, a burst cap and a daily budget before
  any model call.

The SQL reviewer agent is defence in depth for correctness, not part of the security boundary.

## Known limitations

- The library has no authentication or authorization; the application in front of it decides who may ask.
- Rate limits, the burst cap and the answer cache live in one process. The demo chat has a per-chat cost budget,
  which resets with a new chat, and no rate limits.
- Prompt injection can change _which_ `SELECT` the analyst writes. It cannot make the app write data, read files,
  reach the network or exceed the deadline, row cap or budgets.
- Questions, schema metadata, query results and docs passages are sent to the Anthropic API.
