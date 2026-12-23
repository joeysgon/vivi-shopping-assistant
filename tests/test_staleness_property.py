"""Property test for report staleness."""

from datetime import datetime, timedelta

from hypothesis import given, settings
from hypothesis import strategies as st

from shopping_agent.verdict import DATE_FORMAT, is_stale, report_age_days

minute_times = st.datetimes(
    min_value=datetime(2020, 1, 1), max_value=datetime(2035, 12, 31)
).map(lambda d: d.replace(second=0, microsecond=0))
any_now = st.datetimes(
    min_value=datetime(2020, 1, 1), max_value=datetime(2035, 12, 31)
)


# Feature: shopping-dashboard-ui, Property 10: Reports go stale after 3 days
# **Validates: Requirements 13.3**
@settings(max_examples=200)
@given(report_time=minute_times, now=any_now)
def test_staleness_follows_age(report_time, now):
    text = report_time.strftime(DATE_FORMAT)
    parsed = datetime.strptime(text, DATE_FORMAT)
    age = report_age_days(text, now)
    assert age >= 0
    assert age == max(0, (now - parsed).days)
    assert is_stale(text, now) == (age > 3)
    if now < parsed:
        assert not is_stale(text, now)


# Feature: shopping-dashboard-ui, Property 10: Reports go stale after 3 days
# **Validates: Requirements 13.3**
@settings(max_examples=100)
@given(report_time=minute_times)
def test_staleness_boundary(report_time):
    text = report_time.strftime(DATE_FORMAT)
    assert not is_stale(text, report_time + timedelta(days=3, hours=23, minutes=59))
    assert is_stale(text, report_time + timedelta(days=4))
