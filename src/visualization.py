"""Publication-quality Matplotlib figures and interactive Folium map of Israel."""

from __future__ import annotations

from pathlib import Path

import folium
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.evaluator import compute_covered_indices, theoretical_guarantee_factor
from src.publication import LABELS, backend_mode, frame_label
from src.models import AllocationResult, ProblemInstance

plt.rcParams.update(
    {
        "font.size": 10,
        "axes.titlesize": 11,
        "axes.labelsize": 10,
        "legend.fontsize": 8.5,
        "figure.dpi": 150,
    }
)


def snapshot_label(snapshots):
    return LABELS[backend_mode(r.params.get("llm_backend", "deterministic") for r in snapshots.values())]


def plot_verbal_vs_quantitative(
    df_iter: pd.DataFrame,
    df_raw: pd.DataFrame,
    out_path: Path,
) -> None:
    """Figure 1: Convergence over iterations (Verbal vs. Quantitative, like Paper Figs. 5-7)."""
    if set(df_iter["backend_mode"]) != set(df_raw["backend_mode"]):
        raise ValueError("Mixed convergence evidence")
    greedy_row = df_raw[
        (df_raw["exp_group"] == "exp1_feedback") & (df_raw["method"] == "Greedy")
    ].iloc[0]
    opt_cov = greedy_row["opt_coverage"] / 1e6
    greedy_cov = greedy_row["coverage"] / 1e6
    greedy_align = greedy_row["advice_alignment"]

    fig, axes = plt.subplots(2, 2, figsize=(11, 7), sharex=True)
    modes = [("verbal", "Verbal Feedback (LEG)"), ("quantitative", "Quantitative Feedback (Ablation)")]

    for col_idx, (mode, title) in enumerate(modes):
        sub = df_iter[df_iter["feedback_mode"] == mode]
        grp = sub.groupby("iteration").agg(
            cov_mean=("coverage", "mean"),
            cov_std=("coverage", "std"),
            align_mean=("advice_alignment", "mean"),
            align_std=("advice_alignment", "std"),
        ).fillna(0.0).reset_index()

        x = grp["iteration"].values
        # Top row: Population Coverage (Millions)
        ax_top = axes[0, col_idx]
        ax_top.bar(
            x,
            grp["cov_mean"] / 1e6,
            yerr=grp["cov_std"] / 1e6,
            capsize=3,
            color="#3B82F6" if mode == "verbal" else "#6366F1",
            alpha=0.85,
            label="Coverage (mean ± std)",
        )
        ax_top.axhline(greedy_cov, color="#111827", linestyle="--", linewidth=1.2, label="Greedy Baseline")
        ax_top.axhline(opt_cov, color="#10B981", linestyle=":", linewidth=1.3, label="Exact-ILP OPT")
        ax_top.set_title(f"{title} — Population Coverage")
        ax_top.set_ylabel("Covered Population (Millions)")
        ax_top.set_ylim(0, max(opt_cov * 1.12, 9.5))
        ax_top.grid(axis="y", alpha=0.3)
        ax_top.legend(loc="lower right")

        # Bottom row: Advice Alignment Score [0, 1]
        ax_bot = axes[1, col_idx]
        ax_bot.bar(
            x,
            grp["align_mean"],
            yerr=grp["align_std"],
            capsize=3,
            color="#EF4444" if mode == "verbal" else "#F59E0B",
            alpha=0.85,
            label="Advice Alignment (mean ± std)",
        )
        ax_bot.axhline(greedy_align, color="#111827", linestyle="--", linewidth=1.2, label="Greedy Baseline")
        ax_bot.set_title(f"{title} — Expert Advice Alignment")
        ax_bot.set_xlabel("Iteration (0 = Initial Greedy)")
        ax_bot.set_ylabel("Advice Alignment Score g_eval [0–1]")
        ax_bot.set_ylim(0, 1.05)
        ax_bot.set_xticks(x)
        ax_bot.grid(axis="y", alpha=0.3)
        ax_bot.legend(loc="lower right")

    fig.suptitle(
        frame_label(df_raw) + " · " + "Israel Emergency Facilities (b=15, R=15 km, α=0.0, β=1.0): Verbal vs. Quantitative Feedback",
        fontsize=12,
        fontweight="bold",
    )
    plt.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def plot_alpha_tradeoff(df_raw: pd.DataFrame, out_path: Path) -> None:
    """Figure 2: Coverage & Advice Alignment across alpha in {0, 0.25, 0.5, 0.75, 1.0} (Paper Fig. 8)."""
    sub = df_raw[df_raw["exp_group"] == "exp2_alpha"]
    grp = sub.groupby("alpha").agg(
        cov_mean=("coverage", "mean"),
        cov_std=("coverage", "std"),
        align_mean=("advice_alignment", "mean"),
        align_std=("advice_alignment", "std"),
        opt_cov=("opt_coverage", "first"),
    ).fillna(0.0).reset_index()

    alphas = grp["alpha"].values
    opt_cov_m = grp["opt_cov"].iloc[0] / 1e6
    bounds_m = [theoretical_guarantee_factor(a, 1.0) * opt_cov_m for a in alphas]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.3))
    x_pos = np.arange(len(alphas))
    labels = ["Greedy (n=1)" if a == 1 else f"{a:g}" for a in alphas]

    # Left: Coverage vs alpha + theoretical bound
    ax1.bar(
        x_pos,
        grp["cov_mean"] / 1e6,
        yerr=grp["cov_std"] / 1e6,
        capsize=4,
        color="#2563EB",
        alpha=0.85,
        label="Coverage (mean ± sample SD where available)",
    )
    ax1.plot(
        x_pos,
        bounds_m,
        color="#DC2626",
        marker="o",
        linewidth=2,
        linestyle="--",
        label="Theorem 4.1 Bound: (1 - e^-α) OPT",
    )
    ax1.axhline(opt_cov_m, color="#059669", linestyle=":", linewidth=1.6, label="Exact-ILP OPT")
    ax1.set_xticks(x_pos)
    ax1.set_xticklabels(labels)
    ax1.set_xlabel("Guarantee Parameter α (β = 1.0)")
    ax1.set_ylabel("Covered Population (Millions)")
    ax1.set_title("Population Coverage vs. α (with Theoretical Guarantee)")
    ax1.set_ylim(0, opt_cov_m * 1.15)
    ax1.grid(axis="y", alpha=0.3)
    ax1.legend(loc="lower right")

    # Right: Advice Alignment vs alpha
    ax2.bar(
        x_pos,
        grp["align_mean"],
        yerr=grp["align_std"],
        capsize=4,
        color="#E11D48",
        alpha=0.85,
        label="Alignment (mean ± sample SD where available)",
    )
    ax2.set_xticks(x_pos)
    ax2.set_xticklabels(labels)
    ax2.set_xlabel("Guarantee Parameter α (β = 1.0)")
    ax2.set_ylabel("Advice Alignment Score g_eval [0–1]")
    ax2.set_title("Expert Advice Alignment vs. α")
    ax2.set_ylim(0, 1.05)
    ax2.grid(axis="y", alpha=0.3)
    ax2.legend(loc="upper right")

    fig.suptitle(
        frame_label(df_raw) + " · " + "Controllable Coverage–Alignment Trade-Off as α Increases (Israel, b=15, R=15 km)",
        fontsize=12,
        fontweight="bold",
    )
    plt.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def plot_budget_and_radius_comparison(df_raw: pd.DataFrame, out_path: Path) -> None:
    """Figure 3: Multi-method comparison across Budgets (b=10,15,20) and Radii (R=8,15,25 km)."""
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.4))

    method_colors = {
        "Exact-ILP": "#059669",
        "Greedy": "#6B7280",
        "Equity-ILP": "#7C3AED",
        "LEG-Quantitative": "#F59E0B",
        "LEG-Verbal": "#2563EB",
    }

    # Panel A: Pareto frontier (Coverage % vs Advice Alignment at R=15km, b=15)
    ax = axes[0]
    b15 = df_raw[(df_raw["exp_group"].isin(["exp1_feedback", "exp3_budget"])) & (df_raw["budget"] == 15) & (df_raw["radius_km"] == 15.0)]
    for (method, alpha), grp in b15.groupby(["method", "alpha"]):
        label = f"{method} (α={alpha:g})" if "LEG" in method else method
        color = method_colors.get(method, "#111827")
        marker = "D" if "ILP" in method else ("s" if method == "Greedy" else "o")
        ax.errorbar(
            grp["coverage_pct"].mean(),
            grp["advice_alignment"].mean(),
            xerr=grp["coverage_pct"].std() if len(grp) > 1 else 0.0,
            yerr=grp["advice_alignment"].std() if len(grp) > 1 else 0.0,
            fmt=marker,
            markersize=8,
            capsize=3,
            color=color,
            label=label,
        )
    ax.set_xlabel("Population Coverage (% of Israel)")
    ax.set_ylabel("Advice Alignment Score g_eval [0–1]")
    ax.set_title("A. Coverage–Alignment Trade-Off (b=15, R=15 km)")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=7.5, loc="lower left")

    # Panel B: Budget sensitivity (b = 10, 15, 20)
    ax = axes[1]
    sub_b = df_raw[df_raw["exp_group"] == "exp3_budget"]
    for method in ["Exact-ILP", "Greedy", "Equity-ILP", "LEG-Quantitative", "LEG-Verbal"]:
        m_sub = sub_b[sub_b["method"] == method]
        if m_sub.empty:
            continue
        g = m_sub.groupby("budget").agg(
            align_m=("advice_alignment", "mean"),
            align_s=("advice_alignment", "std"),
        ).fillna(0.0).reset_index()
        ax.errorbar(
            g["budget"],
            g["align_m"],
            yerr=g["align_s"],
            marker="o",
            linewidth=2,
            capsize=3,
            color=method_colors[method],
            label=method,
        )
    ax.set_xticks([10, 15, 20])
    ax.set_xlabel("Facility Budget b (Stations)")
    ax.set_ylabel("Advice Alignment Score g_eval [0–1]")
    ax.set_title("B. Alignment Across Budgets (R=15 km, α=0.5)")
    ax.set_ylim(0.2, 1.05)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=7.5, loc="lower right")

    # Panel C: Radius sensitivity (R = 8, 15, 25 km) — Coverage % & Equity Gini
    ax = axes[2]
    sub_r = df_raw[df_raw["exp_group"] == "exp4_radius"]
    for method in ["Exact-ILP", "Greedy", "Equity-ILP", "LEG-Verbal"]:
        m_sub = sub_r[sub_r["method"] == method]
        if m_sub.empty:
            continue
        g = m_sub.groupby("radius_km").agg(
            cov_m=("coverage_pct", "mean"),
            cov_s=("coverage_pct", "std"),
        ).fillna(0.0).reset_index()
        ax.errorbar(
            g["radius_km"],
            g["cov_m"],
            yerr=g["cov_s"],
            marker="s",
            linewidth=2,
            capsize=3,
            color=method_colors[method],
            label=method,
        )
    ax.set_xticks([8, 15, 25])
    ax.set_xlabel("Coverage Radius R (km)")
    ax.set_ylabel("Population Coverage (%)")
    ax.set_title("C. Coverage Across Response Radii (b=15, α=0.5)")
    ax.set_ylim(45, 102)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=7.5, loc="lower right")

    fig.suptitle(
        frame_label(df_raw) + " · " + "Comparative Evaluation Across Methods, Budgets, and Response Radii",
        fontsize=12,
        fontweight="bold",
    )
    plt.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def plot_spatial_and_district_comparison(
    instance: ProblemInstance,
    snapshots: dict[str, AllocationResult],
    out_path: Path,
) -> None:
    """Figure 4: Static geographic map of Israel + district distribution (Paper Fig. 9 analog)."""
    fig, (ax_map, ax_bar) = plt.subplots(1, 2, figsize=(11.5, 5.5), gridspec_kw={"width_ratios": [1.05, 1.2]})

    # Spatial scatter of the current instance and selected facilities
    lons = [loc.lon for loc in instance.localities]
    lats = [loc.lat for loc in instance.localities]
    pops = np.array([loc.population for loc in instance.localities], dtype=float)
    sizes = 4 + 35 * (pops / pops.max()) ** 0.5

    ax_map.scatter(lons, lats, s=sizes, c="#CBD5E1", alpha=0.65, edgecolors="none", label=f"Localities (N={instance.num_localities:,})")

    styles = [
        ("Exact-ILP", "#059669", "^", 95),
        ("LEG-Verbal (a=0.5)", "#2563EB", "D", 85),
        ("LEG-Verbal (a=0.0)", "#DC2626", "o", 70),
    ]
    for name, color, marker, sz in styles:
        if name not in snapshots:
            continue
        res = snapshots[name]
        sel_lons = [instance.localities[i].lon for i in res.selected_indices]
        sel_lats = [instance.localities[i].lat for i in res.selected_indices]
        ax_map.scatter(
            sel_lons,
            sel_lats,
            s=sz,
            c=color,
            marker=marker,
            edgecolors="white",
            linewidths=0.8,
            alpha=0.92,
            zorder=5,
            label=f"{name} (cov={res.coverage_pct:.1f}%, g={res.advice_alignment:.2f})",
        )

    ax_map.set_xlabel("Longitude (°E)")
    ax_map.set_ylabel("Latitude (°N)")
    ax_map.set_title("Spatial Placement of 15 Emergency Stations (R=15 km)")
    ax_map.set_aspect("equal", adjustable="box")
    ax_map.grid(True, alpha=0.25)
    ax_map.legend(loc="lower right", fontsize=7.5)

    # Right: Grouped district allocation bar chart
    districts = instance.districts
    x = np.arange(len(districts))
    bar_methods = [
        ("Exact-ILP", "#059669"),
        ("Equity-ILP", "#7C3AED"),
        ("LEG-Verbal (a=0.5)", "#2563EB"),
        ("LEG-Verbal (a=0.0)", "#DC2626"),
    ]
    present = [(m, c) for m, c in bar_methods if m in snapshots]
    w = 0.8 / max(1, len(present))
    for idx, (name, color) in enumerate(present):
        vals = [snapshots[name].district_allocation.get(d, 0) for d in districts]
        offset = (idx - (len(present) - 1) / 2.0) * w
        ax_bar.bar(x + offset, vals, width=w, color=color, alpha=0.88, label=name)

    ax_bar.set_xticks(x)
    ax_bar.set_xticklabels(districts, rotation=22, ha="right")
    ax_bar.set_ylabel("Allocated Emergency Stations (Count)")
    ax_bar.set_title("Per-District Station Allocation Comparison (b=15)")
    ax_bar.grid(axis="y", alpha=0.3)
    ax_bar.legend(loc="upper right", fontsize=8)

    fig.suptitle(
        snapshot_label(snapshots) + " · " + "Spatial & Regional Allocation Patterns Across Israel's 7 Districts",
        fontsize=12,
        fontweight="bold",
    )
    plt.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def build_interactive_israel_map(
    instance: ProblemInstance,
    snapshots: dict[str, AllocationResult],
    out_html: Path,
) -> None:
    """Create an interactive Folium HTML map with toggleable method layers for class presentation."""
    label = snapshot_label(snapshots)
    budgets = {r.params["effective_budget"] for r in snapshots.values()}
    if len(budgets) != 1:
        raise ValueError("Mixed map budgets")
    budget = budgets.pop()
    m = folium.Map(location=[31.78, 35.05], zoom_start=8, tiles="OpenStreetMap")

    # Background sample of top 250 populated localities for visual context
    bg_layer = folium.FeatureGroup(name="Major Israeli Localities (Population)", show=True)
    for loc in sorted(instance.localities, key=lambda x: -x.population)[:250]:
        folium.CircleMarker(
            location=[loc.lat, loc.lon],
            radius=max(2.0, min(9.0, (loc.population / 120000.0) ** 0.5 * 5)),
            color="#64748B",
            fill=True,
            fill_opacity=0.35,
            weight=0.5,
            popup=f"<b>{loc.name_en}</b> ({loc.name_he})<br>District: {loc.district}<br>"
            f"Population: {loc.population:,}<br>Elderly 65+: {loc.elderly_65plus:,}",
        ).add_to(bg_layer)
    bg_layer.add_to(m)

    palette = {
        "Exact-ILP": ("#059669", False),
        "Greedy": ("#4B5563", False),
        "Equity-ILP": ("#7C3AED", False),
        "LEG-Verbal (a=0.5)": ("#2563EB", True),
        "LEG-Verbal (a=0.0)": ("#DC2626", True),
    }

    for name, res in snapshots.items():
        color, show_default = palette.get(name, ("#111827", False))
        layer_title = (
            f"{label} | {name} | Cov: {res.coverage_pct:.1f}% | Align: {res.advice_alignment:.2f} | "
            f"Gini: {res.equity_gini:.2f}"
        )
        fg = folium.FeatureGroup(name=layer_title, show=show_default)
        for idx in res.selected_indices:
            loc = instance.localities[idx]
            cov_pop = int(sum(instance.localities[c].population for c in instance.coverage_sets[idx]))
            # Coverage radius circle
            folium.Circle(
                location=[loc.lat, loc.lon],
                radius=instance.coverage_radius_km * 1000.0,
                color=color,
                weight=1.2,
                fill=True,
                fill_opacity=0.10,
            ).add_to(fg)
            # Facility marker
            folium.CircleMarker(
                location=[loc.lat, loc.lon],
                radius=7,
                color="white",
                weight=1.5,
                fill=True,
                fill_color=color,
                fill_opacity=0.95,
                popup=(
                    f"<b>[{name}] {loc.name_en}</b> ({loc.name_he})<br>"
                    f"District: {loc.district} ({loc.subdistrict})<br>"
                    f"Local Pop: {loc.population:,} | Elderly 65+: {loc.elderly_65plus:,}<br>"
                    f"Catchment ({instance.coverage_radius_km:g} km): {cov_pop:,} residents"
                ),
            ).add_to(fg)
        fg.add_to(m)

    folium.LayerControl(collapsed=False).add_to(m)

    # Add clean title legend overlay
    title_html = (
        '<div style="position: fixed; bottom: 20px; left: 20px; z-index: 9999; '
        'background: rgba(255,255,255,0.94); padding: 10px 14px; border-radius: 8px; '
        'border: 1px solid #CBD5E1; font-family: Arial, sans-serif; font-size: 12px; '
        'box-shadow: 0 2px 6px rgba(0,0,0,0.15);">'
        f'<b>{label} · LEG-Israel</b><br>'
        f'Dataset: {instance.num_localities:,} localities ({int(instance.total_population):,} pop) | '
        f'Budget b={budget} | Radius R={instance.coverage_radius_km:g} km<br>'
        'Toggle available methods in the top-right menu.'
        '</div>'
    )
    m.get_root().html.add_child(folium.Element(title_html))
    m.save(str(out_html))
