"""Small helpers shared by the front end file checks (no browser needed)."""

import re
from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "src/shopping_agent/web/static"
VIEWS = STATIC / "views"

# t("some_key") or t('some_key') where the key is a complete literal:
# the literal must be followed by "," or ")". A dynamic key such as
# t("WORD_" + fit) or t(`x_${y}`) is NOT matched, because "+" follows the quote.
_STATIC_KEY = re.compile(r"""\bt\(\s*(["'])([A-Za-z0-9_]+)\1\s*[,)]""")


def static_text_keys(source: str) -> set[str]:
    """Return the keys that are written out in full inside t(...) calls."""
    return {match.group(2) for match in _STATIC_KEY.finditer(source)}


def find_node() -> str | None:
    """Return the path of a node program, or None.

    Looks on PATH first, then in the `nodejs-wheel-binaries` package (a dev dependency).
    """
    import shutil

    found = shutil.which("node")
    if found:
        return found
    try:
        import nodejs_wheel
    except ImportError:
        return None
    wheel_node = Path(nodejs_wheel.__file__).parent / "bin" / "node"
    return str(wheel_node) if wheel_node.is_file() else None
