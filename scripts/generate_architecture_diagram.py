"""Draw docs/component_diagram.png, the component diagram of the report (section 2.5).

The figure is 6.7 inches wide, the text width of an A4 page, so font sizes here are the printed sizes.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = ROOT / "docs" / "component_diagram.png"

WIDTH, HEIGHT = 6.7, 1.82  # Inches. One data unit is one inch.
INK, GREY = "#0F172A", "#334155"
TITLE, BODY = 9.0, 7.5  # Points at full text width.


def box(ax, x, y, w, h, title, body, fill, edge):
    """Rounded box with its lower left corner at (x, y). Text starts at the top."""
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.06",
                                facecolor=fill, edgecolor=edge, linewidth=1.1))
    ax.text(x + w/2, y + h - 0.06, title, ha="center", va="top", fontsize=TITLE,
            fontweight="bold", color=INK, linespacing=1.1)
    below = 0.21 + 0.13*title.count("\n")
    ax.text(x + w/2, y + h - below, body, ha="center", va="top", fontsize=BODY, color=GREY,
            linespacing=1.25)


def arrow(ax, start, end, style="-|>"):
    ax.annotate("", xy=end, xytext=start, arrowprops=dict(
        arrowstyle=style, color=INK, lw=1.2, mutation_scale=9, shrinkA=0, shrinkB=0))


def draw():
    fig = plt.figure(figsize=(WIDTH, HEIGHT), dpi=400, facecolor="white")
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, WIDTH)
    ax.set_ylim(0, HEIGHT)
    ax.axis("off")

    blue, green, amber = ("#EFF6FF", "#2563EB"), ("#ECFDF5", "#059669"), ("#FEF3C7", "#B45309")
    violet, slate, red = ("#F5F3FF", "#7C3AED"), ("#F8FAFC", "#475569"), ("#FFF1F2", "#E11D48")
    high, low, tall, small = 0.86, 0.05, 0.91, 0.56  # Upper row runs left to right, lower row right to left.
    middle = high + 0.25
    box(ax, 0.05, middle, 1.05, 0.41, "Data loader", "data_loader.py", *blue)
    box(ax, 1.33, high, 2.4, tall, "Solvers", "", *green)
    box(ax, 1.43, high+0.13, 0.8, 0.44, "LEG", "leg.py", "#FFFFFF", green[1])
    for y, line in ((0.6, "greedy.py: Greedy,"), (0.48, "GuidedGreedy"), (0.305, "ilp.py: Exact-ILP,"), (0.185, "Equity-ILP")):
        ax.text(2.36, high+y, line, ha="left", va="center", fontsize=BODY, color=GREY)
    box(ax, 3.96, middle, 1.03, 0.41, "Evaluator", "evaluator.py", *amber)
    box(ax, 5.17, middle, 1.48, 0.41, "Validator", "validator.py", *amber)
    box(ax, 5.17, low, 1.48, small, "Experiment runner", "experiments.py,\nrun_store.py", *violet)
    box(ax, 3.96, low, 1.03, small, "Result files", "CSV and JSON", *slate)
    box(ax, 2.36, low, 1.37, small, "Figures and map", "figure_data.py,\nvisualization.py", *slate)
    box(ax, 1.05, low, 1.11, small, "Language-\nmodel client", "llm_client.py", *red)

    row, below = middle + 0.205, low + small/2
    for start, end in ((1.10, 1.33), (3.73, 3.96), (4.99, 5.17)):
        arrow(ax, (start, row), (end, row))
    arrow(ax, (5.91, middle), (5.91, low+small))
    for start, end in ((5.17, 4.99), (3.96, 3.73)):
        arrow(ax, (start, below), (end, below))
    arrow(ax, (1.83, high+0.13), (1.83, low+small), "<|-|>")  # LEG is the only solver that calls the model.
    return fig


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=OUT_PATH)
    path = parser.parse_args().output
    fig = draw()
    fig.savefig(path)
    plt.close(fig)
    print(f"Saved component diagram to {path}")


if __name__ == "__main__":
    main()
