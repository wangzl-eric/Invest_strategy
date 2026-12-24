"""No mistake of the kinds E-01 to E-20 stands in the repository again (G291). Red here means: fix the place named."""

import pytest

from knowledge.shared import guards as g

pytestmark = pytest.mark.unit


@pytest.fixture(scope="module")
def hits():
    return g.run()


def test_no_old_mistake_is_back(hits):
    new = g.fresh(hits)
    assert not new, "\n".join(map(str, new[:20]))


def test_the_known_list_only_gets_shorter(hits):
    assert g.stale(hits) == []


def test_a_known_place_says_why_it_may_stay():
    assert all(
        why and len(why) > 8
        for rows in g.known().values()
        for why in (rows or {}).values()
    )
