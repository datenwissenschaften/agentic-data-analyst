# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.4.4] - 2026-12-24

### Changed

- The README and the docs show only what you need to try, use or build on it.

## [0.4.3] - 2026-12-24

### Fixed

- The README and the docs match the code: Ask me anything runs on the website and in the docs, only docs pages are indexed, the question limit is per visitor and every setting is required.

### Fixed

- The README opens in plain words, and the docs say where RetroSpeedLab's Ask me anything really lives (the website and
  the docs, not Discord), which pages it indexes, and that every demo variable in `.env.example` is required.

## [0.4.2] - 2026-12-24

### Changed

- The README and the docs speak in the RetroSpeedLab AI's voice: shorter, plainer, with a game and steampunk lab flavour.

## [0.4.1] - 2026-12-03

### Added

- Claude Haiku 5.5 (`claude-haiku-5-5`): priced at its list price, sent an effort level and no server-side fallback,
  which it does not offer. The examples use it; it costs a tenth of Haiku 4.5.
- A documentation site at https://docs.datenwissenschaften.com/agentic-data-analyst/ with getting started, concepts,
  a reference generated from the code and the RetroSpeedLab case study, built strictly on every pull request.
- A changelog, a contributing guide, and supported versions in the security policy.

### Fixed

- `connect()` opens a file that is already open in the same process. DuckDB shares one instance per file, and the
  second connection failed with "Cannot change configuration option enable_external_access".

## [0.4.0] - 2026-12-03

### Added

- One assistant answers from the data, the docs or both. `read_pages` and `index_docs` split Markdown pages at their
  headings into passages and index them with DuckDB's full-text search (BM25) in the same file as the data; the
  `search_docs` tool returns passages with their page URL, and answers cite every page they use.
- The mode (`data`, `docs`, `data_and_docs`) is set in the `Domain`. A docs-only assistant offers only the search and
  declines data questions; when neither source holds the answer, the assistant says so.
- `GuardedAnalyst` takes a burst cap for everyone together and a rate limit per network; `network_key` maps a client
  address to its IPv4 /24 or IPv6 /64.
- The demo chat shows its docs searches and starts with docs and mixed questions.
- Releases publish to PyPI through trusted publishing.

### Changed

- **Breaking:** `Domain` takes a mode and optional rules, `Answer` carries passages, `connect` loads the `fts`
  extension, and the seed takes the docs folder.
- **Breaking:** `GuardedAnalyst` takes `burst` and `networks`, `ask()` takes the network key, and `DailyBudget` takes
  the current UTC time and releases the day's budget in 24 hourly shares that roll forward within the day.

## [0.3.0] - 2026-12-03

### Added

- The guards for a public front end: question check, answer cache, rate limit per asker and a daily budget that
  survives restarts, put in front of an analyst by `GuardedAnalyst`.
- A cap on the queries per question.
- `py.typed`, so applications that import the analyst get its types.

### Changed

- **Breaking:** the analyst is a library. `Analyst.answer(question)` returns an `Answer` with its text, queries, rows
  and usage, and `Models`, `Limits` and `Domain` are passed explicitly instead of read from the environment.
- The SQL allowlist is the opened file's own tables.
- Packaged with uv_build for Python 3.12+. Chainlit, pandas and Plotly move to the `demo` extra, whose synthetic seed
  races RetroSpeedLab's games.

[Unreleased]: https://github.com/datenwissenschaften/agentic-data-analyst/compare/v0.4.1...HEAD
[0.4.1]: https://github.com/datenwissenschaften/agentic-data-analyst/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/datenwissenschaften/agentic-data-analyst/releases/tag/v0.4.0
[0.3.0]: https://github.com/datenwissenschaften/agentic-data-analyst/pull/1
