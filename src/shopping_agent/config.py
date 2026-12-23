"""Settings for the shopping assistant.

Settings come from environment variables. A `.env` file is read first
(using python-dotenv), so you can keep your settings there.

This file never reads AWS keys. The AWS library (boto3) finds the
credentials on its own, for example from AWS_PROFILE.
"""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# The AWS region is fixed. All Bedrock calls go to Frankfurt.
AWS_REGION = "eu-central-1"

# Used when BEDROCK_MODEL_ID is not set.
DEFAULT_MODEL_ID = "eu.anthropic.claude-sonnet-4-6"

# Used when WISHLIST_PATH is not set.
DEFAULT_WISHLIST_PATH = "data/wishlist.json"


class MissingSettingError(Exception):
    """Raised when a setting the program needs is missing."""

    def __init__(self, name: str):
        self.name = name
        super().__init__(
            f"Missing setting: {name}. Add it to your .env file "
            f"(see .env.example) or set it as an environment variable."
        )


@dataclass
class Settings:
    aws_region: str  # always "eu-central-1"
    model_id: str  # from BEDROCK_MODEL_ID
    wishlist_path: Path  # from WISHLIST_PATH
    language: str = "en"  # from LANGUAGE: "en" or "no"
    research_time_limit_seconds: int = 360  # from RESEARCH_TIME_LIMIT_SECONDS
    research_max_page_reads: int = 20  # from RESEARCH_MAX_PAGE_READS
    research_max_searches: int = 25  # from RESEARCH_MAX_SEARCHES
    receipt_max_mb: int = 10  # from RECEIPT_MAX_MB (biggest receipt file, in MB)


def _get_positive_int(name: str, default: int) -> int:
    """Read a whole number above 0. Blank, invalid or <= 0 gives the default."""
    try:
        value = int(_get_optional(name, str(default)))
    except ValueError:
        return default
    return value if value > 0 else default


def _get_optional(name: str, default: str) -> str:
    """Return the setting, or the default if it is missing or empty."""
    value = os.environ.get(name, "").strip()
    return value if value else default


def load_settings() -> Settings:
    """Read .env and return the settings.

    Raises MissingSettingError(name) if a required setting is missing.
    Right now every setting has a default, so nothing is required.
    """
    # Does nothing if there is no .env file. Real environment variables win.
    load_dotenv()

    return Settings(
        aws_region=AWS_REGION,
        model_id=_get_optional("BEDROCK_MODEL_ID", DEFAULT_MODEL_ID),
        wishlist_path=Path(_get_optional("WISHLIST_PATH", DEFAULT_WISHLIST_PATH)),
        language=_get_language(),
        research_time_limit_seconds=_get_positive_int("RESEARCH_TIME_LIMIT_SECONDS", 360),
        research_max_page_reads=_get_positive_int("RESEARCH_MAX_PAGE_READS", 20),
        research_max_searches=_get_positive_int("RESEARCH_MAX_SEARCHES", 25),
        receipt_max_mb=_get_positive_int("RECEIPT_MAX_MB", 10),
    )


def _get_language() -> str:
    """Read LANGUAGE. Only "en" or "no" (any letter case); anything else gives "en"."""
    value = _get_optional("LANGUAGE", "en").lower()
    return value if value in ("en", "no") else "en"
