### 2026-12-24 — G297: readers, release rules and checks for the three files of the dollar-trend test (researcher session dollar-data)
- What changed: preparation for IDEA-116 (the owner asked for one test). Release rules for `TWEX` (H.10, on its
  Wednesday) and `TWEXMTHY` (45 days from the month's first day) in `quant_data/pit.py`; a reader and ingest for
  Ken French's country file (five countries, local currency, monthly, all firms with book-to-market data); a verifier
  that prints counts and yes / no only. No file was downloaded, no real data read, no return computed; nothing is
  signed off. The country file's layout is assumed until the real file is opened.
- Files: `alpha_research/quant_data/{pit.py,connectors/ken_french_countries.py,pipelines/ingest_ken_french_countries.py,verify_ken_french_countries.py}`,
  `connectors/ken_french.py` (licence note), `tests/unit/{test_ken_french_countries.py,test_pit.py}`,
  `docs/guides/local_file_ingest.md`. CLAUDE.md was not changed (not allowed in this task).
- Status: COMPLETE (code); waiting for the owner's yes on the download
