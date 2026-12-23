"""The FastAPI app factory: builds the stores once and wires everything up."""

import importlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles

from shopping_agent import preferences, texts
from shopping_agent.config import Settings, load_settings
from shopping_agent.purchase_store import PurchaseStore
from shopping_agent.receipt_store import ReceiptStore
from shopping_agent.report_store import ReportStore
from shopping_agent.web.errors import register_error_handlers
from shopping_agent.web.security import LocalOnlyMiddleware
from shopping_agent.wishlist_store import WishlistStore

STATIC_DIR = Path(__file__).parent / "static"
ROUTER_MODULES = ("routes_misc", "routes_wishlist", "routes_research", "routes_purchases", "routes_receipts")


@dataclass
class AppState:
    """Everything the routes share. Later tasks fill `jobs` and `chat_agent_factory`."""

    settings: Settings
    wishlist: WishlistStore
    reports: ReportStore
    purchases: PurchaseStore
    receipts: ReceiptStore
    preferences_path: Path
    jobs: Any = None
    chat_agent_factory: Any = None


def get_state(request: Request) -> AppState:
    """Return the shared AppState from inside a route."""
    return request.app.state.app


def _include_routers(app: FastAPI) -> None:
    """Add each router module that exists (the others are created by later tasks)."""
    for name in ROUTER_MODULES:
        full_name = f"shopping_agent.web.{name}"
        try:
            module = importlib.import_module(full_name)
        except ModuleNotFoundError as exc:
            if exc.name != full_name:  # a real missing import inside the module
                raise
            continue
        app.include_router(module.router)


def create_app(settings: Settings | None = None, data_dir=None) -> FastAPI:
    """Build the app. `data_dir` (used by tests) overrides the data folder."""
    settings = settings or load_settings()
    folder = Path(data_dir) if data_dir is not None else Path(settings.wishlist_path).parent
    wishlist_path = Path(settings.wishlist_path) if data_dir is None else folder / "wishlist.json"

    state = AppState(
        settings=settings,
        wishlist=WishlistStore(wishlist_path),
        reports=ReportStore(folder / "reports.json"),
        purchases=PurchaseStore(folder / "purchases.json"),
        receipts=ReceiptStore(folder / "receipts"),
        preferences_path=folder / "preferences.json"
        if data_dir is not None
        else preferences.preferences_path(wishlist_path),
    )
    # Same rule as the terminal: a saved choice wins over the LANGUAGE setting.
    texts.set_language(preferences.load_language(state.preferences_path) or settings.language)

    app = FastAPI(title="Shopping dashboard")
    app.state.app = state
    app.add_middleware(LocalOnlyMiddleware)
    register_error_handlers(app)
    _include_routers(app)
    # Mounted last so the /api routes are matched first.
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
    return app
