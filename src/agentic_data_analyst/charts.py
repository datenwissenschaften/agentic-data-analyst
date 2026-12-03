"""Charts the analyst may ask for. The model only names the chart kind and columns; a UI builds the figure from the rows."""

from typing import Literal, TypedDict

from agentic_data_analyst.database import QueryResult

type ChartKind = Literal["bar", "line", "scatter"]
CHART_KINDS: tuple[ChartKind, ...] = ("bar", "line", "scatter")
Axis = Literal["x", "y", "color"]
AXES: tuple[Axis, ...] = ("x", "y", "color")


class Chart(TypedDict):
    kind: ChartKind
    x: str
    y: str
    # Splits the rows into one series per value; None for a single series.
    color: str | None
    title: str


def check_chart(chart: Chart, result: QueryResult) -> None:
    """Fail with a message the model can act on when the chart does not fit the result."""
    if chart["kind"] not in CHART_KINDS:
        raise ValueError(f"Unknown chart kind {chart['kind']!r}; use one of {', '.join(CHART_KINDS)}.")
    for axis in AXES:
        column = chart[axis]
        if column is not None and column not in result.columns:
            raise ValueError(f"Chart {axis} column {column!r} is not in the result columns {result.columns}.")
