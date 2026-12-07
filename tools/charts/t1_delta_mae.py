"""Draw T1's result as an SVG from its committed receipt (roadmap stage 14, "one real-data chart").

The chart shows the primary view's ΔMAE (the capacity model's mean absolute error minus the
additive baseline's) for y1 and y2 on the holdout, each with its 95% bootstrap interval, against
zero. Above zero, the capacity model is worse. It reads only `data-manifests/t1/receipt/
t1-receipt.json`: aggregates, no repository and no raw page. Standard library only; the output is
byte-stable, and `tests/tools/test_t1_chart.py` checks the committed SVG against a fresh run.

Usage: `uv run python tools/charts/t1_delta_mae.py [--check]`.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
RECEIPT = REPO / "data-manifests" / "t1" / "receipt" / "t1-receipt.json"
OUT = REPO / "docs" / "img" / "t1-delta-mae.svg"
ONE_DECIMAL_FROM = 10  # values this large print with one decimal
PANELS = (("y1", "y1: PRs merged per month (PRs)"), ("y2", "y2: median hours to merge (h)"))
W, PANEL_H, TOP, LEFT, RIGHT = 680, 96, 80, 24, 24
STYLE = """<style>
.bg{fill:#ffffff}.ink{fill:#1d1d1f}.muted{fill:#5f6368}.zero{stroke:#9aa0a6}
.ci{stroke:#3c4043}.dot{fill:#3c4043;stroke:#ffffff}
@media (prefers-color-scheme: dark){.bg{fill:#1f1f1f}.ink{fill:#e8eaed}.muted{fill:#b4b8bd}
.zero{stroke:#80868b}.ci{stroke:#dadce0}.dot{fill:#dadce0;stroke:#1f1f1f}}
text{font:13px system-ui,-apple-system,Segoe UI,sans-serif}.h{font-weight:600;font-size:15px}
</style>"""


def _num(x: float) -> str:
    return f"{x:+.2f}" if abs(x) < ONE_DECIMAL_FROM else f"{x:+.1f}"


def _panel(y: int, label: str, view: dict[str, Any]) -> list[str]:
    delta = float(view["delta"])
    low, high = (float(v) for v in view["interval"])
    span = max(abs(low), abs(high), abs(delta)) * 1.15
    if span == 0:
        raise ValueError(f"{label}: the difference and its interval are all 0; nothing to draw")
    x0, x1 = LEFT + 150, W - RIGHT - 70

    def sx(v: float) -> float:
        return round(x0 + (v + span) / (2 * span) * (x1 - x0), 2)

    mid = y + 46
    return [
        f'<text class="ink" x="{LEFT}" y="{y + 20}">{label}</text>',
        f'<text class="muted" x="{sx(0)}" y="{mid - 14}" text-anchor="middle">0</text>',
        f'<line class="zero" x1="{sx(0)}" x2="{sx(0)}" y1="{mid - 10}" y2="{mid + 10}" '
        'stroke-width="1"/>',
        f'<line class="ci" x1="{sx(low)}" x2="{sx(high)}" y1="{mid}" y2="{mid}" '
        'stroke-width="2" stroke-linecap="round"/>',
        f'<circle class="dot" cx="{sx(delta)}" cy="{mid}" r="5" stroke-width="2"/>',
        *(
            f'<text class="muted" x="{sx(v)}" y="{mid + 26}" text-anchor="middle">{_num(v)}</text>'
            for v in (low, high)
        ),
        f'<text class="ink" x="{x1 + 12}" y="{mid + 4}">{_num(delta)}</text>',
    ]


def render(receipt: dict[str, Any]) -> str:
    primary = receipt["views"]["primary"]
    n_h = receipt["n_h"]
    height = TOP + PANEL_H * len(PANELS) + 40
    body = [
        f'<rect class="bg" width="{W}" height="{height}" rx="8"/>',
        f'<text class="ink h" x="{LEFT}" y="28">T1: the capacity model against the additive '
        "baseline</text>",
        f'<text class="muted" x="{LEFT}" y="48">Mean absolute error, capacity model minus additive '
        f"baseline, on {n_h} holdout repositories.</text>",
        f'<text class="muted" x="{LEFT}" y="66">Dot: the difference; line: its 95% interval. '
        "Above 0, the capacity model is worse.</text>",
    ]
    for i, (key, label) in enumerate(PANELS):
        body += _panel(TOP + i * PANEL_H, label, primary[key])
    body.append(f'<text class="muted" x="{LEFT}" y="{height - 14}">Source: '
                "data-manifests/t1/receipt/t1-receipt.json (primary view). T1 fails (K3, "
                "ADR-0026).</text>")  # fmt: skip
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" '
            f'viewBox="0 0 {W} {height}" role="img" aria-labelledby="t d">')  # fmt: skip
    title = "<title id=\"t\">T1: the capacity model's error minus the additive baseline's</title>"
    desc = ('<desc id="d">' + "; ".join(
        f"{k}: {_num(float(primary[k]['delta']))} "
        f"[{_num(float(primary[k]['interval'][0]))}, "
        f"{_num(float(primary[k]['interval'][1]))}]"
        for k, _ in PANELS) + "</desc>")  # fmt: skip
    return "\n".join([head, title, desc, STYLE, *body, "</svg>"]) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="exit 1 if the SVG is stale")
    args = parser.parse_args(argv)
    svg = render(json.loads(RECEIPT.read_text(encoding="utf-8")))
    if args.check:
        stale = not OUT.is_file() or OUT.read_text(encoding="utf-8") != svg
        sys.stdout.write("t1 chart: stale\n" if stale else "t1 chart: current\n")
        return int(stale)
    OUT.write_text(svg, encoding="utf-8")
    sys.stdout.write(f"t1 chart: wrote {OUT.relative_to(REPO)}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
