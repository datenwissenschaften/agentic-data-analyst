"""Plotly figures for the demo chat (the `demo` extra); the library itself needs neither pandas nor Plotly."""

import pandas as pd
import plotly.express as px
from plotly.graph_objects import Figure

from agentic_data_analyst.charts import Chart, check_chart
from agentic_data_analyst.database import QueryResult


def build_figure(chart: Chart, result: QueryResult) -> Figure | None:
    """The figure, or None when there are no rows to plot."""
    check_chart(chart, result)
    if not result.rows:
        return None
    frame = pd.DataFrame(result.rows, columns=result.columns)
    plot = {"bar": px.bar, "line": px.line, "scatter": px.scatter}[chart["kind"]]
    figure: Figure = plot(frame, x=chart["x"], y=chart["y"], color=chart["color"], title=chart["title"])
    if chart["kind"] == "bar":
        figure.update_layout(barmode="group")
    return figure
