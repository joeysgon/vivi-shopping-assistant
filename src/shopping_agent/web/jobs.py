"""The background research job: one research at a time, in one worker thread."""

import threading
import time
from dataclasses import asdict, dataclass, field

from shopping_agent import texts
from shopping_agent.report_store import SavedReport, now_string
from shopping_agent.research import ResearchError, build_agent, research_item
from shopping_agent.tools import research_budget

# Extra seconds past the time limit before status() gives up on a job
# (same margin as the terminal chat).
TIMEOUT_MARGIN_SECONDS = 60


class JobBusy(Exception):
    """A research job is already running."""

    def __init__(self, item_name: str = "", item_id: str = ""):
        self.item_name = item_name
        self.item_id = item_id
        super().__init__(item_name)


@dataclass
class JobStatus:
    """What the page needs to know about the job."""

    state: str = "idle"  # idle | running | done | failed
    item_id: str | None = None
    item_name: str | None = None
    progress_lines: list[str] = field(default_factory=list)
    started_at: str | None = None
    finished_at: str | None = None
    error: str | None = None
    elapsed_seconds: float = 0.0
    cut_short: bool = False
    problems: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


class ResearchJobs:
    """Runs one research job at a time and keeps its status."""

    def __init__(self, settings, reports_store, agent_factory=None, research_fn=None,
                 margin_seconds: float = TIMEOUT_MARGIN_SECONDS, clock=time.monotonic):
        self.settings = settings
        self.reports = reports_store
        self.agent_factory = agent_factory
        self.research_fn = research_fn
        self.margin_seconds = margin_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._status = JobStatus()
        self._generation = 0  # bumped when a job ends, so a late thread is ignored
        self._began = 0.0
        self._thread: threading.Thread | None = None
        self._agent = None

    # ---- public API -------------------------------------------------

    def start(self, item) -> JobStatus:
        """Start researching `item`. Raises JobBusy if a job is running."""
        with self._lock:
            self._expire_if_needed()
            if self._status.state == "running":
                raise JobBusy(self._status.item_name or "", self._status.item_id or "")
            self._generation += 1
            generation = self._generation
            language = texts.get_language()  # the language the report is written in
            self._began = self._clock()
            self._status = JobStatus(
                state="running", item_id=item.id, item_name=item.name,
                started_at=now_string(),
            )
            thread = threading.Thread(
                target=self._run, args=(item, generation, language), daemon=True,
            )
            self._thread = thread
            snapshot = self._copy()
        thread.start()
        return snapshot

    def status(self) -> JobStatus:
        """A copy of the current status."""
        with self._lock:
            self._expire_if_needed()
            if self._status.state == "running":
                self._status.elapsed_seconds = round(self._clock() - self._began, 1)
            return self._copy()

    def wait(self, timeout: float | None = None) -> None:
        """Wait for the worker thread to end (used by tests)."""
        thread = self._thread
        if thread is not None:
            thread.join(timeout)

    # ---- internals --------------------------------------------------

    def _copy(self) -> JobStatus:
        s = self._status
        return JobStatus(**{**asdict(s), "progress_lines": list(s.progress_lines),
                            "problems": list(s.problems)})

    def _expire_if_needed(self) -> None:
        """Caller holds the lock. Free the slot when the job ran too long."""
        if self._status.state != "running":
            return
        limit = self.settings.research_time_limit_seconds + self.margin_seconds
        elapsed = self._clock() - self._began
        if elapsed > limit:
            self._generation += 1  # a late result will be ignored
            self._status.state = "failed"
            self._status.error = texts.RESEARCH_TIMEOUT
            self._status.finished_at = now_string()
            self._status.elapsed_seconds = round(elapsed, 1)

    def _add_line(self, generation: int, line: str) -> None:
        with self._lock:
            if generation == self._generation:
                self._status.progress_lines.append(line)

    def _run(self, item, generation: int, language: str) -> None:
        budget = research_budget
        error = None
        saved = None
        problems: list[str] = []
        try:
            s = self.settings
            budget.configure(
                max_seconds=s.research_time_limit_seconds,
                max_page_reads=s.research_max_page_reads,
                max_searches=s.research_max_searches,
            )
            budget.on_progress = lambda kind, detail: self._add_line(
                generation, texts.progress_line(kind, detail))
            if self._agent is None:
                factory = self.agent_factory or (lambda: build_agent(self.settings))
                self._agent = factory()
            fn = self.research_fn or research_item
            result, problems = fn(item, self._agent)
            saved = SavedReport(
                item_id=item.id, created_at=now_string(), language=language,
                cut_short=budget.cut_short, result=result,
            )
        except ResearchError as exc:
            error = str(exc)
        except Exception as exc:
            error = texts.research_error(str(exc) or type(exc).__name__)

        with self._lock:
            if generation != self._generation:
                return  # timed out already: ignore the late result
            if saved is not None:
                try:
                    self.reports.save(saved)
                except Exception as exc:
                    saved = None
                    error = texts.research_error(str(exc) or type(exc).__name__)
            status = self._status
            status.elapsed_seconds = round(self._clock() - self._began, 1)
            status.finished_at = now_string()
            if saved is not None:
                status.state = "done"
                status.cut_short = saved.cut_short
                status.problems = list(problems)
            else:
                status.state = "failed"
                status.error = error
            self._generation += 1
