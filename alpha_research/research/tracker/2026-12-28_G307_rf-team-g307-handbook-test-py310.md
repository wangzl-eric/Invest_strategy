### 2026-12-28 — G307: the handbook's page test holds under Python 3.10 (research lead)
- The nightly Python 3.10 run on main was red after PR 506: `test_the_saved_page_is_the_one_the_builder_makes` compared the
  whole page, chart library included, and Python 3.10 has plotly 5.18 where the page was built with plotly 7.2. The page and its
  numbers are unchanged. The test now compares every word, table cell and number a reader sees, and the whole page where the
  library is the one the page was built with (Python 3.12). A wrong number planted in the page is caught in both.
- Files modified: `tests/unit/test_saved_basket_handbook.py`
- Status: COMPLETE
