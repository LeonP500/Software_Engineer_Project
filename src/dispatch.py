"""Live dispatch control. The caller holds the exclusive run lock and uses one worker."""
from __future__ import annotations

import os
import threading
from datetime import datetime
from zoneinfo import ZoneInfo

from src import run_store as store
from src.experiment_protocol import RETRYABLE, nominal_requests
from src.run_store import require
from src.solvers.llm_client import ProposalError

QUOTA_ZONE = ZoneInfo("America/Los_Angeles")  # The provider resets daily quotas at midnight there.
REVIEW = {"auth", "uncertain"}


def quota_day(timestamp):
    if isinstance(timestamp, str):
        timestamp = datetime.fromisoformat(timestamp)
    return timestamp.astimezone(QUOTA_ZONE).date()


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
    """Reserve before each attempt, including retries. A reservation is never refunded.

    Stops have four lifetimes. A daily stop ends with the quota day. A connection stop
    ends with the session. A review stop needs a logged acknowledgement. A rejected
    request or an exhausted limit ends the run.
    """
    def __init__(self, log, config, tasks, done, fresh, *, acknowledge=None, recovered=False):
        self.log = log
        self.lock = threading.Lock()
        self.config = config
        self.limit = config["dispatch_limit"]
        self.failure_limit = config["failure_limit"]
        self.failed = set()
        self.reserved = {}
        self.uncertain = False
        self.disconnected = False
        self.rejected = False
        self.review = {}
        self.quota_stop = None
        self.used = 0
        self.by_day = {}
        self.blocked = baseline_problem(tasks, done)
        self.directory = root = store.safe_path(store.AUTHORIZATIONS) / config["authorization_id"]
        binding = store.canonical(dict(folder=str(log.folder.resolve()),
            manifest_sha256=store.sha((log.folder/"manifest.json").read_bytes())))
        started = any(e["kind"] == "request" for events in log.events.values() for e in events)
        if fresh or (not root.exists() and not started):
            # A run stopped before its first request may still claim its unused authorization.
            root.parent.mkdir(parents=True, exist_ok=True)
            root.mkdir(mode=0o700, exist_ok=False)
            store.create(root/"binding", binding)
        require(root.is_dir() and not root.is_symlink() and (root/"binding").is_file()
                and (root/"binding").read_bytes() == binding, "Authorization is bound to another run")
        requests, latest = [], None
        for key, events in log.events.items():
            for event in events:
                if event["kind"] == "request":
                    requests.append((event["timestamp"], store.digest(event)))
                    day = quota_day(event["timestamp"])
                    self.by_day[day] = self.by_day.get(day, 0) + 1
                elif event["kind"] == "response":
                    self._observe(key, event)
                if event["kind"] in ("request", "response"):
                    latest = max(latest or event["timestamp"], event["timestamp"], key=datetime.fromisoformat)
            if events[0]["task"]["method"].startswith("LEG-") and events[-1]["state"] == "failed":
                self.failed_run(key, events[-1]["failure"])
        self.disconnected = False
        self.used = len(requests)
        if recovered and self.used and not (root/f"{self.used}.request").exists():
            # Interrupted between the journal line and its slot. Count it as used.
            last = max(requests, key=lambda r: datetime.fromisoformat(r[0]))
            store.create(root/f"{self.used}.request", last[1].encode())
        expected = {f"{i}.request" for i in range(1, self.used+1)}
        digests = {digest for _, digest in requests}
        require(self.used <= self.limit and {p.name for p in root.iterdir()} == expected | {"binding"}
                and len(digests) == self.used and digests == {
                    (root / filename).read_text() for filename in expected},
                "Uncertain or inconsistent authorization ledger")
        self._acknowledge(acknowledge)
        # Pacing continues across sessions from the last recorded provider activity.
        self.last = None
        if latest:
            elapsed = (store.clock() - datetime.fromisoformat(latest)).total_seconds()
            self.last = store.ticks() - max(0., elapsed)

    def _acknowledge(self, reason):
        """Clear review stops only through a durable, owner-supplied record."""
        folder = self.log.folder/"acknowledgements"
        if reason is not None:
            secret = os.environ.get("GEMINI_API_KEY", "").strip()
            require(isinstance(reason, str) and 0 < len(reason.strip()) <= 200
                    and not (secret and secret in reason), "Give a short acknowledgement without private values")
            require(any(not (folder/key).exists() for key in self.review), "No provider stop is waiting for acknowledgement")
            folder.mkdir(exist_ok=True)
            for key, outcome in self.review.items():
                if not (folder/key).exists():
                    store.create(folder/key, store.canonical(dict(
                        execution_id=key, outcome=outcome, reason=reason.strip(), timestamp=store.now())))
        self.acknowledged = {}
        if folder.exists():
            for path in folder.iterdir():
                record = store.decode(path.read_bytes())
                require(self.review.get(path.name) == record["outcome"] and record["execution_id"] == path.name,
                        "Acknowledgement without a matching stop")
                self.acknowledged[path.name] = record
        self.review = {k: v for k, v in self.review.items() if k not in self.acknowledged}

    @property
    def pause_reason(self):
        with self.lock:
            return self._reason()

    def _reason(self):
        if self.blocked:
            return self.blocked
        if self.rejected:
            return "Provider rejected the request settings, a new run is required"
        if self.uncertain:
            return "Uncertain evidence write, owner review required"
        if self.review:
            return f"Provider stop ({', '.join(sorted(set(self.review.values())))}), owner review required"
        if self.used >= self.limit:
            return "Dispatch allowance exhausted"
        if len(self.failed) >= self.failure_limit:
            return "Cumulative failed repetition threshold reached"
        if self.disconnected:
            return "Connection failed, resume when the network is available"
        if self.quota_stop == quota_day(store.clock()):
            return "Daily provider quota reached, resume after midnight Pacific time"
        return None

    def start_reason(self, task):
        """A repetition starts only when it fits the daily cap and, at worst, the allowance."""
        with self.lock:
            if reason := self._reason():
                return reason
            nominal = nominal_requests(task, self.config["iterations"])
            if self.by_day.get(quota_day(store.clock()), 0) + nominal > self.config["daily_limit"]:
                return "Daily request cap reached, resume after midnight Pacific time"
            if self.used + nominal*self.config["max_attempts"] > self.limit:
                return "Dispatch allowance cannot cover another repetition"
            return None

    def _observe(self, key, event):
        outcome = event["outcome"]
        if outcome in REVIEW:
            self.review[key] = outcome
        elif outcome == "invalid_request":
            self.rejected = True
        elif outcome == "connection":
            self.disconnected = True
        elif outcome == "daily_quota" or (outcome == "exhausted" and event["quota"] == "unspecified"):
            day = quota_day(event.get("timestamp") or store.clock())
            self.quota_stop = max(self.quota_stop or day, day)
        if outcome != "ok" and outcome not in RETRYABLE:
            self._count(key, outcome)

    def _count(self, key, kind):
        if kind != "daily_quota":  # A daily quota stop is not evidence of a faulty run.
            self.failed.add(key)

    def failed_run(self, key, kind):
        with self.lock:
            self._count(key, kind)

    def wait(self, backoff=0.):
        """Sleep for retry backoff and run-wide pacing. Return the time spent waiting."""
        start, waited = store.ticks(), backoff > 0
        if waited:
            store.pause(backoff)
        while self.last is not None and (
                gap := self.config["min_interval_sec"] - (store.ticks() - self.last)) > 0:
            store.pause(gap)
            waited = True
        return max(0., store.ticks() - start) if waited else 0.

    def consume(self, key, operation, prompt_sha256):
        """The SDK boundary requires a fresh, matching, one-use reservation."""
        with self.lock:
            if self.reserved.pop(key, None) != (operation, prompt_sha256):
                raise PermissionError("Missing or mismatched dispatch reservation")
            if self.uncertain or self.review or self.rejected or len(self.failed) >= self.failure_limit:
                raise PermissionError("Dispatch paused")
            self.last = store.ticks()

    def emit(self, key, kind, **fields):
        with self.lock:
            if kind == "request" and self._reason():
                raise ProposalError(self._reason())
            if kind == "response":
                # Count from the end of a request, so transport delay cannot shorten the gap.
                self.last = store.ticks()
                self.reserved.pop(key, None)
                self._observe(key, fields)
            # The request event and the exclusive allowance slot must both be
            # durable before returning control to the transport.
            try:
                self.log.add(key, kind, **fields)
                if kind == "request":
                    self.used += 1
                    event = self.log.events[key][-1]
                    day = quota_day(event["timestamp"])
                    self.by_day[day] = self.by_day.get(day, 0) + 1
                    store.create(self.directory / f"{self.used}.request", store.digest(event).encode())
                    self.reserved[key] = (fields["operation"], fields["prompt_sha256"])
            except BaseException:
                self.uncertain = True
                raise
