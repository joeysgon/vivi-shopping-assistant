"""Property test for validate_report (rules for a research report)."""

from hypothesis import given, settings, strategies as st

from shopping_agent.models import Option, ResearchResult
from shopping_agent.report import validate_report

WORDS = ["red", "blue", "good", "cheap", "phone", "fast", "light", "small"]
NOTHING_FITS = "Nothing fits the budget"


def make_option(name: str, is_original: bool, price: float | None) -> Option:
    return Option(
        name=name,
        is_original=is_original,
        price=price,
        store_name="Shop",
        store_link="https://example.com",
        price_checked_at=None,
        stock_status=None,
        delivery_info=None,
        pros=[],
        cons=[],
        why_consider=None if is_original else "Good deal",
        better_value=None if is_original else True,
    )


prices = st.one_of(st.none(), st.integers(0, 2000).map(float))


@st.composite
def cases(draw):
    original_count = draw(st.sampled_from([0, 1, 1, 1, 2]))
    alt_count = draw(st.integers(0, 5))
    flags = [True] * original_count + [False] * alt_count
    flags = draw(st.permutations(flags))
    option_prices = [draw(prices) for _ in flags]
    options = [make_option(f"p{i}", f, p) for i, (f, p) in enumerate(zip(flags, option_prices))]
    shortfall = draw(st.one_of(st.none(), st.just(""), st.just("   "), st.just("Few found")))
    index = draw(st.integers(-1, len(options) + 1))
    n_sentences = draw(st.integers(1, 8))
    sentences = [" ".join(draw(st.lists(st.sampled_from(WORDS), min_size=1, max_size=5))) for _ in range(n_sentences)]
    if draw(st.booleans()):
        sentences[draw(st.integers(0, n_sentences - 1))] = NOTHING_FITS
    text = ". ".join(sentences) + "."
    budget = float(draw(st.integers(1, 1000)))
    result = ResearchResult(
        options=options, shortfall_note=shortfall, recommended_index=index, recommendation=text
    )
    return result, budget, n_sentences, NOTHING_FITS in sentences


def reference_ok(result, budget, n_sentences, says_nothing) -> bool:
    opts = result.options
    if len([o for o in opts if o.is_original]) != 1:
        return False
    alts = [o for o in opts if not o.is_original]
    if len(alts) < 3 and not (result.shortfall_note or "").strip():
        return False
    i = result.recommended_index
    if i < 0 or i >= len(opts):
        return False
    if n_sentences > 5:
        return False
    rec = opts[i]
    if any(o.price is not None and o.price <= budget for o in opts):
        return rec.price is not None and rec.price <= budget
    known = [o.price for o in opts if o.price is not None]
    if known:
        return rec.price == min(known) and says_nothing
    return True


# Feature: shopping-assistant-mvp, Property 7: Report validation matches the rules
# Validates: Requirements 4.4, 4.7, 6.2, 6.3, 6.4, 6.5
@settings(max_examples=300, deadline=None)
@given(cases())
def test_validate_report_matches_reference(case):
    result, budget, n_sentences, says_nothing = case
    expected = reference_ok(result, budget, n_sentences, says_nothing)
    assert (validate_report(result, budget) == []) == expected


# --- direct examples ---


def build(prices_, recommended=0, text="Good pick.", shortfall=None, originals=1):
    options = [make_option("orig", True, prices_[0])] + [
        make_option(f"alt{i}", False, p) for i, p in enumerate(prices_[1:])
    ]
    if originals == 2:
        options.append(make_option("orig2", True, 10.0))
    elif originals == 0:
        options[0] = make_option("orig", False, prices_[0])
    return ResearchResult(
        options=options, shortfall_note=shortfall, recommended_index=recommended, recommendation=text
    )


def test_example_ok():
    assert validate_report(build([100.0, 90.0, 80.0, 70.0]), 100.0) == []


def test_example_original_count():
    assert validate_report(build([100.0, 90.0, 80.0, 70.0], originals=2), 100.0)
    assert validate_report(build([100.0, 90.0, 80.0, 70.0], originals=0), 100.0)


def test_example_alternatives_or_shortfall():
    assert validate_report(build([100.0, 90.0]), 100.0)
    assert validate_report(build([100.0, 90.0], shortfall="Only one found"), 100.0) == []


def test_example_recommended_index():
    assert validate_report(build([100.0, 90.0, 80.0, 70.0], recommended=4), 100.0)
    assert validate_report(build([100.0, 90.0, 80.0, 70.0], recommended=-1), 100.0)


def test_example_sentence_limit():
    five = "A b. C d. E f. G h. I j."
    assert validate_report(build([100.0, 90.0, 80.0, 70.0], text=five), 100.0) == []
    assert validate_report(build([100.0, 90.0, 80.0, 70.0], text=five + " K l."), 100.0)


def test_example_must_recommend_fitting_option():
    assert validate_report(build([100.0, 200.0, 300.0, 400.0], recommended=1), 150.0)


def test_example_nothing_fits_needs_cheapest_and_statement():
    prices_ = [300.0, 200.0, 250.0, 400.0]
    ok_text = "Nothing fits the budget. This is the cheapest."
    assert validate_report(build(prices_, recommended=1, text=ok_text), 100.0) == []
    assert validate_report(build(prices_, recommended=0, text=ok_text), 100.0)
    assert validate_report(build(prices_, recommended=1, text="This is the cheapest."), 100.0)


def test_example_nothing_fits_with_unknown_prices():
    assert validate_report(build([None, None, None, None]), 100.0) == []
