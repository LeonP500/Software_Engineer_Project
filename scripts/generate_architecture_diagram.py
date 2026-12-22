"""Generate a clean software component architecture diagram for the report & slides."""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as patches
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = ROOT / "docs" / "component_diagram.png"


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(11.5, 5.1), dpi=170)
    ax.set_xlim(0, 11.5)
    ax.set_ylim(0, 5.1)
    ax.axis("off")

    def box(x: float, y: float, w: float, h: float, title: str, body: str, fc: str, ec: str) -> None:
        rect = patches.FancyBboxPatch(
            (x, y),
            w,
            h,
            boxstyle="round,pad=0.06,rounding_size=0.12",
            facecolor=fc,
            edgecolor=ec,
            linewidth=1.5,
        )
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h - 0.20, title, ha="center", va="top", fontsize=9.2, fontweight="bold", color="#0F172A")
        ax.text(x + w / 2, y + h - 0.50, body, ha="center", va="top", fontsize=7.6, color="#334155", linespacing=1.35)

    def arrow(x1: float, y1: float, x2: float, y2: float, label: str = "") -> None:
        ax.annotate(
            "",
            xy=(x2, y2),
            xytext=(x1, y1),
            arrowprops=dict(arrowstyle="-|>", color="#475569", lw=1.4),
        )
        if label:
            ax.text((x1 + x2) / 2, y1 + 0.14, label, ha="center", va="bottom", fontsize=7.2, color="#334155", fontweight="bold")

    ax.text(
        5.75,
        4.85,
        "LEG-Israel Software Component Architecture (Modular Pipeline)",
        ha="center",
        va="center",
        fontsize=12,
        fontweight="bold",
        color="#0F172A",
    )

    # Row 1: 4 well-spaced boxes (y=2.65..4.45)
    box(
        0.15, 2.65, 2.25, 1.80,
        "1. Data Ingestion",
        "download_israel_data.py\ndata_loader.py\n- data.gov.il (1,082 cities)\n- GeoNames lat/lon\n- Haversine coverage\n- expert_advice.json",
        "#EFF6FF", "#2563EB",
    )

    box(
        3.15, 2.65, 2.55, 1.80,
        "2. Allocation Solvers",
        "solvers/greedy.py (Alg. 2)\nsolvers/ilp.py (Exact & Equity)\nsolvers/leg.py (LEG Alg. 1)\nsolvers/llm_client.py\n(Gemini API & Simulator)",
        "#ECFDF5", "#059669",
    )

    box(
        6.45, 2.65, 2.15, 1.80,
        "3. Evaluator & Validator",
        "evaluator.py\n- Coverage f(S)\n- Alignment g_eval(S)\n- Equity Gini\nvalidator.py\n- Constraints & Thm. 4.1",
        "#FEF3C7", "#D97706",
    )

    box(
        9.35, 2.65, 2.00, 1.80,
        "4. Analysis & UI",
        "experiments.py\nvisualization.py\n- Raw CSV/JSON logs\n- Matplotlib figures\n- Interactive Folium\n  Israel HTML map",
        "#F5F3FF", "#7C3AED",
    )

    # Horizontal arrows in clean 0.75-wide gaps
    arrow(2.48, 3.55, 3.07, 3.55, "Instance")
    arrow(5.78, 3.55, 6.37, 3.55, "S, h(S)")
    arrow(8.68, 3.55, 9.27, 3.55, "Metrics")

    # Feedback loop cleanly placed in the middle corridor (y=1.95..2.55)
    ax.annotate(
        "",
        xy=(4.42, 2.58),
        xytext=(7.52, 2.58),
        arrowprops=dict(arrowstyle="-|>", color="#D97706", lw=1.4, connectionstyle="arc3,rad=0.18"),
    )
    ax.text(
        5.97,
        2.02,
        "Iterative Δf, Δh & Verbal Reflection Loop (LEG Algorithm 1)",
        ha="center",
        va="center",
        fontsize=7.8,
        color="#92400E",
        fontweight="bold",
    )

    # Bottom row (y=0.20..1.55) - plenty of clearance below the feedback loop!
    box(
        0.15, 0.20, 5.40, 1.38,
        "5. Verification & Edge-Case Suite (tests/ & run_toy_example.py)",
        "- Hand-verified 2-district / 4-cell toy example & Paper Table 1 exact reproduction\n"
        "- Automated constraint & Theorem 4.1 checks on real Israel dataset (10 pytest tests)\n"
        "- Edge cases: empty input, b=0, b>|V|, contradictory advice, LLM repair clamping",
        "#FEF2F2", "#DC2626",
    )

    box(
        5.95, 0.20, 5.40, 1.38,
        "6. Reproducibility & Reporting (scripts/ & docs/)",
        "- Single-command benchmark runner (--llm gemini | simulated, fixed seeds)\n"
        "- Automatic English PDF report builder (<=10 pages across 4 required sections)\n"
        "- Stored raw CSV runs, seeds, parameters, and class presentation visuals",
        "#F8FAFC", "#475569",
    )

    plt.tight_layout()
    fig.savefig(OUT_PATH, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved component diagram to {OUT_PATH}")


if __name__ == "__main__":
    main()
