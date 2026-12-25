"""S5A live dispatch control. The caller holds the S4 exclusive run lock."""
from __future__ import annotations

import threading

from src import run_store as store
from src.run_store import require
from src.solvers.llm_client import ProposalError


def baseline_problem(tasks, done):
    """Gate the whole schedule, including every other radius and budget."""
    problems = {(task.radius, task.budget) for task in tasks if task.leg}
    for radius, budget in sorted(problems):
        group = {t.method: done.get(t) for t in tasks
                 if not t.leg and (t.radius, t.budget) == (radius, budget)}
        if set(group) != {"Exact-ILP", "Equity-ILP", "Greedy"} or any(
            r is None or r.validation_passed is not True for r in group.values()
        ):
            return f"Missing or failed baseline at R={radius:g}, b={budget}"
        exact = group["Exact-ILP"]
        if (exact.optimum is None or exact.reference_problem_id is None
                or any(r.optimum != exact.coverage or r.reference_problem_id != exact.reference_problem_id
                       for r in group.values())
                or any(group[m].solver.state != "certified_optimal" for m in ("Exact-ILP", "Equity-ILP"))
                or group["Greedy"].guarantee_status not in ("passed", "zero_optimum")):
            return f"Uncertified baseline at R={radius:g}, b={budget}"
    return None


class DispatchGate:
    """Reserve before each attempt, including retries. A reservation is never refunded."""
    def __init__(self, log, config, tasks, done, fresh):
        self.log = log
        self.lock = threading.Lock()
        self.limit = config["dispatch_limit"]
        self.failure_limit = config["failure_limit"]
        self.failed = set()
        self.reserved = {}
        self.uncertain = False
        self.used = 0
        self.blocked = baseline_problem(tasks, done)
        self.directory = root = store.safe_path(store.AUTHORIZATIONS) / config["authorization_id"]
        binding = store.canonical(dict(folder=str(log.folder.resolve()),
            manifest_sha256=store.sha((log.folder/"manifest.json").read_bytes())))
        if fresh:
            root.parent.mkdir(parents=True, exist_ok=True)
            root.mkdir(mode=0o700, exist_ok=False)
            store.create(root/"binding", binding)
        require(root.is_dir() and not root.is_symlink() and (root/"binding").is_file()
                and (root/"binding").read_bytes() == binding, "Authorization is bound to another run")
        requests = set()
        for key, events in log.events.items():
            for event in events:
                if event["kind"] == "request":
                    requests.add(store.digest(event))
                elif event["kind"] == "response":
                    self._observe(key, event["outcome"])
            if events[0]["task"]["method"].startswith("LEG-") and events[-1]["state"] == "failed":
                self.failed.add(key)
        self.used = sum(e["kind"] == "request" for events in log.events.values() for e in events)
        expected = {f"{i}.request" for i in range(1, self.used+1)}
        require(self.used <= self.limit and {p.name for p in root.iterdir()} == expected | {"binding"}
                and len(requests) == self.used and requests == {
                    (root / filename).read_text() for filename in expected},
                "Uncertain or inconsistent authorization ledger")

    @property
    def pause_reason(self):
        with self.lock:
            return self._reason()

    def _reason(self):
        if self.blocked:
            return self.blocked
        if self.uncertain:
            return "Uncertain provider outcome, owner review required"
        if self.used >= self.limit:
            return "Dispatch allowance exhausted"
        if len(self.failed) >= self.failure_limit:
            return "Cumulative failed repetition threshold reached"
        return None

    def _observe(self, key, outcome):
        if outcome not in ("ok", "rate_limit"):
            self.failed.add(key)
        if outcome == "uncertain":
            self.uncertain = True

    def failed_run(self, key):
        with self.lock:
            self.failed.add(key)

    def consume(self, key, operation, prompt_sha256):
        """The SDK boundary requires a fresh, matching, one-use reservation."""
        with self.lock:
            if self.reserved.pop(key, None) != (operation, prompt_sha256):
                raise PermissionError("Missing or mismatched dispatch reservation")
            if self.uncertain or len(self.failed) >= self.failure_limit:
                raise PermissionError("Dispatch paused")

    def emit(self, key, kind, **fields):
        with self.lock:
            if kind == "request" and self._reason():
                raise ProposalError(self._reason())
            if kind == "response":
                self.reserved.pop(key, None)
                self._observe(key, fields["outcome"])
            # The request event and the exclusive allowance slot must both be
            # durable before returning control to the transport.
            try:
                self.log.add(key, kind, **fields)
                if kind == "request":
                    self.used += 1
                    event = self.log.events[key][-1]
                    store.create(self.directory / f"{self.used}.request", store.digest(event).encode())
                    self.reserved[key] = (fields["operation"], fields["prompt_sha256"])
            except BaseException:
                self.uncertain = True
                raise
