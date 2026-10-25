"""DASH-C10 design system: theme.py tokens match custom.css, Plotly default, no stray palettes."""

import re
from pathlib import Path

import plotly.graph_objects as go
import plotly.io as pio
import pytest

from dashboard.frontend import theme

pytestmark = pytest.mark.unit

FRONTEND = Path(__file__).resolve().parents[2] / "dashboard" / "frontend"
CSS = (FRONTEND / "assets" / "custom.css").read_text()

# theme.py constant → CSS variable it mirrors
PAIRS = {
    "BG": "--bg-primary",
    "SURFACE": "--bg-card",
    "SURFACE_2": "--bg-hover",
    "BORDER": "--border-color",
    "BORDER_SUBTLE": "--border-subtle",
    "TEXT": "--text-primary",
    "MUTED": "--text-secondary",
    "FAINT": "--text-muted",
    "BLUE": "--accent-blue",
    "GREEN": "--accent-green",
    "RED": "--accent-red",
    "AMBER": "--accent-yellow",
    "PURPLE": "--accent-purple",
    "FS_XS": "--fs-xs",
    "FS_SM": "--fs-sm",
    "FS_BASE": "--fs-base",
    "FS_LG": "--fs-lg",
}


def css_var(name: str) -> str:
    m = re.search(rf"{re.escape(name)}:\s*([^;]+);", CSS)
    assert m, f"{name} missing from custom.css"
    return m.group(1).strip()


@pytest.mark.parametrize("const,var", PAIRS.items())
def test_tokens_in_sync(const, var):
    assert getattr(theme, const).lower() == css_var(var).lower()


def test_plotly_template_is_default():
    assert "pa_dark" in pio.templates.default
    fig = go.Figure()
    fig.update_layout(template=pio.templates.default)
    layout = pio.templates[pio.templates.default].layout
    assert layout.font.family.startswith("Inter")
    assert layout.paper_bgcolor == "rgba(0,0,0,0)"
    assert list(layout.colorway)[:3] == theme.SERIES[:3]


def test_no_hard_coded_palettes_or_fonts_in_components():
    """Colours and fonts come from theme.py / custom.css, not per-module literals."""
    offenders = []
    for path in [FRONTEND / "app.py", *(FRONTEND / "components").glob("*.py")]:
        src = path.read_text()
        if re.search(r"""["']#[0-9a-fA-F]{6}["']""", src):
            offenders.append(f"{path.name}: hex colour literal")
        if "JetBrains Mono" in src or "fontFamily" in src.replace(
            '"fontFamily": FONT_SANS', ""
        ):
            offenders.append(f"{path.name}: font family literal")
    assert not offenders, offenders


def test_signed_color():
    assert theme.signed_color(1.0) == theme.GREEN
    assert theme.signed_color(-1.0) == theme.RED
    assert theme.signed_color(None) == theme.MUTED
    assert theme.signed_color(-0.05, invert=True) == theme.GREEN
    assert theme.rgba("#4da6ff", 0.1) == "rgba(77,166,255,0.1)"
