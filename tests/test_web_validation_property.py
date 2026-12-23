"""Property test: the web API validates wishlist input exactly like the terminal."""

import json
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from shopping_agent import validation
from shopping_agent.config import Settings
from shopping_agent.web.app import create_app

VALIDATORS = {
    "name": validation.validate_name,
    "link": validation.validate_link,
    "budget": validation.validate_budget,
    "priority": validation.validate_priority,
    "timeline": validation.validate_timeline,
}

GOOD = {"name": "Sony TV", "link": "https://shop.example/tv", "budget": 8000}

_text = st.text(max_size=20)
NAMES = st.one_of(
    st.sampled_from(["", " ", "  TV  ", "Sony TV", "Støvsuger"]), _text
)
LINKS = st.one_of(
    st.sampled_from(
        ["", " ", "ftp://x", "https://shop.no/p?id=1", "http://a.b", "https://", "shop.no",
         "https://a b.no", " https://shop.no/x "]
    ),
    _text,
)
BUDGETS = st.one_of(
    st.sampled_from(["8000", "8 000", "8000,50", "8000.50", "abc", "-1", "0", "", " ", "1,000.5",
                     "nan", "inf", "1e3"]),
    st.integers(-5, 100000),
    st.floats(allow_nan=False, allow_infinity=False, min_value=-1e6, max_value=1e6),
    _text,
)
PRIORITIES = st.one_of(
    st.sampled_from(["", "  ", "low", "MEDIUM", "High", "høy", "Lav", "middels", "Middels",
                     "urgent", " hoy "]),
    _text,
)
TIMELINES = st.one_of(
    st.sampled_from(["", " ", "asap", "ASAP", "no rush", "innen 3 måneder", "Innen 6 måneder",
                     "ingen hast", "snarest", "within 3 months", "Within  6  months", "soon"]),
    _text,
)

FIELD_STRATEGIES = {
    "name": NAMES,
    "link": LINKS,
    "budget": BUDGETS,
    "priority": PRIORITIES,
    "timeline": TIMELINES,
}


def _accepts(field: str, value) -> bool:
    try:
        VALIDATORS[field]("" if value is None else str(value))
    except ValueError:
        return False
    return True


def _new_client(folder: str) -> tuple[TestClient, Path]:
    data_dir = Path(folder)
    conf = Settings(aws_region="eu-central-1", model_id="m", wishlist_path=data_dir / "wishlist.json")
    return TestClient(create_app(conf, data_dir=data_dir)), data_dir / "wishlist.json"


def _count(path: Path) -> int:
    data = json.loads(path.read_bytes())
    return len(data["items"] if isinstance(data, dict) else data)


# Feature: shopping-dashboard-ui, Property 8: The API validates like the terminal
@settings(max_examples=150, deadline=None, suppress_health_check=list(HealthCheck))
@given(
    name=NAMES, link=LINKS, budget=BUDGETS, priority=PRIORITIES, timeline=TIMELINES,
)
def test_post_validates_like_the_terminal(name, link, budget, priority, timeline):
    """**Validates: Requirements 9.5, 9.6**"""
    body = {"name": name, "link": link, "budget": budget, "priority": priority, "timeline": timeline}
    # Empty priority / timeline mean "use the default".
    expected_bad = {
        field
        for field, value in body.items()
        if not (field in ("priority", "timeline") and not str(value).strip())
        and not _accepts(field, value)
    }
    with tempfile.TemporaryDirectory() as folder:
        client, path = _new_client(folder)
        before = path.read_bytes() if path.exists() else b""
        response = client.post("/api/wishlist", json=body)
        after = path.read_bytes() if path.exists() else b""
        if expected_bad:
            assert response.status_code == 422, response.text
            assert set(response.json()["error"]["fields"]) == expected_bad
            assert after == before
        else:
            assert response.status_code == 201, response.text
            assert _count(path) == 1


# Feature: shopping-dashboard-ui, Property 8: The API validates like the terminal
@settings(max_examples=150, deadline=None, suppress_health_check=list(HealthCheck))
@given(
    body=st.dictionaries(
        st.sampled_from(sorted(FIELD_STRATEGIES)), st.none(), max_size=5
    ).flatmap(
        lambda keys: st.fixed_dictionaries({k: FIELD_STRATEGIES[k] for k in keys})
    )
)
def test_put_validates_like_the_terminal(body):
    """**Validates: Requirements 9.5, 9.6**"""
    expected_bad = {field for field, value in body.items() if not _accepts(field, value)}
    with tempfile.TemporaryDirectory() as folder:
        client, path = _new_client(folder)
        created = client.post("/api/wishlist", json=GOOD)
        assert created.status_code == 201, created.text
        item_id = created.json()["id"]
        before = path.read_bytes()
        response = client.put(f"/api/wishlist/{item_id}", json=body)
        after = path.read_bytes()
        if expected_bad:
            assert response.status_code == 422, response.text
            assert set(response.json()["error"]["fields"]) == expected_bad
            assert after == before
        else:
            assert response.status_code == 200, response.text
            assert _count(path) == 1
