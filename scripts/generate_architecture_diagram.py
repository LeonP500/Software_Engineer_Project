"""Draw docs/component_diagram.png, the component diagram of the report (section 2.5).

The figure is 3.4 inches wide, about half an A4 page, so font sizes here are the printed sizes.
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

WIDTH, HEIGHT = 3.4, 4.62  # Inches. One data unit is one inch.
INK, GREY = "#0F172A", "#334155"
TITLE, BODY = 8.5, 7.0  # Points at half a page wide.
LEFT, MAIN = 0.05, 2.0  # Left edge and width of the main column.
SMALL, SOLVERS, GAP = 0.42, 0.98, 0.17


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

    steps = [
        ("Data loader", "data_loader.py", "#EFF6FF", "#2563EB"),
        ("Solvers", "greedy.py: Greedy, GuidedGreedy\nilp.py: Exact-ILP, Equity-ILP", "#ECFDF5", "#059669"),
        ("Evaluator", "evaluator.py", "#FEF3C7", "#B45309"),
        ("Validator", "validator.py", "#FEF3C7", "#B45309"),
        ("Experiment runner", "experiments.py, run_store.py", "#F5F3FF", "#7C3AED"),
        ("Result files", "CSV and JSON", "#F8FAFC", "#475569"),
        ("Figures and map", "figure_data.py, visualization.py", "#F8FAFC", "#475569"),
    ]
    middle, top = LEFT + MAIN/2, HEIGHT - 0.05
    for i, (title, body, fill, edge) in enumerate(steps):
        height = SOLVERS if title == "Solvers" else SMALL
        if i:
            arrow(ax, (middle, top), (middle, top - GAP))
            top -= GAP
        box(ax, LEFT, top - height, MAIN, height, title, body, fill, edge)
        if title == "Solvers":
            # LEG is the only solver that talks to the language model.
            leg = (LEFT + 0.75, top - height + 0.07, MAIN - 0.85, 0.38)
            box(ax, *leg, "LEG", "leg.py", "#FFFFFF", edge)
            level, client = leg[1] + leg[3]/2, LEFT + MAIN + 0.3
            box(ax, client, level - 0.27, WIDTH - client - 0.05, 0.54, "Language-\nmodel client",
                "llm_client.py", "#FFF1F2", "#E11D48")
            arrow(ax, (leg[0] + leg[2], level), (client, level), "<|-|>")
        top -= height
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
