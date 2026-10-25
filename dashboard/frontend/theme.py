"""The dashboard's one design system: colours, type scale, inline-style helpers, Plotly template.

Every tab takes its colours and type from here (Python side) and from the matching CSS
variables in ``assets/custom.css`` (browser side) — keep the two token sets in sync.
Importing this module registers the ``pa_dark`` Plotly template as the default, so
figures need no per-chart background, font or grid settings.

Type: Inter for all text and numbers (numbers use tabular figures via the ``num``
class / ``NUM`` style so columns align); JetBrains Mono only for code-like identifiers
(signal ids, spec hashes).
"""

import plotly.graph_objects as go
import plotly.io as pio

# --- Colour tokens (mirror :root in assets/custom.css) ---------------------------------
BG = "#0f1115"
SURFACE = "#181b1f"
SURFACE_2 = "#1e2228"
BORDER = "#2a2e35"
BORDER_SUBTLE = "#22262b"

TEXT = "#e4e6eb"
MUTED = "#9094a1"
FAINT = "#6b7280"

BLUE = "#4da6ff"  # accent: links, selection, neutral values
GREEN = "#34d399"  # positive / ok
RED = "#f87171"  # negative / break
AMBER = "#fbbf24"  # warning / stale
PURPLE = "#a78bfa"  # secondary series, categories

# Categorical series order for charts with more than two lines
SERIES = [BLUE, PURPLE, AMBER, GREEN, "#f472b6", "#22d3ee", "#fb923c", RED]

# --- Type ------------------------------------------------------------------------------
FONT_SANS = "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"
FONT_MONO = "'JetBrains Mono', 'SFMono-Regular', Menlo, Consolas, monospace"

# One scale for the whole app (rem = 16px; mirrors --fs-* in custom.css)
FS_XS = "0.6875rem"  # 11px — captions, chips, table headers, provenance lines
FS_SM = "0.8125rem"  # 13px — table cells, secondary text, controls
FS_BASE = "0.875rem"  # 14px — body
FS_LG = "1rem"  # 16px — sub-headings inside a panel

# --- Inline-style helpers (prefer the CSS classes when a component takes className) -----
NUM = {"fontVariantNumeric": "tabular-nums", "whiteSpace": "nowrap"}
NUM_R = {**NUM, "textAlign": "right"}
CODE = {"fontFamily": FONT_MONO, "fontSize": "0.85em"}


def signed_color(value, invert=False):
    """GREEN for gains, RED for losses, MUTED for zero / missing (``invert`` for drawdowns)."""
    if value is None or value == 0:
        return MUTED
    positive = value > 0
    if invert:
        positive = not positive
    return GREEN if positive else RED


def rgba(hex_color: str, alpha: float) -> str:
    """``#rrggbb`` → ``rgba(r,g,b,alpha)`` for fills and tints."""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


def chip(text, color=MUTED, **style):
    """Outlined status chip (OK / WARN / source tags) — see ``.chip`` in custom.css."""
    from dash import html

    return html.Span(text, className="chip", style={"color": color, **style})


# --- Plotly template -------------------------------------------------------------------
_axis = dict(
    gridcolor=rgba(BORDER, 0.6),
    linecolor=BORDER,
    zerolinecolor=BORDER,
    tickfont=dict(color=MUTED, size=11),
    title=dict(font=dict(color=MUTED, size=11)),
)

pio.templates["pa_dark"] = go.layout.Template(
    layout=dict(
        font=dict(family=FONT_SANS, color=TEXT, size=12),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        colorway=SERIES,
        xaxis=_axis,
        yaxis=_axis,
        legend=dict(
            font=dict(color=MUTED, size=11),
            bgcolor="rgba(0,0,0,0)",
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
        ),
        hoverlabel=dict(
            bgcolor=SURFACE_2,
            bordercolor=BORDER,
            font=dict(family=FONT_SANS, color=TEXT, size=12),
        ),
        title=dict(font=dict(size=13, color=TEXT)),
        margin=dict(t=30, b=40, l=56, r=20),
    )
)
pio.templates.default = "plotly_dark+pa_dark"

# Standard Graph config: no mode bar, the font is inherited from the template
GRAPH_CONFIG = {"displayModeBar": False}
