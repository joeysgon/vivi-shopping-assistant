"""The terminal chat: reads what you type and runs the commands.

Commands: add, list, research <number>, language <en|no>, help, quit.
"""

import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError

from shopping_agent import preferences, texts, validation
from shopping_agent.config import load_settings
from shopping_agent.models import WishlistItem
from shopping_agent.report import render_report
from shopping_agent.research import ResearchError, build_agent, research_item
from shopping_agent.tools import research_budget
from shopping_agent.wishlist_store import WishlistFileError, WishlistStore

# Extra seconds the chat waits for the research after the time limit.
TIMEOUT_MARGIN_SECONDS = 60


def format_wishlist(items: list[WishlistItem]) -> str:
    """Return the wishlist as text, one numbered line per item."""
    if not items:
        return texts.EMPTY_WISHLIST
    lines = [
        texts.list_line(
            number, item.name, item.budget, item.currency, item.priority, item.timeline
        )
        for number, item in enumerate(items, start=1)
    ]
    return "\n".join(lines)


def _ask(prompt, check, error, input_fn, output_fn, default=None):
    """Ask until the answer passes `check`. Empty answer uses `default` if given."""
    while True:
        answer = input_fn(prompt)
        if default is not None and not answer.strip():
            return default
        try:
            return check(answer)
        except ValueError:
            output_fn(error)  # friendly message, then ask again


def _add_item(store, input_fn, output_fn):
    """The `add` command: ask for each field, then save the item."""
    name = _ask(texts.PROMPT_NAME, validation.validate_name, texts.ERR_NAME,
                input_fn, output_fn)
    link = _ask(texts.PROMPT_LINK, validation.validate_link, texts.ERR_LINK,
                input_fn, output_fn)
    budget = _ask(texts.PROMPT_BUDGET, validation.validate_budget, texts.ERR_BUDGET,
                  input_fn, output_fn)
    requirements = input_fn(texts.PROMPT_REQUIREMENTS).strip()  # may be empty
    priority = _ask(texts.PROMPT_PRIORITY, validation.validate_priority,
                    texts.ERR_PRIORITY, input_fn, output_fn, default="Medium")
    timeline = _ask(texts.PROMPT_TIMELINE, validation.validate_timeline,
                    texts.ERR_TIMELINE, input_fn, output_fn, default="no rush")

    store.add(
        name=name, link=link, budget=budget, requirements=requirements,
        priority=priority, timeline=timeline,
    )
    number = len(store.load())  # the new item is last in the list
    output_fn(texts.item_added(name, number))


def run_chat(store, settings=None, agent_factory=None,
             input_fn=input, output_fn=print, preferences_file=None):
    """Run the chat loop until the user types `quit` (or input ends).

    `settings` and `agent_factory` are used by the research command (task 9.3).
    `input_fn` and `output_fn` can be replaced in tests.
    """
    output_fn(texts.WELCOME)

    # Each command is a small function. To add a command, add it here.
    def do_add(_args):
        _add_item(store, input_fn, output_fn)

    def do_list(_args):
        output_fn(format_wishlist(store.load()))

    def do_help(_args):
        output_fn(texts.HELP)

    agent = None  # built lazily, so the chat starts without AWS

    def do_research(args):
        """`research <number>`: research one item. Never ends the chat (Req 4.8, 7.5)."""
        nonlocal agent
        if not args:
            output_fn(texts.RESEARCH_USAGE)
            return
        try:
            number = int(args.split()[0])
        except ValueError:
            output_fn(texts.RESEARCH_USAGE)
            return
        items = store.load()
        if not 1 <= number <= len(items):
            output_fn(texts.RESEARCH_BAD_NUMBER)
            return
        item = items[number - 1]
        output_fn(texts.RESEARCHING)

        # The tools share one budget object (tools.research_budget), so we set
        # the limits and the progress callback on that same object.
        budget = research_budget
        if settings is not None:
            budget.configure(
                max_seconds=settings.research_time_limit_seconds,
                max_page_reads=settings.research_max_page_reads,
                max_searches=settings.research_max_searches,
            )
        else:
            budget.configure(max_seconds=360, max_page_reads=20, max_searches=25)
        budget.on_progress = lambda kind, detail: output_fn(
            "  " + texts.progress_line(kind, detail)
        )

        began = time.monotonic()

        def elapsed_line():
            return texts.RESEARCH_DONE_IN.format(seconds=round(time.monotonic() - began))

        # The research runs in a worker thread so we can stop waiting for it.
        executor = ThreadPoolExecutor(max_workers=1)
        try:
            if agent is None:
                factory = agent_factory or (lambda: build_agent(settings))
                agent = factory()
            future = executor.submit(research_item, item, agent)
            result, problems = future.result(timeout=budget.max_seconds + TIMEOUT_MARGIN_SECONDS)
            output_fn(render_report(result, item, cut_short=budget.cut_short))
            if problems:
                output_fn(texts.VALIDATION_WARNING)
                for problem in problems:
                    output_fn(f"  - {problem}")
            output_fn(elapsed_line())
        except FutureTimeoutError:
            output_fn(texts.RESEARCH_TIMEOUT)  # do not wait for the thread
        except ResearchError as exc:
            output_fn(str(exc))
            output_fn(elapsed_line())
        except Exception as exc:  # any failure: report it and stay in the chat
            output_fn(texts.research_error(str(exc) or type(exc).__name__))
            output_fn(elapsed_line())
        finally:
            executor.shutdown(wait=False)

    def do_language(args):
        """`language <code>`: switch between English (en) and Norwegian (no)."""
        code = args.split()[0].lower() if args else ""
        if not code:
            output_fn(texts.LANGUAGE_USAGE)
            return
        if code not in texts.LANGUAGES:
            output_fn(texts.LANGUAGE_UNSUPPORTED.format(languages=", ".join(texts.LANGUAGES)))
            return
        texts.set_language(code)
        if preferences_file is not None:  # remember the choice for next time
            try:
                preferences.save_language(preferences_file, code)
            except OSError:
                pass  # not being able to save is not worth stopping the chat
        output_fn(texts.LANGUAGE_CHANGED)

    commands = {"add": do_add, "list": do_list, "help": do_help,
                "research": do_research, "language": do_language}

    while True:
        try:
            line = input_fn("> ").strip()
            if not line:
                continue
            command, _, args = line.partition(" ")
            command = command.lower()
            if command == "quit":
                break
            handler = commands.get(command)
            if handler is None:
                output_fn(texts.UNKNOWN_COMMAND)
            else:
                handler(args.strip())
        except (EOFError, KeyboardInterrupt):
            output_fn("")  # move to a fresh line
            break
        except WishlistFileError:
            output_fn(texts.CORRUPT_WISHLIST.format(path=store.path))
    output_fn(texts.GOODBYE)


def main():
    """Start the assistant with the real settings and wishlist file."""
    settings = load_settings()
    store = WishlistStore(settings.wishlist_path)
    prefs_file = preferences.preferences_path(settings.wishlist_path)
    # A saved choice wins over the LANGUAGE setting.
    texts.set_language(preferences.load_language(prefs_file) or settings.language)
    run_chat(store, settings, preferences_file=prefs_file)


if __name__ == "__main__":
    main()
