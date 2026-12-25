"""S4 frozen input identity and single-writer append-only execution journal (Linux)."""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import platform
import threading
import uuid
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

from src.data_loader import DEFAULT_ADVICE, ROOT_DIR as ROOT, load_israel_instance

AUTHORIZATIONS = ROOT / "runs/authorizations"
RELEASE = ROOT / "data/frozen/s1-2024-v1"
DATA_SHA = "50cf0749aef3d0fb14b53861474258e92241006da29ca59aab2eaed20fc44e85"
PROMPT_VERSION = "s2-algorithm1-v1"


def now():
    return datetime.now(timezone.utc).isoformat()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(value):
    return sha(canonical(value))


def require(condition, message="Invalid or inconsistent run evidence"):
    if not condition:
        raise ValueError(message)


def decode(data):
    def unique(pairs):
        fields = dict(pairs)
        require(len(fields) == len(pairs), "Duplicate JSON key")
        return fields
    value = json.loads(data, object_pairs_hook=unique)
    require(canonical(value) == data, "Noncanonical or malformed JSON")
    return value


def frozen_inputs(radii):
    manifest = json.loads((RELEASE/"manifest.json").read_bytes())
    dataset = RELEASE/"localities.csv"
    require(sha(dataset.read_bytes()) == DATA_SHA == manifest["sha256"]["localities.csv"])
    instances, inputs = {}, {}
    for radius in sorted(radii):
        inst = load_israel_instance(csv_path=dataset, coverage_radius_km=radius)
        ids = [loc.locality_id for loc in inst.localities]
        ordered = sha(("\n".join(ids)+"\n").encode())
        graph = sha("".join(ids[i]+":"+",".join(ids[j] for j in sorted(cells))+"\n"
                            for i, cells in enumerate(inst.coverage_sets)).encode())
        require(ordered == manifest["ordered_ids_sha256"] and not inst.existing_facilities
                and graph == manifest["coverage_graph_sha256_by_km"][f"{radius:g}"]
                and inst.total_population == 10_963_973 and len(ids) == 1219, "Changed frozen graph")
        inputs[f"{radius:g}"] = dict(ordered_ids_sha256=ordered, graph_sha256=graph,
                                     sites_sha256=digest([asdict(x) for x in inst.localities]),
                                     weights_sha256=digest(inst.weights.tolist()),
                                     advice_sha256=digest([asdict(x) for x in inst.advice_items]))
        instances[radius] = inst
    files = sorted((ROOT/"src").rglob("*.py")) + [ROOT/"scripts/run_experiments.py"]
    code = {str(f.relative_to(ROOT)): sha(f.read_bytes()) for f in files}
    return instances, dict(
        schema=4, dataset=RELEASE.name, dataset_sha256=DATA_SHA, graphs=inputs,
        advice_file_sha256=sha(DEFAULT_ADVICE.read_bytes()), implementation=code,
        prompt_version=PROMPT_VERSION, prompt_sha256=code["src/solvers/leg.py"],
        policy=dict(greenfield=True, min_one=False, elderly_total=3, periphery=2,
                    max_transfers=2, protected="ceil", beta1_heuristic=False),
        solver=dict(name="SciPy HiGHS", seconds=30, mip_rel_gap=0),
        timing="wall solve including client setup and evidence, excluding validation v1",
        environment=dict(python=platform.python_version(), platform=platform.platform(),
                         packages={p: version(p) for p in ("numpy", "scipy", "pandas", "google-genai")}),
    )


def safe_path(path):
    path = Path(path).resolve()
    for protected in ("results", "docs", "data", ".git"):
        require(not path.is_relative_to(ROOT/protected), "Protected historical or project path")
    return path


def new_directory(root, mode):
    parent = safe_path(safe_path(root)/mode)
    folder = parent / uuid.uuid4().hex
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    return folder


def _sync_directory(folder):
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def create(path, data):
    with path.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    _sync_directory(path.parent)


def initialize(root, manifest):
    folder = new_directory(root, manifest["config"]["mode"])
    create(folder/"manifest.json", canonical(dict(manifest, run_id=folder.name)))
    create(folder/"journal.jsonl", b"")
    (folder/"claims").mkdir()
    (folder/"receipts").mkdir()
    _sync_directory(folder)
    return folder


def read_manifest(folder):
    path = safe_path(folder)/"manifest.json"
    require(path.is_file() and not path.is_symlink(), "Missing manifest")
    data = decode(path.read_bytes())
    require(isinstance(data, dict) and data.get("run_id") == Path(folder).name
            and isinstance(data.get("config"), dict), "Manifest identity mismatch")
    return data


def _line(event, previous):
    signature = digest([previous, event])
    return canonical({"event": event, "sha256": signature}) + b"\n", signature


def encode_events(events):
    previous = ""
    data = bytearray()
    for event in events:
        line, previous = _line(event, previous)
        data.extend(line)
    return bytes(data)


class Journal:
    """Durable claim before dispatch. An unfinished claim cannot silently run twice."""
    def __init__(self, folder, handle):
        self.folder = folder
        self.handle = handle
        self.lock = threading.Lock()
        self.previous = ""
        self.events = {}
        for line in handle:
            require(line.endswith(b"\n"), "Truncated checkpoint tail")
            record = decode(line[:-1])
            require(isinstance(record, dict) and isinstance(record.get("event"), dict))
            event = record["event"]
            encoded, self.previous = _line(event, self.previous)
            require(encoded == line, "Journal checksum mismatch")
            key = event.get("execution_id")
            require(isinstance(key, str))
            self.events.setdefault(key, []).append(event)
        claims = folder/"claims"
        require(claims.is_dir() and not claims.is_symlink())
        require({p.name for p in claims.iterdir()} == set(self.events),
                "Missing journal entry for an uncertain execution")
        receipts = folder/"receipts"
        require(receipts.is_dir() and not receipts.is_symlink())
        require({p.name for p in receipts.iterdir()} == set(self.events),
                "Missing receipt for interrupted or uncertain execution")
        for key, events in self.events.items():
            require(len(key) == 64 and all(c in "0123456789abcdef" for c in key))
            require((claims/key).read_bytes() == canonical(events[0]), "Claim mismatch")
            require(events[-1].get("kind") == "finish", "Interrupted or uncertain execution")
            receipt = receipts/key
            require(not receipt.is_symlink() and receipt.read_bytes() == canonical(digest(events)),
                    "Changed execution receipt")

    def add(self, key, kind, **fields):
        event = dict(fields, kind=kind, execution_id=key, timestamp=now())
        with self.lock:
            if kind == "start":
                create(self.folder/"claims"/key, canonical(event))
            line, self.previous = _line(event, self.previous)
            self.handle.write(line)
            self.handle.flush()
            os.fsync(self.handle.fileno())
            self.events.setdefault(key, []).append(event)
            if kind == "finish":
                create(self.folder/"receipts"/key, canonical(digest(self.events[key])))


@contextmanager
def journal(folder, readonly):
    path = safe_path(folder)/"journal.jsonl"
    require(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1, "Unsafe journal")
    with path.open("rb" if readonly else "r+b") as handle:
        fcntl.flock(handle, (fcntl.LOCK_SH if readonly else fcntl.LOCK_EX) | fcntl.LOCK_NB)
        yield Journal(folder, handle)
