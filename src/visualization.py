"""Drawing only. It receives finished numbers from src/figure_data.py and returns nothing to a run.

This file is outside the run identity, so it must not select runs, compute metrics or validate.
"""
from __future__ import annotations

import csv
import html
import math
import textwrap

import folium
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

INK, MUTED = "#191919", "#4B5563"
# Colour follows the method in every figure. Hollow marks stay visible where marks coincide.
STYLE = {
    "Exact-ILP": dict(color=INK, marker="^", hollow=True, ring=19),
    "Greedy": dict(color="#6B7280", marker="s", hollow=True, ring=24),
    "Equity-ILP": dict(color="#00966F", marker="D", hollow=True, ring=14.5),
    "LEG-Quantitative": dict(color="#F47230", marker="v", hollow=False, ring=7, size=12),
    "LEG-Verbal": dict(color="#257DE0", marker="o", hollow=False, ring=5),
    "LEG-Verbal (α=0.5)": dict(color="#257DE0", marker="o", hollow=False, ring=5),
    "LEG-Verbal (α=0)": dict(color="#257DE0", marker="o", hollow=True, ring=10),
}
FONTS = {"font.size": 10, "axes.titlesize": 10.5, "axes.labelsize": 10, "xtick.labelsize": 9.5,
         "ytick.labelsize": 9.5, "legend.fontsize": 9.5, "figure.dpi": 150, "axes.spines.top": False,
         "axes.spines.right": False, "axes.edgecolor": MUTED, "text.color": INK, "axes.labelcolor": INK}
WIDTH = 8.  # Inches. At the 6.7-inch text width of the report the smallest text prints at 7.5 points.


def _name(name):
    return name.replace("(a=0.0)", "(α=0)").replace("(a=0.5)", "(α=0.5)")


def _titled(label, text):
    """Real results need no label. Simulated and scripted ones keep it, so nobody can mistake them."""
    return text if label == "Live Gemini" else f"{label} · {text}"


def _error(value):
    return math.nan if value is None else value


def _limits(values):
    """Axis limits close to the drawn values, so small differences stay visible."""
    low, high = min(values), max(values)
    pad = (high-low)*.08 or .01
    return low-pad, high+pad


def _ends(rows, kind, scale=1.):
    """Both ends of every error bar. A missing SD counts as no bar."""
    return [(r[f"{kind}_mean"] + sign*(r[f"{kind}_sd"] or 0.))/scale for r in rows for sign in (-1, 1)]


def _figure(height, title, note, rows, cols, **kwargs):
    fig, axes = plt.subplots(rows, cols, figsize=(WIDTH, height), layout="constrained", **kwargs)
    fig.get_layout_engine().set(h_pad=.08, w_pad=.08)
    fig.suptitle(title, fontsize=12, fontweight="bold")
    fig.supxlabel("\n".join(textwrap.wrap(note, 112)), fontsize=9, color=MUTED)
    return fig, axes


def _legend_row(fig, axes, handles, labels, ncols=2):
    """Give the legend its own row, so it cannot cover marks, titles or notes."""
    rows, cols = axes[0, 0].get_gridspec().get_geometry()
    cell = fig.add_subplot(axes[0, 0].get_gridspec()[rows-1, :])
    cell.axis("off")
    cell.legend(handles, labels, loc="center", ncols=ncols, frameon=False, borderaxespad=0)
    for ax in axes[-1]:
        ax.remove()


def _grid(ax, axis="y"):
    ax.grid(axis=axis, alpha=.3)
    ax.set_axisbelow(True)


def _line(ax, x, y, error, style, label, **kwargs):
    ax.errorbar(x, y, yerr=error, color=style["color"], marker=style["marker"], markersize=style.get("size", 8), capsize=3,
                markerfacecolor="none" if style["hollow"] else style["color"], markeredgewidth=1.6,
                zorder=4 if style["hollow"] else 3, label=label, **kwargs)


def _small(method):
    """Smaller marks, so that they do not cover short error bars."""
    return dict(STYLE[method], size=6)


def _reference(ax, y, method, label):
    ax.axhline(y, color=STYLE[method]["color"], linestyle="--" if method == "Greedy" else ":", linewidth=1.5,
               label=label, zorder=2)


def feedback_figure(data):
    """Figure 1: verbal and quantitative feedback over the iterations, on zoomed axes."""
    c = data["convergence"]
    fig, axes = _figure(5.8, _titled(data["label"], "Verbal and quantitative feedback (15 stations, 15 km, α=0, β=1)"),
                        "The vertical axes do not start at zero. At α=0 the coverage guarantee is 0, so no bound "
                        "is drawn. " + data["notes"]["means"], 3, 2, height_ratios=[1, 1, .2])
    both = [r for rows in c["modes"].values() for r in rows]
    for col, (mode, method) in enumerate((("verbal", "LEG-Verbal"), ("quantitative", "LEG-Quantitative"))):
        rows = c["modes"][mode]
        x = [r["iteration"] for r in rows]
        for row, (kind, scale) in enumerate((("coverage", 1e6), ("alignment", 1.))):
            ax = axes[row, col]
            _line(ax, x, [r[f"{kind}_mean"]/scale for r in rows], [_error(r[f"{kind}_sd"])/scale for r in rows],
                  _small(method), f"{method}, mean ± sample SD", linewidth=1.6)
            references = [c[f"greedy_{kind}"]/scale]
            _reference(ax, references[0], "Greedy", "Greedy")
            if kind == "coverage":
                references.append(c["opt_coverage"]/scale)
                _reference(ax, references[1], "Exact-ILP", "Exact-ILP optimum")
            ax.set_ylim(*_limits(_ends(both, kind, scale) + references))  # Same axis for both methods.
            ax.set_title(f"{method}: {'population coverage' if kind == 'coverage' else 'advice score'}")
            ax.set_xticks(x)
            _grid(ax)
        axes[1, col].set_xlabel("Iteration (0 = initial Greedy)")
    axes[0, 0].set_ylabel("Covered population\n(millions of residents)")
    axes[1, 0].set_ylabel("Advice score\n(0 to 1)")
    handles = {}
    for ax in axes[0]:
        handles.update({label: handle for handle, label in zip(*ax.get_legend_handles_labels())})
    _legend_row(fig, axes, handles.values(), handles.keys())
    return fig


def alpha_figure(data):
    """Figure 2: zoomed coverage and advice score for each alpha, then coverage from zero with its proven bound."""
    rows, opt = data["alpha"], data["convergence"]["opt_coverage"]/1e6
    fig, axes = _figure(4.6, _titled(data["label"], "Coverage and advice score by α (15 stations, 15 km, β=1)"),
                        "The vertical axes in A and B do not start at zero. C shows the same coverage from zero, "
                        "together with the guarantee. " + data["notes"]["means"], 2, 3, height_ratios=[1, .24])
    zoomed, right, full = axes[0]
    x = range(len(rows))
    names = [f"{r['alpha']:g}" for r in rows]
    for ax, kind, scale in ((zoomed, "coverage", 1e6), (right, "alignment", 1.), (full, "coverage", 1e6)):
        for method in ("LEG-Verbal", "Greedy"):
            own = [(i, r) for i, r in enumerate(rows) if r["method"] == method]
            _line(ax, [i for i, _ in own], [r[f"{kind}_mean"]/scale for _, r in own],
                  [_error(r[f"{kind}_sd"])/scale for _, r in own], _small(method),
                  "LEG-Verbal, mean ± sample SD" if method == "LEG-Verbal" else "Greedy, one deterministic run",
                  linestyle="none")
        if kind == "coverage":
            _reference(ax, opt, "Exact-ILP", "Exact-ILP optimum (OPT)")
        ax.set_xticks(list(x), names)
        ax.margins(x=.1)
        ax.set_xlabel("α (1 = Greedy)")
        _grid(ax)
    full.plot(x, [r["bound"]/1e6 for r in rows], color=INK, marker="_", markersize=12, markeredgewidth=2.5,
              linewidth=1.2, linestyle="--", label=r"Theorem 4.1 lower bound, $(1-e^{-\alpha})\,$OPT", clip_on=False,
              zorder=5)
    zoomed.set_ylim(*_limits(_ends(rows, "coverage", 1e6) + [opt]))
    right.set_ylim(*_limits(_ends(rows, "alignment")))
    full.set_ylim(0, max(_ends(rows, "coverage", 1e6) + [opt])*1.06)
    for ax in (zoomed, full):
        ax.set_ylabel("Covered population (millions)")
    right.set_ylabel("Advice score (0 to 1)")
    zoomed.set_title("A. Coverage, zoomed")
    right.set_title("B. Advice score, zoomed")
    full.set_title("C. Coverage and guarantee")
    _legend_row(fig, axes, *full.get_legend_handles_labels())
    return fig


def comparison_figure(data):
    """Figure 3: all methods, then sensitivity to the number of stations and the radius."""
    fig, axes = _figure(7.6, _titled(data["label"], "Comparison by method, number of stations and radius"),
                        "The axes do not start at zero. Error bars show ± sample SD. Exact-ILP, Greedy and "
                        "Equity-ILP are deterministic, so they have none. Points in B, C and D are shifted sideways so "
                        "that equal values stay visible. " + data["notes"]["means"], 3, 2, height_ratios=[1, 1, .24])
    ax, handles = axes[0, 0], {}
    for r in data["tradeoff"]:
        name = f"{r['method']} (α={r['alpha']:g})" if r["method"] == "LEG-Verbal" else r["method"]
        _line(ax, [r["coverage_pct_mean"]], [r["alignment_mean"]], [_error(r["alignment_sd"])], STYLE[name],
              name + (" (α=0)" if name == "LEG-Quantitative" else ""), xerr=[_error(r["coverage_pct_sd"])], linestyle="none")
    ax.margins(.08)
    ax.set_xlabel("Coverage (% of represented population)")
    ax.set_ylabel("Advice score (0 to 1)")
    ax.set_title("A. Coverage and advice score\n(15 stations, 15 km)")
    _grid(ax, "both")
    handles.update({label: handle for handle, label in zip(*ax.get_legend_handles_labels())})
    handles = {label: handle.lines[0] for label, handle in handles.items()}  # Marker only.
    score, share = "Advice score (0 to 1)", "Coverage (% of represented population)"
    panels = ((axes[0, 1], "budget", "budget", "alignment", 5., "Number of stations", score,
               "B. Advice score by number of stations\n(15 km, LEG α=0.5)"),
              (axes[1, 0], "radius", "radius_km", "coverage_pct", 7., "Coverage radius (km)", share,
               "C. Coverage by radius\n(15 stations, LEG α=0.5)"),
              (axes[1, 1], "radius", "radius_km", "alignment", 7., "Coverage radius (km)", score,
               "D. Advice score by radius\n(15 stations, LEG α=0.5)"))
    for ax, key, variable, kind, spacing, xlabel, ylabel, title in panels:
        methods = [m for m in ("Exact-ILP", "Greedy", "Equity-ILP", "LEG-Verbal")
                   if any(r["method"] == m for r in data[key])]
        for i, method in enumerate(methods):
            rows = sorted((r for r in data[key] if r["method"] == method), key=lambda r: r[variable])
            shift = (i-(len(methods)-1)/2)*spacing*.09
            _line(ax, [r[variable]+shift for r in rows], [r[f"{kind}_mean"] for r in rows],
                  [_error(r[f"{kind}_sd"]) for r in rows], STYLE[method], method, linewidth=1.4)
        ax.set_xticks(sorted({r[variable] for r in data[key]}))
        ax.margins(.08)
        ax.set_xlabel(xlabel)
        ax.set_ylabel(ylabel)
        ax.set_title(title)
        _grid(ax)
    _legend_row(fig, axes, handles.values(), handles.keys(), ncols=3)
    return fig


def _shown(maps):
    return [n for n in ("Exact-ILP", "Equity-ILP", "LEG-Verbal (a=0.5)", "LEG-Verbal (a=0.0)") if n in maps["methods"]]


def _map_row(fig, grid, maps, dot=60):
    """One map per method in the first grid row, so no selected site can hide another method's site."""
    places = maps["localities"]
    lat = [p["lat"] for p in places]
    largest = max(p["population"] for p in places)
    first = None
    for i, name in enumerate(_shown(maps)):
        ax = first = fig.add_subplot(grid[0, i], sharex=first, sharey=first)
        method, style = maps["methods"][name], STYLE[_name(name)]
        ax.scatter([p["lon"] for p in places], lat, s=[(3+30*(p["population"]/largest)**.5)*dot/60 for p in places],
                   c="#C3C9D3", linewidths=0, rasterized=True)
        ax.scatter([s["lon"] for s in method["sites"]], [s["lat"] for s in method["sites"]], s=dot, zorder=5,
                   marker=style["marker"], linewidths=1.6, edgecolors=style["color"] if style["hollow"] else "white",
                   facecolors="none" if style["hollow"] else style["color"])
        ax.set_aspect(1/math.cos(math.radians((min(lat)+max(lat))/2)))
        ax.set_title(f"{_name(name)}\ncoverage {method['coverage_pct']:.1f}%\nadvice score {method['alignment']:.2f}")
        ax.set_xticks([34.5, 35.5])
        ax.set_xlabel("Longitude (°E)")
        ax.tick_params(labelleft=i == 0)
        ax.grid(alpha=.25)
        if i == 0:
            ax.set_ylabel("Latitude (°N)")


def map_figure(data):
    """Report Figure 4: only the maps, small enough for the last page of section 3."""
    maps = data["map"]
    fig = plt.figure(figsize=(WIDTH, 3.7), layout="constrained")
    fig.get_layout_engine().set(h_pad=.05, w_pad=.06)
    fig.suptitle(_titled(maps["label"], f"Selected sites ({maps['budget']} stations, {maps['radius_km']:g} km)"),
                 fontsize=12, fontweight="bold")
    fig.supxlabel("\n".join(textwrap.wrap(data["notes"]["single"], 112)), fontsize=9, color=MUTED)
    _map_row(fig, fig.add_gridspec(1, len(_shown(maps))), maps, dot=34)
    return fig


def spatial_figure(data):
    """The maps with a chart of stations per district."""
    maps = data["map"]
    shown = _shown(maps)
    fig = plt.figure(figsize=(WIDTH, 9.2), layout="constrained")
    fig.get_layout_engine().set(h_pad=.08, w_pad=.06)
    grid = fig.add_gridspec(2, len(shown), height_ratios=[1.75, 1])
    fig.suptitle(_titled(maps["label"], f"Selected sites and stations per district ({maps['budget']} stations, "
                 f"{maps['radius_km']:g} km)"), fontsize=12, fontweight="bold")
    fig.supxlabel("\n".join(textwrap.wrap(data["notes"]["single"] + " Coverage is % of represented population.", 112)),
                  fontsize=9, color=MUTED)
    _map_row(fig, grid, maps)
    ax = fig.add_subplot(grid[1, :])
    width = .84/len(shown)
    for i, name in enumerate(shown):
        style = STYLE[_name(name)]
        x = [j+(i-(len(shown)-1)/2)*width for j in range(len(maps["districts"]))]
        counts = [maps["methods"][name]["districts"][d] for d in maps["districts"]]
        faint = name == "LEG-Verbal (a=0.0)"
        bars = ax.bar(x, counts, width=width*.9, label=_name(name), linewidth=1.3, edgecolor=style["color"],
                      facecolor="white" if faint else style["color"], hatch="////" if faint else None)
        ax.bar_label(bars, [str(c) for c in counts], padding=2, fontsize=9)
    ax.set_xticks(range(len(maps["districts"])), [textwrap.fill(d, 9) for d in maps["districts"]])
    ax.set_ylim(0, max(max(maps["methods"][n]["districts"].values()) for n in shown)*1.15)
    ax.yaxis.get_major_locator().set_params(integer=True)
    ax.set_ylabel("Stations (count)")
    ax.set_xlabel("District")
    _grid(ax)
    ax.legend(loc="lower center", bbox_to_anchor=(.5, 1.), ncols=len(shown), frameon=False)
    return fig


def interactive_map(data):
    """Folium map. Rings of different sizes keep a site visible when several methods choose it."""
    maps = data["map"]
    places = maps["localities"]
    view = folium.Map(tiles=None, control_scale=True, zoom_snap=.25)
    folium.TileLayer("OpenStreetMap", control=False).add_to(view)
    bounds = [[f(p[k] for p in places) for k in ("lat", "lon")] for f in (min, max)]
    view.fit_bounds(bounds, padding=(0, 36))
    background = folium.FeatureGroup(name=f"All {len(places):,} localities, sized by population")
    for p in places:
        folium.CircleMarker(
            [p["lat"], p["lon"]], radius=max(1.5, min(9., (p["population"]/120000)**.5*5)), color="#64748B",
            weight=.5, fill=True, fill_opacity=.35, tooltip=html.escape(p["name_en"]),
            popup=(f"<b>{html.escape(p['name_en'])}</b> ({html.escape(p['name_he'])})<br>District: {p['district']}<br>"
                   f"Population: {p['population']:,} residents<br>Aged 65+: {p['elderly']:,} residents")).add_to(background)
    background.add_to(view)
    for name, method in maps["methods"].items():
        style, title = STYLE[_name(name)], html.escape(_name(name))
        symbol = "○" if style["hollow"] else "●"
        group = folium.FeatureGroup(show=name.startswith("LEG-"), name=(
            f"<span style='color:{style['color']};font-size:16px'>{symbol}</span> <b>{title}</b><br>"
            f"{method['coverage_pct']:.1f}% covered, advice score {method['alignment']:.2f}, Gini {method['gini']:.2f}"))
        for s in method["sites"]:
            folium.Circle([s["lat"], s["lon"]], radius=maps["radius_km"]*1000, color=style["color"], weight=1,
                          fill=True, fill_opacity=.06, interactive=False).add_to(group)
        for s in method["sites"]:
            folium.CircleMarker(
                [s["lat"], s["lon"]], radius=style["ring"], color=style["color"], weight=2.5,
                fill=not style["hollow"], fill_color=style["color"], fill_opacity=.95,
                tooltip=f"{title}: {html.escape(s['name_en'])}",
                popup=(f"<b>{title}: {html.escape(s['name_en'])}</b> ({html.escape(s['name_he'])})<br>"
                       f"District: {s['district']} ({html.escape(s['subdistrict'])})<br>"
                       f"Population: {s['population']:,} residents, {s['elderly']:,} aged 65+<br>"
                       f"Within {maps['radius_km']:g} km: {s['catchment']:,} residents")).add_to(group)
        group.add_to(view)
    folium.LayerControl(collapsed=False).add_to(view)
    note = html.escape(data["notes"]["single"])
    view.get_root().html.add_child(folium.Element(
        "<style>.leaflet-control-layers{font-size:13px;max-width:min(350px,45vw)}"
        ".leaflet-control-layers label{white-space:normal}.leaflet-popup-content{font-size:13px}</style>"
        "<div style='position:fixed;bottom:44px;left:12px;z-index:9999;max-width:min(290px,40vw);"
        "background:rgba(255,255,255,.95);padding:10px 14px;border-radius:8px;border:1px solid #CBD5E1;"
        "font:13px/1.45 Arial,sans-serif;color:#191919'>"
        f"<b>{_titled(maps['label'], 'LEG-Israel')}</b><br>{len(places):,} localities, {maps['total_population']:,} "
        f"represented residents<br>{maps['budget']} stations, radius {maps['radius_km']:g} km<br>"
        "Coverage is a share of represented residents. Advice score and Gini run from 0 to 1.<br>"
        f"Turn methods on or off at the top right.<br>{note}</div>"))
    return view


FIGURES = {
    "fig1_verbal_vs_quantitative.png": feedback_figure,
    "fig2_alpha_tradeoff.png": alpha_figure,
    "fig3_budget_and_radius_comparison.png": comparison_figure,
    "fig4_maps.png": map_figure,
    "fig4_spatial_and_district_comparison.png": spatial_figure,
}


def _with_alignment(rows, summary):
    """figure_data.json has no alignment by radius. Panel 3D reads it from the summary table of the same export."""
    if all("alignment_mean" in r for r in rows):
        return rows
    with open(summary, encoding="utf-8", newline="") as file:
        table = {(r["method"], float(r["radius_km"])): r for r in csv.DictReader(file) if r["exp_group"] == "exp4_radius"}
    done = []
    for r in rows:
        found = table[r["method"], r["radius_km"]]
        if not math.isclose(float(found["coverage_pct_mean"]), r["coverage_pct_mean"], rel_tol=1e-12):
            raise ValueError("The summary table does not belong to this figure data")
        done.append(dict(r, alignment_mean=float(found["alignment_mean"]),
                         alignment_sd=float(found["alignment_std"]) if found["alignment_std"] else None))
    return done


def draw_all(data, folder, summary=None):
    """Write every figure and the map from finished figure data and experiment_summary.csv."""
    data = dict(data, radius=_with_alignment(data["radius"], summary or folder/"experiment_summary.csv"))
    with plt.rc_context(FONTS):
        for filename, build in FIGURES.items():
            fig = build(data)
            fig.savefig(folder/filename)
            plt.close(fig)
    interactive_map(data).save(str(folder/"israel_allocation_map.html"))
