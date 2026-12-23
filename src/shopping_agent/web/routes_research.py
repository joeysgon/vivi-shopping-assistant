"""Routes: start a research job and read its status."""

from fastapi import APIRouter, Request

from shopping_agent import texts, ui_texts
from shopping_agent.web.app import get_state
from shopping_agent.web.errors import error_response
from shopping_agent.web.jobs import JobBusy, ResearchJobs
from shopping_agent.wishlist_store import ItemNotFoundError

router = APIRouter()


def get_jobs(request: Request) -> ResearchJobs:
    """The ResearchJobs of this app, created on first use (tests may replace it)."""
    app = request.app
    jobs = getattr(app.state, "jobs", None)
    if jobs is None:
        state = get_state(request)
        jobs = ResearchJobs(state.settings, state.reports)
        app.state.jobs = jobs
    return jobs


@router.post("/api/wishlist/{item_id}/research", status_code=202)
def start_research(item_id: str, request: Request):
    state = get_state(request)
    try:
        item = state.wishlist.get_by_id(item_id)
    except ItemNotFoundError:
        message = ui_texts.get_ui_texts(texts.get_language())["item_not_found"]
        return error_response(404, "not_found", message)
    try:
        status = get_jobs(request).start(item)
    except JobBusy as busy:
        message = texts.RESEARCH_BUSY.format(name=busy.item_name)
        return error_response(409, "research_busy", message)
    return status.to_dict()


@router.get("/api/research/status")
def research_status(request: Request):
    return get_jobs(request).status().to_dict()
