### 2026-12-22 — G236: contract-level option tables of four closed EDAs leave the public repo (research lead)
- Six tables with contract-level option values made from bought CME data (strikes, settles, premiums, implied vols, open interest)
  are no longer tracked: IDEA-079 `straddles.csv`, IDEA-080 `cycles.csv`, `daily_vol.csv`, `open_interest.csv`, IDEA-081
  `calendars.csv`, IDEA-082 `event_straddles.csv`. Owner decision of 2026-12-22 ("撤下"): the vendor data is for internal use.
- They stay on the owner's Mac, in the same folders, git-ignored, with a checksummed copy in the backup folder. Git history is
  not rewritten. Reports, figures, look records and every recorded number are unchanged; no trial, no look, no re-run.
- A fresh clone cannot re-run those studies' `checks.py`, IDEA-108's `run_panels.py` or the option-structure `build_measures.py`
  without the tables; the guide says where they are.
- Files: `.gitignore`, `docs/guides/local_file_ingest.md` (Licences), `knowledge/studies/2026-12-12_eda_option_structure/study.yaml`, the six tables
- Status: COMPLETE
