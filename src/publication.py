"""Evidence labels and rejection of incompatible inputs to legacy live-only templates."""
import json
import re

import pandas as pd


LABELS = {"simulation": "Offline simulation", "scripted": "Scripted test", "live": "Live Gemini"}


def backend_mode(backends):
    names = set(backends) - {"deterministic"}
    if len(names) != 1:
        raise ValueError("Mixed or missing LEG evidence")
    name = next(iter(names))
    if name == "simulated_offline":
        return "simulation"
    if name == "scripted_offline":
        return "scripted"
    if isinstance(name, str) and re.fullmatch(r"gemini:gemini-[a-zA-Z0-9.\-]+", name):
        return "live"
    raise ValueError("Unknown backend evidence")


def frame_label(frame):
    mode = backend_mode(frame["llm_backend"])
    if "backend_mode" not in frame or set(frame["backend_mode"]) != {mode}:
        raise ValueError("Inconsistent backend evidence")
    return LABELS[mode]


def require_live_template(directory):
    """These historical templates contain fixed live claims, counts and speaker notes."""
    meta = json.loads((directory/"experiment_config.json").read_bytes())
    if (meta.get("backend_mode") != "live" or meta.get("publication_ready") is not True
            or meta.get("checkpoint_validation") != "complete"
            or meta.get("evidence_label") != LABELS["live"]):
        raise ValueError("The historical template requires verified live evidence")
    raw = pd.read_csv(directory/"experiment_runs_raw.csv")
    if frame_label(raw) != LABELS["live"] or set(raw.llm_backend) != {
        "deterministic", "gemini:" + str(meta.get("gemini_model"))
    }:
        raise ValueError("Inconsistent live evidence")
    if meta.get("dataset", {}).get("localities_count") != 1082:
        raise ValueError("The historical template cannot describe a different dataset")
