"""
analytics.py - Session analytics and Plotly dashboard charts.

Produces interactive Plotly figures that are embedded directly
in the Gradio interface as HTML strings.
"""

from datetime import datetime
from typing import List, Dict
import json

try:
    import plotly.graph_objects as go
    import plotly.express as px
    from plotly.subplots import make_subplots
    PLOTLY_OK = True
except ImportError:
    PLOTLY_OK = False


# ---------------------------------------------------------------------------
# Colour palette (consistent across all charts)
# ---------------------------------------------------------------------------
COLORS = {
    "aadhaar":        "#4f8ef7",
    "pan":            "#a78bfa",
    "passport":       "#34d399",
    "bank_statement": "#fbbf24",
    "unknown":        "#94a3b8",
    "Valid":          "#22c55e",
    "Invalid":        "#ef4444",
    "Missing":        "#f59e0b",
}

PLOTLY_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="IBM Plex Mono, monospace", size=12, color="#e6edf3"),
    margin=dict(l=20, r=20, t=40, b=20),
    legend=dict(bgcolor="rgba(0,0,0,0)", bordercolor="rgba(255,255,255,0.1)"),
)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def build_analytics_dashboard(session_history: List[dict]) -> str:
    """
    Build a complete analytics dashboard as an HTML string.

    Parameters
    ----------
    session_history : list of session entry dicts.

    Returns
    -------
    HTML string embedding all charts, suitable for gr.HTML().
    """
    if not session_history:
        return _empty_dashboard()

    if not PLOTLY_OK:
        return _text_analytics(session_history)

    charts = [
        _doc_type_pie(session_history),
        _validation_bar(session_history),
        _processing_timeline(session_history),
        _field_completion_heatmap(session_history),
    ]

    html_parts = ["<div style='display:grid;grid-template-columns:1fr 1fr;gap:16px;padding:8px'>"]
    for fig in charts:
        html_parts.append(
            fig.to_html(full_html=False, include_plotlyjs="cdn", config={"displayModeBar": False})
        )
    html_parts.append("</div>")
    return "".join(html_parts)


def get_session_stats(session_history: List[dict]) -> Dict:
    """Return key numeric stats for the metric cards."""
    total = len(session_history)
    if total == 0:
        return {"total": 0, "valid_rate": 0, "doc_types": {}, "avg_fields": 0}

    all_statuses = []
    for entry in session_history:
        all_statuses.extend(entry.get("validation", {}).values())

    valid   = all_statuses.count("Valid")
    total_s = len(all_statuses) or 1
    valid_rate = round(valid / total_s * 100, 1)

    doc_counts = {}
    for entry in session_history:
        dt = entry.get("doc_type", "unknown")
        doc_counts[dt] = doc_counts.get(dt, 0) + 1

    avg_fields = round(
        sum(len(e.get("fields", {})) for e in session_history) / total, 1
    )

    return {
        "total":      total,
        "valid_rate": valid_rate,
        "doc_types":  doc_counts,
        "avg_fields": avg_fields,
    }


# ---------------------------------------------------------------------------
# Individual chart builders
# ---------------------------------------------------------------------------

def _doc_type_pie(session_history: List[dict]) -> "go.Figure":
    """Donut chart: document type distribution."""
    counts: Dict[str, int] = {}
    for entry in session_history:
        dt = entry.get("doc_type", "unknown")
        counts[dt] = counts.get(dt, 0) + 1

    labels  = list(counts.keys())
    values  = list(counts.values())
    clrs    = [COLORS.get(l, "#94a3b8") for l in labels]

    fig = go.Figure(go.Pie(
        labels=labels,
        values=values,
        hole=0.55,
        marker=dict(colors=clrs, line=dict(color="#0d1117", width=2)),
        textinfo="label+percent",
        textfont=dict(size=11),
    ))
    fig.update_layout(title="Document Types", **PLOTLY_LAYOUT)
    return fig


def _validation_bar(session_history: List[dict]) -> "go.Figure":
    """Grouped bar: valid / invalid / missing per document."""
    labels, valids, invalids, missings = [], [], [], []

    for i, entry in enumerate(session_history, 1):
        v = entry.get("validation", {})
        labels.append(f"Doc {i}")
        valids.append(sum(1 for s in v.values() if s == "Valid"))
        invalids.append(sum(1 for s in v.values() if s == "Invalid"))
        missings.append(sum(1 for s in v.values() if s == "Missing"))

    fig = go.Figure(data=[
        go.Bar(name="Valid",   x=labels, y=valids,   marker_color=COLORS["Valid"]),
        go.Bar(name="Invalid", x=labels, y=invalids, marker_color=COLORS["Invalid"]),
        go.Bar(name="Missing", x=labels, y=missings, marker_color=COLORS["Missing"]),
    ])
    fig.update_layout(
        title="Validation Results per Document",
        barmode="group",
        **PLOTLY_LAYOUT,
    )
    return fig


def _processing_timeline(session_history: List[dict]) -> "go.Figure":
    """Line chart: cumulative documents processed over time."""
    timestamps = []
    for entry in session_history:
        ts = entry.get("timestamp", datetime.now().strftime("%H:%M:%S"))
        timestamps.append(ts)

    fig = go.Figure(go.Scatter(
        x=list(range(1, len(timestamps) + 1)),
        y=list(range(1, len(timestamps) + 1)),
        mode="lines+markers",
        line=dict(color="#4f8ef7", width=2),
        marker=dict(size=8, color="#4f8ef7"),
        text=timestamps,
        hovertemplate="Document %{x}<br>Time: %{text}<extra></extra>",
    ))
    fig.update_layout(
        title="Processing Timeline",
        xaxis_title="Document #",
        yaxis_title="Cumulative Count",
        **PLOTLY_LAYOUT,
    )
    return fig


def _field_completion_heatmap(session_history: List[dict]) -> "go.Figure":
    """Heatmap: which fields were present/missing across documents."""
    all_fields: List[str] = []
    for entry in session_history:
        for f in entry.get("fields", {}):
            if f not in all_fields:
                all_fields.append(f)

    z, y_labels = [], []
    for i, entry in enumerate(session_history, 1):
        row = []
        validation = entry.get("validation", {})
        for field in all_fields:
            status = validation.get(field, "Missing")
            row.append(1 if status == "Valid" else (0.5 if status == "Invalid" else 0))
        z.append(row)
        y_labels.append(f"Doc {i}")

    fig = go.Figure(go.Heatmap(
        z=z,
        x=all_fields,
        y=y_labels,
        colorscale=[[0, "#ef4444"], [0.5, "#f59e0b"], [1, "#22c55e"]],
        showscale=True,
        colorbar=dict(
            tickvals=[0, 0.5, 1],
            ticktext=["Missing", "Invalid", "Valid"],
        ),
        hovertemplate="%{y} — %{x}<extra></extra>",
    ))
    fig.update_layout(
        title="Field Completion Heatmap",
        xaxis=dict(tickangle=-30),
        **PLOTLY_LAYOUT,
    )
    return fig


# ---------------------------------------------------------------------------
# Fallbacks
# ---------------------------------------------------------------------------

def _empty_dashboard() -> str:
    return """
    <div style='text-align:center;padding:3rem;color:#8b949e;font-family:IBM Plex Mono,monospace'>
      <div style='font-size:2rem;margin-bottom:1rem'>📊</div>
      <div>Process at least one document to see analytics.</div>
    </div>
    """


def _text_analytics(session_history: List[dict]) -> str:
    stats = get_session_stats(session_history)
    lines = [
        f"<pre style='font-family:monospace;color:#e6edf3;padding:1rem'>",
        f"Total Documents : {stats['total']}",
        f"Validation Rate : {stats['valid_rate']}%",
        f"Avg Fields/Doc  : {stats['avg_fields']}",
        "",
        "Document Breakdown:",
    ]
    for dt, cnt in stats["doc_types"].items():
        lines.append(f"  {dt:<20} : {cnt}")
    lines.append("</pre>")
    return "\n".join(lines)
