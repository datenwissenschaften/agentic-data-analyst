"""Documentation the assistant can search: Markdown pages, split at their headings into passages, with a full-text index
(DuckDB's fts extension, BM25) in the same DuckDB file as the data.

The passages live in their own schema, so the SQL allowlist (the `main` tables) never reaches them; the assistant reads
them only through `search_docs`, and every passage carries the URL of its page so answers can cite it.
"""

import re
from collections.abc import Callable, Sequence
from dataclasses import astuple, dataclass
from pathlib import Path

import duckdb
from markdown_it import MarkdownIt

SCHEMA = "docs"
TABLE = f"{SCHEMA}.passages"
# The fts extension names the index schema after the table it indexes.
MATCH = f"fts_{SCHEMA}_passages.match_bm25"
# A section of a page fits a few paragraphs; longer ones are split so one search stays cheap.
MAX_PASSAGE_CHARS = 2000
MAX_PASSAGES = 5
FRONT_MATTER = re.compile(r"\A---\n.*?\n---\n", re.DOTALL)


@dataclass(frozen=True, slots=True)
class Page:
    # Where a reader opens the page; the answers cite it.
    url: str
    # Starts with a "# Title" heading, after optional YAML front matter.
    markdown: str


@dataclass(frozen=True, slots=True)
class Passage:
    title: str
    heading: str
    url: str
    text: str


def read_pages(folder: Path, url: Callable[[Path], str]) -> list[Page]:
    """Every Markdown file under `folder`; `url` maps a file's path relative to the folder to its public URL."""
    files = sorted(folder.rglob("*.md"))
    if not files:
        raise FileNotFoundError(f"{folder} has no Markdown pages")
    return [Page(url(file.relative_to(folder)), file.read_text(encoding="utf-8")) for file in files]


def index_docs(database: Path, pages: Sequence[Page], stemmer: str) -> int:
    """Write the pages' passages and their full-text index into `database`; returns the number of passages.

    `stemmer` is the language of the pages for DuckDB's fts, e.g. "porter" for English or "german". Building the index
    downloads the fts extension once if it is missing; the read-only connection then only loads it.
    """
    found = [passage for page in pages for passage in passages(page)]
    rows = [(number, *astuple(passage)) for number, passage in enumerate(found, start=1)]
    if not rows:
        raise ValueError("The pages hold no text to index")
    with duckdb.connect(str(database)) as con:
        con.install_extension("fts")
        con.load_extension("fts")
        con.execute(f"CREATE SCHEMA {SCHEMA}")
        con.execute(f"CREATE TABLE {TABLE} (passage_id INTEGER PRIMARY KEY, title VARCHAR, heading VARCHAR, url VARCHAR, text VARCHAR)")
        con.executemany(f"INSERT INTO {TABLE} VALUES (?, ?, ?, ?, ?)", rows)
        # A PRAGMA takes no parameters; the stemmer comes from the application, and DuckDB rejects unknown ones.
        quoted = stemmer.replace("'", "''")
        con.execute(f"PRAGMA create_fts_index('{TABLE}', 'passage_id', 'title', 'heading', 'text', stemmer = '{quoted}')")
    return len(rows)


def passages(page: Page) -> list[Passage]:
    """The page split at its headings; a section longer than MAX_PASSAGE_CHARS is split at its paragraphs."""
    lines = FRONT_MATTER.sub("", page.markdown).splitlines()
    tokens = MarkdownIt().parse("\n".join(lines))
    # (first line, line after the heading, heading text, level) of every heading; markdown-it skips code blocks.
    headings = [(t.map[0], t.map[1], tokens[i + 1].content, t.tag) for i, t in enumerate(tokens) if t.type == "heading_open" and t.map]
    title = next((text for _, _, text, level in headings if level == "h1"), None)
    if title is None:
        raise ValueError(f"The page {page.url} has no '# Title' heading")
    # Each section runs from the end of its heading to the start of the next; the text before the first is the intro.
    starts = [start for start, _, _, _ in headings] + [len(lines)]
    sections = [(title, 0, starts[0])] + [(text, end, starts[number + 1]) for number, (_, end, text, _) in enumerate(headings)]
    found: list[Passage] = []
    for heading, start, stop in sections:
        found += [Passage(title, heading, page.url, part) for part in _parts("\n".join(lines[start:stop]).strip())]
    return found


def _parts(text: str) -> list[str]:
    parts: list[str] = []
    for paragraph in text.split("\n\n"):
        if parts and len(parts[-1]) + len(paragraph) + 2 <= MAX_PASSAGE_CHARS:
            parts[-1] += "\n\n" + paragraph
        elif paragraph:
            parts.append(paragraph)
    # A single paragraph over the limit, such as a long table, is cut into pieces.
    return [part[start : start + MAX_PASSAGE_CHARS] for part in parts for start in range(0, len(part), MAX_PASSAGE_CHARS)]


def check_docs(con: duckdb.DuckDBPyConnection) -> None:
    found = con.cursor().execute("SELECT 1 FROM duckdb_tables() WHERE schema_name = ? AND table_name = 'passages'", [SCHEMA]).fetchone()
    if found is None:
        raise ValueError("The database has no docs to search; build them with index_docs")


def search_docs(con: duckdb.DuckDBPyConnection, query: str) -> list[Passage]:
    """The passages that match `query` best by BM25, at most MAX_PASSAGES; none when no word matches."""
    rows = (
        con.cursor()
        .execute(
            f"SELECT title, heading, url, text FROM (SELECT *, {MATCH}(passage_id, ?) AS score FROM {TABLE}) "
            "WHERE score IS NOT NULL ORDER BY score DESC LIMIT ?",
            [query, MAX_PASSAGES],
        )
        .fetchall()
    )
    return [Passage(*row) for row in rows]
