"""The chat agent: answers questions from the saved data only. It has no tools."""

from pydantic import BaseModel
from strands import Agent
from strands.models import BedrockModel

from shopping_agent import texts
from shopping_agent.config import Settings
from shopping_agent.report import budget_fit, effective_price
from shopping_agent.research import ResearchError, _access_error, _short
from shopping_agent.verdict import compute_verdict, visible_options

MAX_CONTEXT_CHARS = 12000
MAX_HISTORY = 10
_FIELD_LIMIT = 200

CHAT_SYSTEM_PROMPT = """\
You are a shopping assistant that answers questions about the user's wishlist.
The user message contains the saved data: wishlist items, their saved research \
reports and recorded purchases. Rules:
- Answer ONLY from that saved data. If the data does not show the answer, say you \
do not know.
- Never invent prices, links, stock or other facts. Only prices marked as confirmed \
are real; say "price not confirmed" otherwise.
- Never promise or predict future prices.
- You cannot buy or order anything and you cannot browse the web. Never claim you did.
- Keep answers short and plain.
- Answer in the language asked for in the user message; keep product and store names.
- Set suggest_research_item_id to an item's id ONLY when the user asks for fresh \
research or updated prices of an item that exists in the data. Otherwise leave it \
empty. You never start research yourself.
"""


class ChatAnswer(BaseModel):
    """The structured chat answer."""

    answer: str
    suggest_research_item_id: str | None = None


def _cut(text, limit: int = _FIELD_LIMIT) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _clean_link(link: str) -> str:
    """Links are fine, but drop query strings and fragments (they may hold tokens)."""
    return _cut(str(link or "").split("?", 1)[0].split("#", 1)[0])


def _item_block(item, report, focus: bool) -> str:
    info = compute_verdict(report, item.budget)
    head = f"{'FOCUS ' if focus else ''}ITEM id={item.id} | {_cut(item.name, 100)} | status={item.status}"
    lines = [
        head,
        f"  budget: {item.budget:g} NOK | priority: {item.priority} | timeline: {item.timeline}",
    ]
    if item.requirements:
        lines.append(f"  requirements: {_cut(item.requirements)}")
    best = f"{info.best_price:g} NOK" if info.best_price is not None else "none confirmed"
    lines.append(f"  verdict: {info.verdict} | best confirmed price: {best}")
    if report is None:
        lines.append("  no saved report")
        return "\n".join(lines)
    result = report.result
    lines.append(f"  report date: {report.created_at}")
    for i, option in visible_options(report):  # hidden options are left out
        price = effective_price(option)
        if price is None:
            price_text = "price not confirmed"
            fit = "unknown"
        else:
            price_text = f"{price:g} NOK (confirmed)"
            fit = budget_fit(price, item.budget)
        kind = "original" if option.is_original else "alternative"
        mark = " [recommended]" if i == result.recommended_index else ""
        lines.append(
            f"  - {_cut(option.name, 100)} ({kind}){mark} | store: {_cut(option.store_name, 60)} | "
            f"{price_text} | fits budget: {fit} | link: {_clean_link(option.store_link)}"
        )
        if option.pros:
            lines.append(f"      pros: {_cut('; '.join(option.pros), 160)}")
        if option.cons:
            lines.append(f"      cons: {_cut('; '.join(option.cons), 160)}")
    # The recommendation text may name a hidden option, so leave it out then.
    if result.recommended_index not in report.hidden_options:
        lines.append(f"  recommendation: {_cut(result.recommendation, 400)}")
    return "\n".join(lines)


def build_context(items, reports: dict, purchases, focus_item_id: str | None = None) -> str:
    """Compact plain text of the saved data, bounded to about 12000 characters."""
    ordered = sorted(items, key=lambda i: i.id != focus_item_id) if focus_item_id else list(items)
    blocks = ["WISHLIST:"] if ordered else ["WISHLIST: (empty)"]
    for item in ordered:
        blocks.append(_item_block(item, reports.get(item.id), item.id == focus_item_id))
    purchase_lines = [
        f"- {_cut(p.product_name, 100)} | store: {_cut(p.store_name, 60)} | "
        f"date: {p.purchased_on} | price: {p.price:g} {p.currency}"
        for p in purchases
    ]
    tail = "PURCHASES:\n" + "\n".join(purchase_lines) if purchase_lines else "PURCHASES: (none)"
    text = "\n".join(blocks)
    tail = tail[:3000]
    room = max(MAX_CONTEXT_CHARS - len(tail) - 40, 0)
    if len(text) > room:
        text = text[:room] + "\n(data cut: too long)"
    return f"{text}\n\n{tail}"


def build_chat_agent(settings: Settings) -> Agent:
    """Strands agent with no tools. Creating it does not call AWS."""
    model = BedrockModel(model_id=settings.model_id, region_name=settings.aws_region)
    return Agent(
        model=model,
        system_prompt=CHAT_SYSTEM_PROMPT,
        tools=[],
        callback_handler=None,
    )


def build_prompt(question: str, history, focus_item_id, items, reports, purchases) -> str:
    context = build_context(items, reports, purchases, focus_item_id)
    lines = []
    for message in list(history)[-MAX_HISTORY:]:
        role, content = (message.get("role"), message.get("content")) if isinstance(
            message, dict) else (message.role, message.content)
        lines.append(f"{'User' if role == 'user' else 'Assistant'}: {_cut(content, 1000)}")
    conversation = "\n".join(lines) if lines else "(none)"
    return (
        f"SAVED DATA\n{context}\n\n"
        f"CONVERSATION SO FAR\n{conversation}\n\n"
        f"QUESTION\n{question}\n\n"
        f"{texts.LANGUAGE_INSTRUCTION}\n"
    )


def answer_question(question, history, focus_item_id, agent, items, reports, purchases) -> ChatAnswer:
    """Ask the agent. Access problems become ResearchError with the helpful text."""
    prompt = build_prompt(question, history, focus_item_id, items, reports, purchases)
    try:
        result = agent(prompt, structured_output_model=ChatAnswer)
        output = result.structured_output
        if not isinstance(output, ChatAnswer):
            raise ValueError("The agent did not return a structured chat answer.")
    except Exception as exc:  # noqa: BLE001 - every failure is converted
        access = _access_error(exc)
        if access is not None:
            raise access from exc
        reason = _short(str(exc)) or type(exc).__name__
        raise ResearchError(f"{type(exc).__name__}: {reason}") from exc
    return output
