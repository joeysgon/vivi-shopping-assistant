"""Language and UI text routes. (The chat route is added in a later task.)"""

from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from shopping_agent import preferences, texts, ui_texts
from shopping_agent.research import ResearchError
from shopping_agent.web import chat
from shopping_agent.web.app import get_state
from shopping_agent.web.errors import error_response

router = APIRouter()


def _unsupported():
    message = texts.LANGUAGE_UNSUPPORTED.format(languages=", ".join(texts.LANGUAGES))
    return error_response(400, "unsupported_language", message, {"language": message})


def _language_state() -> dict:
    return {"language": texts.get_language(), "supported": list(texts.LANGUAGES)}


@router.get("/api/texts")
def get_texts(lang: str | None = None):
    lang = lang or texts.get_language()
    if lang not in texts.LANGUAGES:
        return _unsupported()
    return ui_texts.get_ui_texts(lang)


@router.get("/api/language")
def get_language():
    return _language_state()


class LanguageBody(BaseModel):
    language: str


@router.put("/api/language")
def put_language(body: LanguageBody, request: Request):
    if body.language not in texts.LANGUAGES:
        return _unsupported()
    texts.set_language(body.language)
    preferences.save_language(get_state(request).preferences_path, body.language)
    return _language_state()


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class ChatBody(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    history: list[ChatMessage] = Field(default_factory=list, max_length=20)
    item_id: str | None = None


def _chat_agent(request: Request, state):
    """The injected fake, the factory's agent, or one real agent built once."""
    app = request.app
    agent = getattr(app.state, "chat_agent", None)
    if agent is None:
        agent = (state.chat_agent_factory or (lambda: chat.build_chat_agent(state.settings)))()
        app.state.chat_agent = agent
    return agent


@router.post("/api/chat")
def post_chat(body: ChatBody, request: Request):
    """Answer a question from the saved data. Never starts research."""
    state = get_state(request)
    items = state.wishlist.load()
    focus = None
    if body.item_id is not None:
        focus = next((i for i in items if i.id == body.item_id), None)
        if focus is None:
            return error_response(404, "not_found", f"No wishlist item with id {body.item_id!r}.")
    history = [m.model_dump() for m in body.history]
    try:
        answer = chat.answer_question(
            body.question, history, body.item_id, _chat_agent(request, state),
            items, state.reports.all(), state.purchases.all(),
        )
    except ResearchError as exc:
        return error_response(502, "model_unavailable", str(exc))
    except Exception as exc:  # noqa: BLE001 - building the agent can fail too
        from shopping_agent.research import _access_error

        converted = _access_error(exc) or ResearchError(f"{type(exc).__name__}: {exc}")
        return error_response(502, "model_unavailable", str(converted))
    suggested = next((i for i in items if i.id == answer.suggest_research_item_id), None)
    return {
        "answer": answer.answer,
        "suggest_research_item_id": suggested.id if suggested else None,
        "suggest_research_item_name": suggested.name if suggested else None,
    }
