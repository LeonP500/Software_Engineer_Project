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
    assert roots == {"__future__", "html", "math", "textwrap", "folium", "matplotlib"}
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
        assert len(legends) == 1
        frame = legends[0].get_window_extent(renderer)
        plots = [ax for ax in fig.axes if ax.axison]
        for ax in plots:
            assert not frame.overlaps(ax.get_window_extent(renderer)), "Legend covers data"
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
