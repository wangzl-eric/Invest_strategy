"""The benchmark lines the site adds to every shared growth chart (G307). Every price here is made up."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from knowledge.shared import book_chart as bc

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="node not installed")


def node(script: str) -> str:
    return subprocess.run(
        ["node", "-e", bc._CORE_JS + script], capture_output=True, text=True, check=True
    ).stdout


# ------------------------------------------------------------------ the arithmetic of the two betas


@needs_node
def test_the_slope_and_the_months_against_hand_arithmetic():
    # deviations (.00667, -.02333, .01667) and (0, -.03, .03): 0.0012 over 0.0018
    said = node(
        "console.log(BookChartCore.slope([.02,-.01,.03],[.01,-.02,.04]).toFixed(6))"
    )
    assert said.strip() == "0.666667"
    dates = ["2020-01-30", "2020-01-31", "2020-02-03", "2020-02-28", "2020-03-02"]
    y = [1.0, 1.1, 1.21, 1.089, 1.1979]
    cash = [1.0, 1.01, 1.01, 1.01, 1.01]
    call = "console.log(JSON.stringify(BookChartCore.months({},{},{},0,{})))"
    d, v = json.dumps(dates), json.dumps(y)
    # January: +10%. February: +10% then -10%. March, only begun: +10%.
    raw = json.loads(node(call.format(d, v, "null", "'raw'")))
    assert raw == pytest.approx([0.1, 1.1 * 0.9 - 1, 0.1])
    less = json.loads(node(call.format(d, v, json.dumps(cash), "'cash'")))
    assert less == pytest.approx([0.09, 1.1 * 0.9 - 1, 0.1])
    above = json.loads(node(call.format(d, v, json.dumps(cash), "'excess'")))
    assert above == pytest.approx(raw)
