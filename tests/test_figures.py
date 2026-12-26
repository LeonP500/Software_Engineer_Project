"""Plotting stays outside the run identity, and every figure stays readable."""
import ast
import shutil
from itertools import combinations
from types import SimpleNamespace

import pytest
from matplotlib import pyplot as plt

from src import figure_data, run_store as store, visualization
from src.data_loader import load_israel_instance
from src.solvers.greedy import run_greedy
from tests.test_reproducibility import execute, replay

REPO = store.ROOT
OTHERS = sorted(str(f.relative_to(REPO)) for f in (REPO/"src").rglob("*.py")
                if str(f.relative_to(REPO)) != "src/visualization.py")


@pytest.fixture
def tree(tmp_path, monkeypatch):
    """A private copy of the code, so that these edits never touch the repository."""
    root = tmp_path/"copy"
    shutil.copytree(REPO/"src", root/"src", ignore=shutil.ignore_patterns("__pycache__"))
    (root/"scripts").mkdir()
    shutil.copy(REPO/"scripts/run_experiments.py", root/"scripts")
    monkeypatch.setattr(store, "ROOT", root)
    return root


def edit(path):
    path.write_bytes(path.read_bytes() + b"\n# edited\n")


def test_plotting_edit_allows_resume_and_replay_other_edits_block(tree, tmp_path):
    runs = tmp_path/"runs"
    first = execute(runs, stop_after=4)
    before = first["meta"]["plotting"]
    edit(tree/"src/visualization.py")
    resumed = execute(runs, source=first["run_dir"])
    assert resumed["run_dir"] == first["run_dir"] and resumed["meta"]["complete"]
    assert resumed["meta"]["cache_hits"] == 4
    restored = replay(runs, first["run_dir"])
    assert restored["summary"].equals(resumed["summary"]) and restored["meta"]["fresh_executions"] == 0
    # Each export names the plotting code it used. The run manifest does not contain it.
    after = restored["meta"]["plotting"]
    assert before["file"] == after["file"] == "src/visualization.py"
    assert before["sha256"] == store.sha((REPO/"src/visualization.py").read_bytes())
    assert after["sha256"] == store.sha((tree/"src/visualization.py").read_bytes()) != before["sha256"]
    for out, expected in ((first, before), (resumed, after), (restored, after)):
        assert store.decode((out["output_dir"]/"experiment_config.json").read_bytes())["plotting"] == expected
    assert b"visualization" not in (first["run_dir"]/"manifest.json").read_bytes()
    for name in ("src/publication.py", "src/figure_data.py", "scripts/run_experiments.py"):
        original = (tree/name).read_bytes()
        edit(tree/name)
        with pytest.raises(ValueError, match="Mismatched run identity"):
            execute(runs, source=first["run_dir"])
        with pytest.raises(ValueError, match="Mismatched run identity"):
            replay(runs, first["run_dir"])
        (tree/name).write_bytes(original)
    assert replay(runs, first["run_dir"])["meta"]["complete"]


def test_identity_covers_every_other_file(tree):
    """The check above compares whole manifests, so a changed identity blocks resume and replay."""
    original = store.code_identity()
    assert sorted(original) == sorted([*OTHERS, "scripts/run_experiments.py"])
    edit(tree/"src/visualization.py")
    assert store.code_identity() == original
    for name in original:
        content = (tree/name).read_bytes()
        edit(tree/name)
        changed = store.code_identity()
        assert [k for k in original if changed[k] != original[k]] == [name]
        (tree/name).write_bytes(content)
    (tree/"src/solvers/visualization.py").write_text("")
    assert store.code_identity() != original


def test_plotting_code_is_isolated():
    """It imports no project code, and only the experiment command imports it."""
    def imports(path):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                yield from (a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                yield "."*node.level + (node.module or "")
                yield from (f"{node.module}.{a.name}" for a in node.names)
    roots = {name.split(".")[0] for name in imports(REPO/"src/visualization.py")}
    assert roots == {"__future__", "csv", "html", "math", "textwrap", "folium", "matplotlib"}
    for path in [*(REPO/"src").rglob("*.py"), *(REPO/"scripts").glob("*.py")]:
        if any("visualization" in name for name in imports(path)):
            assert path == REPO/"scripts/run_experiments.py"


@pytest.fixture(scope="module")
def sample():
    """Real sites with invented scores, including equal values and wide error bars."""
    instance = load_israel_instance(csv_path=store.RELEASE/"localities.csv", advice_path=store.ADVICE,
                                    coverage_radius_km=15.)
    names = ("Exact-ILP", "Greedy", "Equity-ILP", "LEG-Verbal (a=0.5)", "LEG-Verbal (a=0.0)")
    snapshots = {}
    for name in names:
        res = run_greedy(instance, 15)
        res.params.update(llm_backend="simulated_offline" if name.startswith("LEG") else "deterministic",
                          effective_budget=15)
        snapshots[name] = res
    maps = figure_data.map_data(instance, snapshots)
    def row(method, alpha=1., budget=15, radius=15., **values):
        sd = .12 if method.startswith("LEG") else None
        return dict(dict(method=method, n=10 if sd else 1, alpha=alpha, budget=budget, radius_km=radius,
                         coverage_mean=9.8e6, coverage_sd=sd and 6e5, coverage_pct_mean=95., coverage_pct_sd=sd and 4.,
                         alignment_mean=.9, alignment_sd=sd, bound=6e6*alpha), **values)
    methods = ("Exact-ILP", "Greedy", "Equity-ILP", "LEG-Verbal")
    steps = [dict(row("LEG-Verbal"), iteration=i) for i in range(6)]
    failed = "Failed runs excluded: 19 technical, 8 model, 1 other (of 118 attempted)."
    return instance, dict(
        label=maps["label"], map=maps,
        notes=dict(means="LEG: first 10 valid runs per configuration, by run ID. " + failed,
                   single="LEG sites: one run per setting, the first valid run by ID. " + failed),
        convergence=dict(modes=dict(verbal=steps, quantitative=steps), greedy_coverage=10.4e6, opt_coverage=10.5e6,
                         greedy_alignment=.89),
        alpha=[row("LEG-Verbal", a) for a in (0., .25, .5, .75)] + [row("Greedy")],
        tradeoff=[row(m) for m in methods[:3]] + [row("LEG-Quantitative", 0.), row("LEG-Verbal", 0.),
                                                  row("LEG-Verbal", .5)],
        budget=[row(m, budget=b) for m in methods for b in (10, 15, 20)],
        radius=[row(m, radius=r) for m in methods for r in (8., 15., 25.)])


@pytest.mark.parametrize("build", visualization.FIGURES.values(), ids=visualization.FIGURES)
def test_nothing_hidden_clipped_or_tiny(sample, build):
    with plt.rc_context(visualization.FONTS):
        fig = build(sample[1])
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        def shown(text):
            return text.get_visible() and text.get_text().strip()
        texts = [t for t in fig.findobj(plt.Text) if shown(t)]
        for ax in fig.axes:  # Tick labels outside the axis limits are never drawn.
            for axis in (ax.xaxis, ax.yaxis):
                drawn = {id(label) for tick in axis._update_ticks() for label in (tick.label1, tick.label2)}
                hidden = {id(label) for tick in axis.get_major_ticks() for label in (tick.label1, tick.label2)} - drawn
                off = set() if ax.axison else {id(t) for t in axis.findobj(plt.Text)}
                texts = [t for t in texts if id(t) not in hidden | off]
        boxes = [(t, t.get_window_extent(renderer)) for t in texts]
        assert len(boxes) > 15
        for text, box in boxes:
            assert text.get_fontsize() >= 9, text
            assert fig.bbox.x0 <= box.x0 and box.x1 <= fig.bbox.x1 and fig.bbox.y0 <= box.y0 \
                and box.y1 <= fig.bbox.y1, f"Clipped: {text}"
        for (a, one), (b, two) in combinations(boxes, 2):
            assert not one.padded(-1).overlaps(two.padded(-1)), f"Overlap: {a} and {b}"
        legends = fig.findobj(plt.matplotlib.legend.Legend)
        assert len(legends) == (build is not visualization.map_figure)  # There the panel titles name the methods.
        plots = [ax for ax in fig.axes if ax.axison]
        for ax in plots:
            assert not legends or not legends[0].get_window_extent(renderer).overlaps(ax.get_window_extent(renderer)), "Legend covers data"
            assert ax.get_xlabel() or ax.get_subplotspec().rowspan.stop < ax.get_subplotspec().get_gridspec().nrows
        plt.close(fig)


def test_every_site_and_count_is_drawn(sample):
    instance, data = sample
    fig = visualization.spatial_figure(data)
    fig.canvas.draw()
    *panels, bars = fig.axes
    assert len(panels) == 4
    for ax in panels:
        background, sites = ax.collections
        assert len(background.get_offsets()) == instance.num_localities and len(sites.get_offsets()) == 15
        (x0, x1), (y0, y1) = ax.get_xlim(), ax.get_ylim()
        assert all(x0 < x < x1 and y0 < y < y1 for x, y in sites.get_offsets())
    compact = visualization.map_figure(data)
    assert [len(ax.collections[1].get_offsets()) for ax in compact.axes] == [15]*4
    plt.close(compact)
    assert sum(b.get_height() for b in bars.patches) == 4*15
    assert len(bars.patches) == 4*len(instance.districts)
    plt.close(fig)
    text = visualization.interactive_map(data).get_root().render()
    assert text.count("L.circleMarker(") == instance.num_localities + 5*15
    assert text.count("L.circle(") == 5*15
    # Coincident sites need separate rings.
    rings = sorted(visualization.STYLE[visualization._name(n)]["ring"] for n in data["map"]["methods"])
    assert all(b-a >= 4 for a, b in zip(rings, rings[1:]))


def test_mixed_map_evidence_rejected():
    def result(backend, budget):
        return SimpleNamespace(params=dict(llm_backend=backend, effective_budget=budget))
    for one, two in ((("simulated_offline", 15), ("scripted_offline", 15)),
                     (("simulated_offline", 15), ("simulated_offline", 10))):
        with pytest.raises(ValueError):
            figure_data.map_data(None, dict(a=result(*one), b=result(*two)))


def test_zoomed_points_and_visible_guarantee(sample):
    """Figures 1 and 2 show points on zoomed axes and say so. The guarantee stays in view from zero."""
    data = sample[1]
    first, second = visualization.feedback_figure(data), visualization.alpha_figure(data)
    zoomed = first.axes[:4] + second.axes[:2]
    full = second.axes[2]
    for ax in (*zoomed, full):
        assert not ax.patches and len(ax.containers) >= 1  # Error-bar points, no bars.
    assert all(ax.get_ylim()[0] > 0 for ax in zoomed) and full.get_ylim()[0] == 0
    for fig in (first, second):
        assert "do not start at zero" in fig._supxlabel.get_text().replace("\n", " ")
    bound = [line for line in full.get_lines() if "lower bound" in str(line.get_label())]
    assert len(bound) == 1 and list(bound[0].get_ydata()) == [r["bound"]/1e6 for r in data["alpha"]]
    # Every mean and both ends of every error bar lie inside the axes.
    for ax, kind, scale in ((second.axes[0], "coverage", 1e6), (second.axes[1], "alignment", 1.)):
        low, high = ax.get_ylim()
        assert all(low < end < high for end in visualization._ends(data["alpha"], kind, scale))
    plt.close(first)
    plt.close(second)


def test_alignment_by_radius_comes_from_the_same_export(tmp_path):
    rows = [dict(method="Greedy", radius_km=8., coverage_pct_mean=76.65), dict(method="LEG-Verbal", radius_km=8., coverage_pct_mean=76.27)]
    path = tmp_path/"experiment_summary.csv"
    path.write_text("exp_group,method,radius_km,coverage_pct_mean,alignment_mean,alignment_std\n"
                    "exp1_feedback,Greedy,8.0,76.65,0.1,\nexp4_radius,Greedy,8.0,76.65,0.88,\n"
                    "exp4_radius,LEG-Verbal,8.0,76.27,0.91,0.02\n")
    done = visualization._with_alignment(rows, path)
    assert [(r["alignment_mean"], r["alignment_sd"]) for r in done] == [(.88, None), (.91, .02)]
    assert "alignment_mean" not in rows[0]
    assert visualization._with_alignment(done, tmp_path/"absent.csv") is done
    rows[0]["coverage_pct_mean"] = 70.
    with pytest.raises(ValueError, match="does not belong"):
        visualization._with_alignment(rows, path)


def test_titles_use_report_words(sample):
    """Real results carry no provider label. Simulated ones stay marked in every figure and in the map."""
    data = sample[1]
    live = dict(data, label="Live Gemini", map=dict(data["map"], label="Live Gemini"))
    for build in visualization.FIGURES.values():
        for shown, marked in ((live, False), (data, True)):
            fig = build(shown)
            texts = " ".join(t.get_text() for t in fig.findobj(plt.Text)).lower()
            assert fig._suptitle.get_text().startswith("Offline simulation · ") is marked
            assert "live gemini" not in texts and "alignment" not in texts and "budget" not in texts
            plt.close(fig)
    assert "Offline simulation" in visualization.interactive_map(data).get_root().render()
    assert "Live Gemini" not in visualization.interactive_map(live).get_root().render()
