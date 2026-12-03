from pathlib import Path

import duckdb
import pytest

from agentic_data_analyst.database import connect
from agentic_data_analyst.docs import index_docs, read_pages
from agentic_data_analyst.seed import DOCS_URL, STEMMER, generate


@pytest.fixture(scope="session")
def docs_folder() -> Path:
    """The demo's pages double as the docs the tests search: one on the speedrun search, one on Pip Express."""
    return Path(__file__).parents[1] / "data" / "docs"


@pytest.fixture(scope="session")
def database_path(tmp_path_factory: pytest.TempPathFactory, docs_folder: Path) -> Path:
    """The real seed with the demo's docs, generated once into a temporary file."""
    path = tmp_path_factory.mktemp("data") / "speedruns.duckdb"
    generate(path, docs_folder)
    return path


@pytest.fixture(scope="session")
def con(database_path: Path) -> duckdb.DuckDBPyConnection:
    """The read-only, sandboxed connection the app uses."""
    return connect(database_path)


@pytest.fixture(scope="session")
def docs_con(tmp_path_factory: pytest.TempPathFactory, docs_folder: Path) -> duckdb.DuckDBPyConnection:
    """A database with the docs and no data tables, as a company website would have."""
    path = tmp_path_factory.mktemp("docs") / "website.duckdb"
    index_docs(path, read_pages(docs_folder, lambda page: DOCS_URL + page.as_posix()), STEMMER)
    return connect(path)
