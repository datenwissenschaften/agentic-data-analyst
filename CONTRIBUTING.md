# Contributing

Issues and pull requests are welcome. For a security problem, follow [SECURITY.md](SECURITY.md) instead.

## Checks

CI runs these, and a pull request needs them green. The models are scripted in the tests, so no API key or network
is needed:

```bash
uv sync --dev --locked
make check   # ruff check, ruff format --check, strict mypy on src and tests, pytest with pytest-bdd
```

`make fix` applies the lint fixes and the formatting. If you change the docs site, build it as its workflow does:

```bash
uv run --locked --only-group docs zensical build --config-file docs-site/mkdocs.yml --clean --strict
```

## Conventions

The project follows [Kanso](https://github.com/datenwissenschaften/kanso); [AGENTS.md](AGENTS.md) holds the details.

- **Small pull requests**, one change each, every commit leaving the checks green.
- **Tests first**: a failing Given/When/Then scenario in `tests/bdd/features` with pytest-bdd, then the smallest
  change that makes it pass, then refactor.
- **[Conventional Commits](https://www.conventionalcommits.org/)**, for example `feat(guards): ...` or `fix: ...`;
  mark breaking changes with `!`.
- **The changelog**: note user-visible changes under Unreleased in [CHANGELOG.md](CHANGELOG.md).
