"""All numbers and labels behind the figures. Part of the run identity, unlike the drawing code."""
from __future__ import annotations

import math

import pandas as pd

from src.evaluator import theoretical_guarantee_factor
from src.publication import LABELS, backend_mode, frame_label

SHOWN = ("Exact-ILP", "Greedy", "Equity-ILP", "LEG-Verbal (a=0.5)", "LEG-Verbal (a=0.0)")


def failure_notes(df):
    """Disclosure for figures of means and of single runs. Each execution counts once across groups."""
    runs = df[df["method"].str.startswith("LEG-")].drop_duplicates("execution_id")
    counts = runs["failure_class"].value_counts()
    failed = ", ".join(f"{counts[k]} {k}" for k in ("technical", "model", "other") if counts.get(k))
    size = runs[runs["used_in_summary"]].groupby(["method", "radius_km", "budget", "alpha"]).size()
    each = "/".join(str(n) for n in sorted(set(size))) or "0"
    excluded = f"Failed runs excluded: {failed or 'none'} (of {len(runs)} attempted)."
    return dict(means=f"LEG: first {each} valid runs per configuration, by run ID. {excluded}",
                single=f"LEG sites: one run per setting, the first valid run by ID. {excluded}")


def _plain(value):
    """JSON-ready scalars. An unavailable SD stays missing, never zero."""
    value = value.item() if hasattr(value, "item") else value
    return None if isinstance(value, float) and not math.isfinite(value) else value


def _summary(table, group, *fields):
    """Rows of the published summary, so figures and tables cannot disagree."""
    columns = dict(coverage_mean="coverage_mean", coverage_sd="coverage_std", coverage_pct_mean="coverage_pct_mean",
                   coverage_pct_sd="coverage_pct_std", alignment_mean="alignment_mean", alignment_sd="alignment_std")
    rows = table[table["exp_group"] == group].sort_values(["method", "radius_km", "budget", "alpha"])
    return [dict(method=r["method"], n=int(r["runs"]), **{k: _plain(r[k]) for k in ("alpha", "budget", "radius_km")},
                 **{f: _plain(r[columns[f]]) for f in fields}) for r in rows.to_dict("records")]


def _convergence(iterations, raw):
    if set(iterations["backend_mode"]) != set(raw["backend_mode"]):
        raise ValueError("Mixed convergence evidence")
    modes = {}
    for (mode, step), rows in iterations.groupby(["feedback_mode", "iteration"]):
        modes.setdefault(mode, []).append(dict(
            iteration=int(step), n=len(rows),
            coverage_mean=_plain(rows["coverage"].mean()), coverage_sd=_plain(rows["coverage"].std(ddof=1)),
            alignment_mean=_plain(rows["advice_alignment"].mean()),
            alignment_sd=_plain(rows["advice_alignment"].std(ddof=1))))
    greedy = raw[(raw["exp_group"] == "exp1_feedback") & (raw["method"] == "Greedy")].iloc[0]
    return dict(modes=modes, greedy_coverage=_plain(greedy["coverage"]), opt_coverage=_plain(greedy["opt_coverage"]),
                greedy_alignment=_plain(greedy["advice_alignment"]))


def map_data(instance, snapshots):
    """Selected sites, district counts and catchments for the static and interactive maps."""
    label = LABELS[backend_mode(r.params.get("llm_backend", "deterministic") for r in snapshots.values())]
    budgets = {r.params["effective_budget"] for r in snapshots.values()}
    if len(budgets) != 1:
        raise ValueError("Mixed map budgets")
    places = [dict(name_en=x.name_en, name_he=x.name_he, district=x.district, subdistrict=x.subdistrict,
                   lat=x.lat, lon=x.lon, population=int(x.population), elderly=int(x.elderly_65plus))
              for x in instance.localities]
    methods = {}
    for name in (*(n for n in SHOWN if n in snapshots), *(n for n in snapshots if n not in SHOWN)):
        res = snapshots[name]
        methods[name] = dict(
            coverage_pct=_plain(res.coverage_pct), alignment=_plain(res.advice_alignment), gini=_plain(res.equity_gini),
            districts={d: int(res.district_allocation.get(d, 0)) for d in instance.districts},
            sites=[dict(places[i], catchment=sum(places[c]["population"] for c in instance.coverage_sets[i]))
                   for i in res.selected_indices])
    return dict(label=label, budget=budgets.pop(), radius_km=float(instance.coverage_radius_km),
                districts=list(instance.districts), localities=places,
                total_population=int(instance.total_population), methods=methods)


def figure_data(out):
    """Collect everything the drawing code may show. It receives no run records or solver objects."""
    raw, summary = out["raw"], out["summary"]
    label = frame_label(raw[raw["used_in_summary"]])  # Failed runs carry no backend evidence.
    maps = map_data(out["instance_default"], out["map_snapshots"])
    if maps["label"] != label:
        raise ValueError("Mixed figure evidence")
    convergence = _convergence(out["iterations"], raw)
    alpha = _summary(summary, "exp2_alpha", "coverage_mean", "coverage_sd", "alignment_mean", "alignment_sd")
    for row in alpha:
        row["bound"] = theoretical_guarantee_factor(row["alpha"], 1.0) * convergence["opt_coverage"]
    tradeoff = _summary(summary, "exp1_feedback", "coverage_pct_mean", "coverage_pct_sd", "alignment_mean", "alignment_sd")
    tradeoff += [r for r in _summary(summary, "exp3_budget", "coverage_pct_mean", "coverage_pct_sd",
                                     "alignment_mean", "alignment_sd")
                 if r["budget"] == 15 and r["method"].startswith("LEG-")]
    return dict(label=label, notes=failure_notes(raw), convergence=convergence,
                alpha=sorted(alpha, key=lambda r: r["alpha"]), tradeoff=tradeoff,
                budget=_summary(summary, "exp3_budget", "alignment_mean", "alignment_sd"),
                radius=_summary(summary, "exp4_radius", "coverage_pct_mean", "coverage_pct_sd"), map=maps)
