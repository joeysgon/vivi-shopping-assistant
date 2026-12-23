"""Saves the last research report for each wishlist item in data/reports.json."""

from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, ValidationError

from shopping_agent.jsonio import JsonFileError, read_json, write_json
from shopping_agent.models import ResearchResult


class ReportFileError(Exception):
    """The reports file is broken. The file is left as it was."""


class SavedReport(BaseModel):
    """One saved research report for one wishlist item."""

    item_id: str
    created_at: str  # "2026-12-20 21:19", local time
    language: str  # "en" or "no": the language the report was written in
    cut_short: bool  # True if the research stopped early because of limits
    result: ResearchResult
    # Indexes (into result.options) that the user hid. Old files have none.
    hidden_options: list[int] = []


def now_string() -> str:
    """Local time as "YYYY-MM-DD HH:MM"."""
    return datetime.now().strftime("%Y-%m-%d %H:%M")


class ReportStore:
    """Reads and writes the reports file. One report per item id."""

    def __init__(self, path: Path):
        self.path = Path(path)

    def _load(self) -> dict[str, SavedReport]:
        # A missing file means no reports yet.
        try:
            data = read_json(self.path, {"version": 1, "reports": {}})
        except JsonFileError as exc:
            raise ReportFileError(str(exc)) from exc
        if not isinstance(data, dict) or not isinstance(data.get("reports"), dict):
            raise ReportFileError(f"{self.path.name} has the wrong shape")
        try:
            return {k: SavedReport.model_validate(v) for k, v in data["reports"].items()}
        except ValidationError as exc:
            raise ReportFileError(f"{self.path.name} has a bad report: {exc}") from exc

    def _write(self, reports: dict[str, SavedReport]) -> None:
        write_json(
            self.path,
            {"version": 1, "reports": {k: r.model_dump(mode="json") for k, r in reports.items()}},
        )

    def get(self, item_id: str) -> SavedReport | None:
        return self._load().get(item_id)

    def save(self, report: SavedReport) -> None:
        """Save a report. It replaces the old report for the same item."""
        reports = self._load()
        reports[report.item_id] = report
        self._write(reports)

    def all(self) -> dict[str, SavedReport]:
        return self._load()

    def remove(self, item_id: str) -> None:
        reports = self._load()
        if item_id in reports:
            del reports[item_id]
            self._write(reports)
