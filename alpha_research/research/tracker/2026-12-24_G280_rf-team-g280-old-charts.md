### 2026-12-24 — G280: The last old growth charts brought to one volatility (research lead)

- What changed: the audit's finding A06-7, growth charts of old pages. Four pages were redrawn from the same saved daily
  returns: IDEA-089, IDEA-094 and the commodity curves page now use the shared book chart, and IDEA-093's chart, which had
  been fed returns already scaled to 10%, gets the recorded ones. IDEA-095 and IDEA-101 already had the right chart; their
  captions were corrected. No backtest ran and no trial was counted.
- The five card pages open with every curve at 10% volatility, above cash; the button 原样 shows the saved returns. The
  commodity page shows one fund's return and its own parts, so nothing is scaled there, and it says why.
- The conclusions of the six pages did not change. Captions now say why the chart's table and the page's own table can
  differ (window, cash interest, the multiple used).
- IDEA-093 keeps the dollar readings of 13 December. A plain rebuild gives others: since G286 the lake dates the weekly
  dollar index by its release day. Checked: with that rule off, the dollar reading equals the page's on all 4,957 days;
  with it on, 3,275 days differ.
- IDEA-089's page opens in Chinese. The day-by-day VIX picture was left out of that opening (Cboe rule, G273).
- The lead's boxes of IDEA-095, IDEA-101 and the commodity page are the new ones and say what was changed below them.
- Five curves registered: M-240 to M-244, the stand-in book of IDEA-093 and IDEA-094 and its four alarm versions.
- `unchanged:` in `report_names.yaml` is empty: no old page is exempt from the chart rules any more.
- Finding A06-7 of the audit is done (70 of 76 corrected, 6 wait for the owner).
- Files: the six study folders, `alpha_research/research/lineage/models.yaml`, `alpha_research/research/report_names.yaml`,
  `knowledge/studies/2026-12-23_audit_all_experiments/{fixes.yaml, page}`
- Status: COMPLETE
