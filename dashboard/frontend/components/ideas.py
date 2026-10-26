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

from dashboard.frontend.theme import AMBER as YELLOW
from dashboard.frontend.theme import (
    BG,
    BLUE,
    BORDER,
    BORDER_SUBTLE,
    CODE,
    FONT_SANS,
    FS_SM,
    GREEN,
    MUTED,
    RED,
    SURFACE,
)
from dashboard.frontend.theme import TEXT as THEME_TEXT
from dashboard.frontend.theme import chip, rgba

logger = logging.getLogger(__name__)

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000/api")


def study_url(idea_id: str) -> str:
    """The idea's study page (study-dashboard template), served by the backend."""
    return f"{API_BASE_URL}/ideas/{idea_id}/study"


TEXT = THEME_TEXT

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
    return chip(text, color, marginRight="0.375rem")


def build_ideas_layout(data: dict) -> html.Div:
    """Header counts, the pool table and an (initially empty) detail panel."""
    ideas = (data or {}).get("ideas") or []
    if not ideas:
        return html.Div(
            "No ideas loaded — is the backend running (GET /api/ideas)?",
            className="empty-state",
        )
    counts = data.get("status_counts") or {}
    header = html.Div(
        [
            html.Div(
                [
                    html.H4("Idea Pool", className="page-title"),
                    html.P(
                        f"{len(ideas)} ideas from knowledge/reports/IDEAS.md · screening "
                        f"slots {data.get('in_flight', 0)}/{data.get('max_in_flight', 3)}",
                        className="page-subtitle",
                    ),
                ],
                className="page-header mb-2",
            ),
            html.Div(
                [
                    _badge(f"{k} {v}", STATUS_COLOR.get(k, MUTED))
                    for k, v in sorted(counts.items())
                ],
                className="mb-3",
            ),
        ]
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
            "backgroundColor": SURFACE,
            "color": TEXT,
            "border": "none",
            "borderBottom": f"1px solid {BORDER_SUBTLE}",
            "textAlign": "left",
            "padding": "7px 12px",
            "fontFamily": FONT_SANS,
            "fontSize": FS_SM,
            "fontVariantNumeric": "tabular-nums",
            "maxWidth": "320px",
            "overflow": "hidden",
            "textOverflow": "ellipsis",
        },
        style_header={
            "backgroundColor": SURFACE,
            "color": MUTED,
            "fontWeight": 500,
            "fontSize": "0.6875rem",
            "textTransform": "uppercase",
            "letterSpacing": "0.06em",
            "borderBottom": f"1px solid {BORDER}",
        },
        style_filter={
            "backgroundColor": BG,
            "color": TEXT,
            "borderBottom": f"1px solid {BORDER}",
        },
        style_data_conditional=[
            *[
                {
                    "if": {
                        "filter_query": f'{{last_verdict}} = "{v}"',
                        "column_id": "last_verdict",
                    },
                    "color": c,
                    "fontWeight": 600,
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
                "backgroundColor": rgba(BLUE, 0.12),
                "border": f"1px solid {BLUE}",
            },
            {
                "if": {"state": "selected"},
                "backgroundColor": rgba(BLUE, 0.12),
                "border": f"1px solid {BLUE}",
            },
        ],
        tooltip_data=[
            {"slug": {"value": r.get("sketch") or "", "type": "text"}} for r in rows
        ],
        tooltip_duration=None,
    )
    hint = html.P(
        "Click a row for its card below, or Study → open ↗ for the full study dashboard in a new tab. Type in the filter row to search (e.g. FAIL, etf, >12).",
        className="note mt-2 mb-3",
    )
    detail = dcc.Loading(html.Div(id="idea-detail"), type="dot", color=BLUE)
    return html.Div([header, table, hint, detail])


def _section(title, text):
    if not text:
        return None
    return html.Div(
        [
            html.H6(title, className="section-title mb-1"),
            dcc.Markdown(text, className="md-body"),
        ],
        className="mb-3",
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
                _badge(s["verdict"], color),
                html.Code(s["signal_id"], className="me-2"),
                html.Span(
                    [f"{s['date']} · spec ", html.Code(s["spec"], style=CODE)],
                    className="text-dim fs-sm",
                ),
            ]
        ),
        html.Div(s["summary"], className="fs-sm my-2"),
    ]
    if s.get("verdict_md"):
        body.append(
            html.Details(
                [
                    html.Summary("Full screen report"),
                    dcc.Markdown(
                        _demote_headings(s["verdict_md"]), className="md-body mt-2"
                    ),
                ]
            )
        )
    else:
        body.append(html.Div("screen report not found locally", className="note"))
    return html.Div(body, className="callout", style={"borderLeftColor": color})


def build_idea_detail(idea: dict) -> html.Div:
    """One idea: header, card, mechanism sections, score notes, related ideas, screens."""
    status_color = STATUS_COLOR.get(idea.get("status"), MUTED)
    header = html.Div(
        [
            html.Div(
                [
                    html.H4(f"{idea['id']} · {idea['slug']}", className="page-title"),
                    html.A(
                        [
                            html.I(className="fas fa-arrow-up-right-from-square"),
                            " Open study dashboard",
                        ],
                        href=study_url(idea["id"]),
                        target="_blank",
                        className="btn btn-sm btn-outline-secondary ms-auto",
                    ),
                ],
                className="d-flex align-items-start gap-3 mb-2",
            ),
            _badge(idea.get("kind") or "", BLUE),
            _badge(idea.get("status") or "", status_color),
            _badge(f"{idea.get('total')}/15", TEXT),
            _badge(f"via {idea.get('tradable_via')}", MUTED),
            _badge(f"family {idea.get('family')}", MUTED),
            _badge(f"data {idea.get('data')}", MUTED),
            _badge(f"evidence {idea.get('evidence_tier')}", MUTED),
        ],
        className="mb-3",
    )
    scores = html.Table(
        html.Tbody(
            [
                html.Tr(
                    [
                        html.Td(
                            n["axis"],
                            className="text-dim",
                            style={"verticalAlign": "top", "whiteSpace": "nowrap"},
                        ),
                        html.Td(
                            f"{n['score']}/5",
                            className="num",
                            style={"verticalAlign": "top"},
                        ),
                        html.Td(n["note"]),
                    ]
                )
                for n in idea.get("score_notes") or []
            ]
        ),
        className="mb-3",
    )
    related = (
        html.Div(
            [
                html.H6("Related ideas", className="section-title mb-1"),
                html.Ul(
                    [
                        html.Li(f"{r['id']} — {r['reason']}")
                        for r in idea.get("related") or []
                    ],
                    className="fs-sm",
                ),
            ]
        )
        if idea.get("related")
        else None
    )
    screens = idea.get("screens") or []
    screen_block = html.Div(
        [
            html.H6(f"Screens ({len(screens)})", className="section-title mb-2"),
            *(
                [_screen_card(s) for s in reversed(screens)]
                if screens
                else [html.P("Not screened yet.", className="note")]
            ),
        ],
        className="mb-3",
    )
    left = [
        _section("Sketch — the signal you would code", idea.get("sketch")),
        _section("Statement", idea.get("statement")),
        _section("Mechanism — who pays, why it persists", idea.get("mechanism")),
        _section("Applies to", idea.get("applies_to")),
        html.H6("Scores", className="section-title mb-1"),
        scores,
        _section("Evidence so far", idea.get("evidence")),
        _section("To test later", idea.get("to_test")),
        related,
    ]
    return html.Div(
        [
            header,
            dbc.Row(
                [
                    dbc.Col([c for c in left if c is not None], md=7),
                    dbc.Col(screen_block, md=5),
                ]
            ),
        ],
        className="data-card",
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
            f"{idea_id}: {resp.status_code} {resp.text[:200]}",
            className="note text-neg",
        )
    except Exception as e:  # backend down
        logger.error(f"Error fetching idea {idea_id}: {e}")
        return html.Div(f"Could not load {idea_id}: {e}", className="note text-neg")


__all__ = ["build_ideas_layout", "build_idea_detail"]
