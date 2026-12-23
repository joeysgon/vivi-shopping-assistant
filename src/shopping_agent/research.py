"""The research agent: builds the Strands agent and gets a typed result from it.

The agent uses Claude on Amazon Bedrock. This file never reads AWS keys;
boto3 finds the credentials on its own (for example from AWS_PROFILE).
"""

from botocore.exceptions import ClientError, NoCredentialsError
from strands import Agent
from strands.models import BedrockModel

from shopping_agent import texts, verify
from shopping_agent.config import Settings
from shopping_agent.models import ResearchResult, WishlistItem
from shopping_agent.report import validate_report
from shopping_agent.tools import TOOLS, PageLog, ResearchBudget, page_log, research_budget

SYSTEM_PROMPT = """\
You are a careful shopping research assistant for a buyer in Norway.
You get one wishlist item: a name, a product link, a budget in NOK, requirements, \
priority and timeline. Your job is to compare the original product with alternatives.

How to work:
1. Read the product link first with read_page and note the product's specifications.
2. Search Norwegian stores first: Elkjøp, Power, Komplett, NetOnNet, IKEA, JYSK and \
   specialist shops. Use Prisjakt, PriceRunner and other comparison sites ONLY to find \
   which stores sell the product. Then open the store's own product page with \
   read_page and take the price from that page.
3. Return the original product plus at least 3 alternatives that are sold in Norway.
4. Never include an alternative that fails an essential requirement of the item.
5. Use at most about 15 page reads. Finish early when you have enough information.

Honesty rules:
- Never invent a price, stock status, discount, specification or link. Use only \
what you actually read on a page.
- If you found no price in NOK, set price to null.
- store_link must be the store's own product page that you opened with read_page, \
never a comparison site or a search engine.
- Leave price_checked_at and price_confirmed empty. The program fills them in.

For each alternative, explain in why_consider why it is worth considering, and set \
better_value to say whether it is better value than the original.

If fewer than 3 suitable alternatives exist, say so in shortfall_note.

Finish with a recommendation of at most 5 sentences. Choose exactly one option and \
give its position in the options list as recommended_index (the original is first, \
index 0). Prefer an option that fits the budget. If no option fits the budget, say \
that nothing fits the budget and choose the cheapest option.

Write pros, cons, notes, why_consider and the recommendation in the language asked \
for in the user message; keep product and store names unchanged.
"""


def build_agent(settings: Settings, tools: list | None = None) -> Agent:
    """Build the Strands agent.

    `tools` defaults to the tools in tools.py. Pass a different list to add or
    replace tools later. Creating the agent does not call AWS.
    """
    model = BedrockModel(model_id=settings.model_id, region_name=settings.aws_region)
    return Agent(
        model=model,
        system_prompt=SYSTEM_PROMPT,
        tools=list(TOOLS if tools is None else tools),
        callback_handler=None,  # do not print the agent's output while it works
    )


def run_structured(agent: Agent, prompt: str) -> ResearchResult:
    """Run the agent and return its answer as a ResearchResult.

    Checked against strands-agents 1.70.0: the call is
    `agent(prompt, structured_output_model=ResearchResult)` and the parsed
    model is in `result.structured_output`. The older
    `agent.structured_output(Model, prompt)` is deprecated in this version.
    """
    result = agent(prompt, structured_output_model=ResearchResult)
    output = result.structured_output
    if not isinstance(output, ResearchResult):
        raise ValueError("The agent did not return a structured research result.")
    return output


class ResearchError(Exception):
    """Research failed. The message is safe to show to the user."""


def build_prompt(item: WishlistItem) -> str:
    """Turn a wishlist item into the text we send to the agent."""
    return (
        "Research this wishlist item.\n"
        f"Name: {item.name}\n"
        f"Link: {item.link}\n"
        f"Budget: {item.budget:g} NOK\n"
        f"Requirements: {item.requirements or '(none)'}\n"
        f"Priority: {item.priority}\n"
        f"Timeline: {item.timeline}\n"
        f"{texts.LANGUAGE_INSTRUCTION}\n"
    )


# Words in error codes/messages that point to AWS credential or access problems.
_ACCESS_CODES = (
    "AccessDeniedException",
    "UnrecognizedClientException",
    "ExpiredToken",
    "ExpiredTokenException",
    "InvalidSignatureException",
    "InvalidClientTokenId",
    "UnauthorizedException",
)
_ACCESS_WORDS = ("verification", "being verified", "credentials", "not authorized", "access denied", "use case")


def _short(text: str, limit: int = 200) -> str:
    """First line of a message, cut short, so no long dumps are shown."""
    first = (text or "").strip().splitlines()[0] if (text or "").strip() else ""
    return first[:limit]


def _access_error(exc: Exception) -> ResearchError | None:
    """If exc is a Bedrock credential/access problem, return a ResearchError."""
    if isinstance(exc, NoCredentialsError):
        reason = "no AWS credentials found"
    elif isinstance(exc, ClientError):
        error = exc.response.get("Error", {})
        code = str(error.get("Code", ""))
        message = str(error.get("Message", ""))
        if code in _ACCESS_CODES or any(w in message.lower() for w in _ACCESS_WORDS):
            reason = _short(f"{code}: {message}")
        else:
            return None
    else:
        message = str(exc)
        if not any(w in message.lower() for w in _ACCESS_WORDS):
            return None
        reason = _short(message)
    return ResearchError(f"{texts.BEDROCK_ACCESS_ERROR}\nReason: {reason}")


def _run(agent: Agent, prompt: str) -> ResearchResult:
    """run_structured, with errors turned into ResearchError."""
    try:
        return run_structured(agent, prompt)
    except ResearchError:
        raise
    except Exception as exc:  # noqa: BLE001 - we convert every failure
        access = _access_error(exc)
        if access is not None:
            raise access from exc
        reason = _short(str(exc)) or type(exc).__name__
        raise ResearchError(f"{type(exc).__name__}: {reason}") from exc


def _all_problems(result: ResearchResult, item: WishlistItem, log: PageLog) -> list[str]:
    """Program checks (links, prices) plus report checks, in one list."""
    # check_options also fills price_checked_at and price_confirmed.
    problems = verify.check_options(result, log)
    return problems + validate_report(result, item.budget)


def research_item(
    item: WishlistItem,
    agent: Agent,
    log: PageLog | None = None,
    budget: ResearchBudget | None = None,
) -> tuple[ResearchResult, list[str]]:
    """Research one item. Returns (result, remaining problems).

    If the report has problems, the agent gets ONE more try with the problems
    listed. An empty problems list means the report is OK.
    `log` is the record of pages read; tests can pass their own.
    `budget` limits time and tool calls. It is started once here, so the
    retry shares the same counters and clock. The caller can read
    budget.cut_short afterwards.
    """
    log = log or page_log
    budget = budget or research_budget
    budget.start()  # reset counters and start the clock (once per research)
    log.clear()  # forget pages from an earlier research
    prompt = build_prompt(item)
    result = _run(agent, prompt)
    problems = _all_problems(result, item, log)
    if problems:
        follow_up = (
            prompt
            + "\nYour previous answer had these problems. Please fix them and "
            "answer again:\n"
            + "\n".join(f"- {p}" for p in problems)
        )
        result = _run(agent, follow_up)
        problems = _all_problems(result, item, log)
    return result, problems