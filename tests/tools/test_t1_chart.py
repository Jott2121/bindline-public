"""The README's T1 chart is drawn from the committed receipt and is current (stage 14)."""

import re

import pytest
from tools.charts import t1_delta_mae


def test_ch01_the_committed_svg_matches_a_fresh_render() -> None:
    assert t1_delta_mae.main(["--check"]) == 0


def test_ch02_the_chart_states_the_primary_view_as_results_does() -> None:
    svg = t1_delta_mae.OUT.read_text(encoding="utf-8")
    assert "y1: +0.33 [-0.05, +1.02]; y2: +12.2 [+1.16, +28.2]" in svg  # RESULTS line 10
    assert "103 holdout repositories" in svg


def test_ch03_geometry_on_a_made_up_receipt() -> None:
    """Zero sits mid-panel, the dot lies between its interval ends, and an all-zero panel is an
    error, not a division by zero (Fable on #256, m-4 and m-6)."""
    view = {"delta": 1.0, "interval": [-0.5, 2.0]}
    svg = t1_delta_mae.render({"n_h": 9, "views": {"primary": {"y1": view, "y2": view}}})
    zero = float(re.findall(r'class="zero" x1="([\d.]+)"', svg)[0])
    low, high = (float(x) for x in re.findall(r'class="ci" x1="([\d.]+)" x2="([\d.]+)"', svg)[0])
    dot = float(re.findall(r'class="dot" cx="([\d.]+)"', svg)[0])
    mid = (t1_delta_mae.LEFT + 150 + t1_delta_mae.W - t1_delta_mae.RIGHT - 70) / 2
    assert abs(zero - mid) < 0.01
    assert low < zero < dot < high
    flat = {"delta": 0.0, "interval": [0.0, 0.0]}
    with pytest.raises(ValueError, match="nothing to draw"):
        t1_delta_mae.render({"n_h": 9, "views": {"primary": {"y1": flat, "y2": flat}}})
