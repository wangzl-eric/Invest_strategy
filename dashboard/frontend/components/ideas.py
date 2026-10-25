"""Ideas tab: the idea pool as a sortable table, with one idea's full card on click (2026-10-24).

Data: ``GET /api/ideas`` (list, status counts, screening slots) and ``GET /api/ideas/{id}``
(mechanism sections, score notes, related ideas, every screen with its ``verdict.md``).
The pool is ``knowledge/reports/IDEAS.md``; the tab only reads it.
"""

import logging
import os
import re

import dash_bootstrap_components as dbc
import requests
from dash import Input, Output, callback, dash_table, dcc, html

logger = logging.getLogger(__name__)

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000/api")


def study_url(idea_id: str) -> str:
    """The idea's study page (study-dashboard template), served by the backend."""
    return f"{API_BASE_URL}/ideas/{idea_id}/study"


GREEN = "#34d399"
RED = "#f87171"
YELLOW = "#fbbf24"
BLUE = "#60a5fa"
MUTED = "#9094a1"
TEXT = "#e4e6eb"
PANEL = "#1e2130"
BORDER = "#2d3142"

VERDICT_COLOR = {"PASS": GREEN, "FAIL": RED, "PROVISIONAL": YELLOW}
STATUS_COLOR = {
    "unvalidated": MUTED,
    "selected": BLUE,
    "screening": YELLOW,
    "screened-pass": GREEN,
    "screened-fail": RED,
    "proposal": BLUE,
    "formal-review": BLUE,
    "pooled": GREEN,
    "graveyard": MUTED,
}
COLUMNS = [
    ("id", "Idea"),
    ("study", "Study"),
    ("slug", "Name"),
    ("kind", "Type"),
    ("status", "Status"),
    ("total", "Score /15"),
    ("family", "Family"),
    ("tradable_via", "Via"),
    ("data", "Data"),
    ("n_screens", "Screens"),
    ("last_verdict", "Last screen"),
    ("queue_score", "Queue"),
]


def _badge(text, color):
    return html.Span(
        text,
        style={
            "border": f"1px solid {color}",
            "color": color,
            "borderRadius": "10px",
            "padding": "1px 8px",
            "fontSize": "0.75rem",
            "marginRight": "6px",
            "whiteSpace": "nowrap",
        },
    )


def build_ideas_layout(data: dict) -> html.Div:
    """Header counts, the pool table and an (initially empty) detail panel."""
    ideas = (data or {}).get("ideas") or []
    if not ideas:
        return html.Div(
            "No ideas loaded — is the backend running (GET /api/ideas)?",
            style={"color": MUTED, "padding": "2rem"},
        )
    counts = data.get("status_counts") or {}
    header = html.Div(
        [
            html.Span(
                f"{len(ideas)} ideas", style={"color": TEXT, "marginRight": "12px"}
            ),
            *[
                _badge(f"{k} {v}", STATUS_COLOR.get(k, MUTED))
                for k, v in sorted(counts.items())
            ],
            html.Span(
                f"screening slots {data.get('in_flight', 0)}/{data.get('max_in_flight', 3)}",
                style={"color": MUTED, "marginLeft": "12px", "fontSize": "0.85rem"},
            ),
        ],
        style={"marginBottom": "12px"},
    )
    rows = [
        {
            **r,
            "queue_score": r["queue_score"] if r["queue_score"] is not None else "",
            "study": f"[open ↗]({study_url(r['id'])})",
        }
        for r in ideas
    ]
    table = dash_table.DataTable(
        id="ideas-table",
        data=rows,
        columns=[
            {
                "id": k,
                "name": n,
                **({"presentation": "markdown"} if k == "study" else {}),
            }
            for k, n in COLUMNS
        ],
        markdown_options={"link_target": "_blank"},
        sort_action="native",
        filter_action="native",
        page_action="native",
        page_size=15,
        style_table={"overflowX": "auto"},
        style_cell={
            "backgroundColor": PANEL,
            "color": TEXT,
            "border": f"1px solid {BORDER}",
            "textAlign": "left",
            "padding": "6px 10px",
            "fontSize": "0.85rem",
            "maxWidth": "320px",
            "overflow": "hidden",
            "textOverflow": "ellipsis",
        },
        style_header={
            "backgroundColor": "#151823",
            "color": MUTED,
            "fontWeight": "bold",
        },
        style_filter={"backgroundColor": "#151823", "color": TEXT},
        style_data_conditional=[
            *[
                {
                    "if": {
                        "filter_query": f'{{last_verdict}} = "{v}"',
                        "column_id": "last_verdict",
                    },
                    "color": c,
                    "fontWeight": "bold",
                }
                for v, c in VERDICT_COLOR.items()
            ],
            *[
                {
                    "if": {
                        "filter_query": f'{{status}} = "{s}"',
                        "column_id": "status",
                    },
                    "color": c,
                }
                for s, c in STATUS_COLOR.items()
            ],
            {
                "if": {"state": "active"},
                "backgroundColor": "#2a3a5a",
                "border": f"1px solid {BLUE}",
            },
        ],
        tooltip_data=[
            {"slug": {"value": r.get("sketch") or "", "type": "text"}} for r in rows
        ],
        tooltip_duration=None,
    )
    hint = html.Div(
        "Click a row for its card below, or Study → open ↗ for the full study dashboard in a new tab. Type in the filter row to search (e.g. FAIL, etf, >12).",
        style={"color": MUTED, "fontSize": "0.8rem", "margin": "6px 0 16px"},
    )
    detail = dcc.Loading(html.Div(id="idea-detail"), type="dot", color=BLUE)
    return html.Div([header, table, hint, detail])


def _section(title, text):
    if not text:
        return None
    return html.Div(
        [
            html.H6(title, style={"color": MUTED, "marginBottom": "4px"}),
            dcc.Markdown(text, style={"color": TEXT}),
        ],
        style={"marginBottom": "14px"},
    )


def _demote_headings(md: str) -> str:
    """Shrink the report's #/## headings so they fit the narrow screens column."""
    return re.sub(
        r"^(#{1,3}) ", lambda m: "#" * (len(m.group(1)) + 3) + " ", md, flags=re.M
    )


def _screen_card(s: dict):
    color = VERDICT_COLOR.get(s["verdict"], MUTED)
    body = [
        html.Div(
            [
                html.Strong(
                    s["verdict"], style={"color": color, "marginRight": "10px"}
                ),
                html.Code(s["signal_id"], style={"marginRight": "10px"}),
                html.Span(f"{s['date']} · spec {s['spec']}", style={"color": MUTED}),
            ]
        ),
        html.Div(s["summary"], style={"color": TEXT, "margin": "6px 0"}),
    ]
    if s.get("verdict_md"):
        body.append(
            html.Details(
                [
                    html.Summary(
                        "Full screen report", style={"color": BLUE, "cursor": "pointer"}
                    ),
                    dcc.Markdown(
                        _demote_headings(s["verdict_md"]),
                        style={"color": TEXT, "marginTop": "8px", "fontSize": "0.8rem"},
                    ),
                ]
            )
        )
    else:
        body.append(html.Div("screen report not found locally", style={"color": MUTED}))
    return dbc.Card(
        dbc.CardBody(body),
        style={
            "backgroundColor": "#151823",
            "border": f"1px solid {color}",
            "marginBottom": "10px",
        },
    )


def build_idea_detail(idea: dict) -> html.Div:
    """One idea: header, card, mechanism sections, score notes, related ideas, screens."""
    status_color = STATUS_COLOR.get(idea.get("status"), MUTED)
    header = html.Div(
        [
            html.H4(
                f"{idea['id']} · {idea['slug']}",
                style={"color": TEXT, "marginBottom": "6px"},
            ),
            html.A(
                "Open study dashboard ↗",
                href=study_url(idea["id"]),
                target="_blank",
                style={"color": BLUE, "display": "block", "marginBottom": "8px"},
            ),
            _badge(idea.get("kind") or "", BLUE),
            _badge(idea.get("status") or "", status_color),
            _badge(f"{idea.get('total')}/15", TEXT),
            _badge(f"via {idea.get('tradable_via')}", MUTED),
            _badge(f"family {idea.get('family')}", MUTED),
            _badge(f"data {idea.get('data')}", MUTED),
            _badge(f"evidence {idea.get('evidence_tier')}", MUTED),
        ],
        style={"marginBottom": "12px"},
    )
    scores = html.Table(
        html.Tbody(
            [
                html.Tr(
                    [
                        html.Td(
                            n["axis"],
                            style={
                                "color": MUTED,
                                "paddingRight": "12px",
                                "verticalAlign": "top",
                            },
                        ),
                        html.Td(
                            f"{n['score']}/5",
                            style={
                                "color": TEXT,
                                "paddingRight": "12px",
                                "verticalAlign": "top",
                            },
                        ),
                        html.Td(
                            n["note"], style={"color": TEXT, "fontSize": "0.85rem"}
                        ),
                    ]
                )
                for n in idea.get("score_notes") or []
            ]
        ),
        style={"marginBottom": "14px"},
    )
    related = (
        html.Div(
            [
                html.H6("Related ideas", style={"color": MUTED, "marginBottom": "4px"}),
                html.Ul(
                    [
                        html.Li(f"{r['id']} — {r['reason']}", style={"color": TEXT})
                        for r in idea.get("related") or []
                    ]
                ),
            ]
        )
        if idea.get("related")
        else None
    )
    screens = idea.get("screens") or []
    screen_block = html.Div(
        [
            html.H6(
                f"Screens ({len(screens)})",
                style={"color": MUTED, "marginBottom": "6px"},
            ),
            *(
                [_screen_card(s) for s in reversed(screens)]
                if screens
                else [html.Div("Not screened yet.", style={"color": MUTED})]
            ),
        ],
        style={"marginBottom": "14px"},
    )
    left = [
        _section("Sketch — the signal you would code", idea.get("sketch")),
        _section("Statement", idea.get("statement")),
        _section("Mechanism — who pays, why it persists", idea.get("mechanism")),
        _section("Applies to", idea.get("applies_to")),
        html.H6("Scores", style={"color": MUTED, "marginBottom": "4px"}),
        scores,
        _section("Evidence so far", idea.get("evidence")),
        _section("To test later", idea.get("to_test")),
        related,
    ]
    return dbc.Card(
        dbc.CardBody(
            [
                header,
                dbc.Row(
                    [
                        dbc.Col([c for c in left if c is not None], md=7),
                        dbc.Col(screen_block, md=5),
                    ]
                ),
            ]
        ),
        style={"backgroundColor": PANEL, "border": f"1px solid {BORDER}"},
    )


@callback(
    Output("idea-detail", "children"),
    Input("ideas-table", "active_cell"),
    prevent_initial_call=True,
)
def show_idea(active_cell):
    """Open the clicked idea (``row_id`` is the idea id, whatever the sort or filter)."""
    if not active_cell or not active_cell.get("row_id"):
        return html.Div()
    idea_id = active_cell["row_id"]
    try:
        resp = requests.get(f"{API_BASE_URL}/ideas/{idea_id}", timeout=10)
        if resp.status_code == 200:
            return build_idea_detail(resp.json())
        return html.Div(
            f"{idea_id}: {resp.status_code} {resp.text[:200]}", style={"color": RED}
        )
    except Exception as e:  # backend down
        logger.error(f"Error fetching idea {idea_id}: {e}")
        return html.Div(f"Could not load {idea_id}: {e}", style={"color": RED})


__all__ = ["build_ideas_layout", "build_idea_detail"]
