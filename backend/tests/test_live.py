"""Live smoke test against api.openalex.org. Skipped unless IRA_LIVE=1 (costs ~$0.001 of the free budget)."""

import os

import pytest

from apps.papers.providers.openalex import OpenAlexClient

pytestmark = [pytest.mark.django_db, pytest.mark.skipif(os.environ.get("IRA_LIVE") != "1", reason="set IRA_LIVE=1")]


def test_openalex_live_search():
    page = OpenAlexClient().search("citation recommendation graph", year_from=2020, per_page=10)
    assert page.total and page.total > 0
    assert 1 <= len(page.records) <= 10
    for r in page.records:
        assert r.title and r.identifiers["openalex"].startswith("W")
        assert r.publication_year is None or r.publication_year >= 2020
    print(f"\nLIVE total={page.total} cost={page.cost_usd} first={page.records[0].title!r}")
