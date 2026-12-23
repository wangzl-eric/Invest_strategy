### 2026-12-24 — G280: The growth charts of six old pages redrawn at one volatility (research lead)

- What changed: the last six pages whose growth charts were drawn by hand (IDEA-089, 093, 094, 095, 101 and the commodity
  curves page) now use the shared book chart. Each opens with every curve at 10% volatility, above cash; the button 原样
  shows the saved returns. The curves come from the saved daily returns. No backtest ran and no trial was counted.
- The conclusions of the six pages did not change. Captions now say why the chart's table and the page's own table can
  differ (window, cash interest, the multiple used).
- IDEA-093 keeps the dollar readings of 13 December: today's lake dates the weekly dollar index by its release day (G286),
  so a plain rebuild would give other readings.
- IDEA-089's page opens in Chinese. The day-by-day VIX picture was left out of that opening (Cboe rule, G273).
- The lead's boxes of IDEA-095, IDEA-101 and the commodity page are the new ones and say that the charts were redrawn.
- Five curves registered: M-240 to M-244, the stand-in book of IDEA-093 and IDEA-094 and its four alarm versions.
- `unchanged:` in `report_names.yaml` is empty: no old page is exempt from the chart rules any more.
- Finding A06-7 of the audit is done (70 of 76 corrected, 6 wait for the owner).
- Files: the six study folders, `alpha_research/research/lineage/models.yaml`, `alpha_research/research/report_names.yaml`,
  `knowledge/studies/2026-12-23_audit_all_experiments/{fixes.yaml, page}`
- Status: COMPLETE
