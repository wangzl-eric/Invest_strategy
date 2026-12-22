<!-- G226 citation check, 2026-12-21, researcher session rf-team-g162-credit-hedge: every source the IDEA-111 card cites, checked against the paper. -->
# G226 credit-cycle card: citation check (2026-12-21)

Card: a long-only credit sleeve (LQD/HYG vs Treasuries). Stay out while forced sellers are selling (bond mutual fund outflows, credit ETFs below NAV). Add credit once the forced selling is spent and spreads are wide. Size credit by spread level, not by volatility.

Tools: Exa search returned 401 (bad API key), so I used WebSearch, WebFetch and `pdftotext` on PDFs fetched from open hosts. NBER (`nber.org/papers/*.pdf`, `system/files/*`), Yale EliScholar, CORE and ici.org all return **403** to scripts. Wharton's `~itayg/Files/*` redirects to a 404 page. "Full text" below means I extracted the whole PDF and searched it; "abstract" means I read only the abstract or the publisher metadata.

---

## 1. Goldstein, Jiang & Ng (2017)

| Field | Content |
|---|---|
| Cite as | Goldstein, I., H. Jiang and D. T. Ng (2017). "Investor flows and fragility in corporate bond funds." *Journal of Financial Economics* 126(3), 592–613. doi:10.1016/j.jfineco.2016.11.007 |
| How much read | Full text of the May 2016 working draft (EPFL seminar copy). Journal metadata and abstract from EconPapers. Section and table numbers are the draft's. |
| Claim + location | Sample: active corporate bond funds, Jan 1992–Dec 2014 (CRSP). **Concave** flow-performance: outflows react more to bad performance than inflows to good ("corporate bond funds exhibit a concave shape", abstract; Table 2). Equity funds are convex in the same period. **Illiquidity amplifies it**: the outflow-to-bad-performance sensitivity is higher in illiquid periods, defined as VIX, TED, Dick-Nielsen–Feldhütter–Lando illiquidity or MOVE above their mean (Table 4). It is also higher in funds with low cash or illiquid holdings (Table 5, Jul 2003–Dec 2014), and is weaker for institutional share classes (Table 9). **Aggregate**: the sector-level flow-performance is also concave (§5.1). In a VAR, outflow shocks raise credit spreads and lower consumption, investment and GDP (§5.2). Treasury funds are convex and muni funds concave (Table 10). |
| Supports card? | **Yes.** It is the mechanism for "forced selling by daily-liquidity funds". |
| Caveats | Monthly data. The paper says nothing about returns *after* the outflows, so it gives no timing rule. Check the published JFE numbering before quoting a table. |

## 2. Haddad, Moreira & Muir (2021)

| Field | Content |
|---|---|
| Cite as | Haddad, V., A. Moreira and T. Muir (2021). "When Selling Becomes Viral: Disruptions in Debt Markets in the COVID-19 Crisis and the Fed's Response." *Review of Financial Studies* 34(11), 5309–5351. doi:10.1093/rfs/hhaa145. NBER WP 27168 (2020). |
| How much read | Full text of the authors' posted version (acknowledges two referees, so it is the RFS version), from the author's website PDF link. |
| Claim + location | Event window: crash from late Feb to **20 Mar 2020**. **23 Mar** (PMCCF/SMCCF announced): IG bond prices **+7%**, yields about −75 bp. HY, stocks and Treasuries barely move (intro p.3–4; §3). **9 Apr** (expansion to fallen angels and HY ETFs): a broad rally in IG and HY and in other asset classes. **ETF–NAV (§2.3, Fig. 6)**: LQD traded about **5% below NAV** through March until the Fed announcement, about a quarter of the ETF's price drop. Pan & Zeng (2019) found only 2 days with a discount above 4% in 2004–2016. **The HY ETF did not show a large discount** ("oscillating around zero"; the text says HYD, the caption says HYG). Muni and Treasury ETFs had discounts of similar size to LQD. "Twin" open-end funds show the gap was a real price gap. IG bonds traded at a discount to CDS (CDS–bond basis); at the 20 Mar peak about three-quarters of the bond spread was basis. Conclusion: "acute liquidity need" of specific investors such as mutual funds, with dealers unable to take bonds onto their balance sheets. |
| Supports card? | **Partly.** It supports forced selling, the dealer balance-sheet limit and ETF discounts as a symptom. It cuts against parts of the rule (see caveats). |
| Caveats | (a) The dislocation sat at the **safe end** (IG, short maturity). The HY ETF discount was near zero, so an HYG-discount trigger may never fire. (b) Prices recovered on **Fed announcements**, not because the selling ran out. A rule that waits for outflows to stop would have entered after the +7% day. (c) This is one episode. |

## 3. Falato, Goldstein & Hortaçsu (2021)

| Field | Content |
|---|---|
| Cite as | Falato, A., I. Goldstein and A. Hortaçsu (2021). "Financial fragility in the COVID-19 crisis: The case of investment funds in corporate bond markets." *Journal of Monetary Economics* 123, 35–52. doi:10.1016/j.jmoneco.2021.07.001. NBER WP 27559 / BFI WP 2020-98. |
| How much read | Full text of BFI WP 2020-98 (23 Apr 2021 draft). Journal metadata from EconPapers. |
| Claim + location | Daily fund-level flows. Phases: build-up (Feb), outbreak (to 13 Mar), peak (to **23 Mar**). Outflows were concentrated in the peak phase. The average fund lost about **10% of NAV in Feb–Mar 2020**, against about 2.2% in the 2013 taper tantrum (§1–2). Illiquid funds lost about 19% (Feb–Mar), and fire-sale-vulnerable funds about 17% (§3; Tables 3–5). The fire-sale effect on monthly outflows is about 0.7 pp. **Fed**: the 23 Mar PMCCF/SMCCF announcement ($300bn of IG purchases) stopped the bleeding. Outflows "did not fully reverse until" the **9 Apr** expansion. Funds then took in more than 9% of net assets from April to August (§4). A larger SMCCF-eligible share gave higher post-crisis inflows (Table 7). |
| Supports card? | **Partly.** It supports fund outflows as the forced-seller gauge, worst in illiquid funds. |
| Caveats | The "fire-sale" evidence is a fund-level vulnerability measure that explains *outflows*. It is not a bond-level estimate of price impact. The reversal is attributed to the Fed backstop, not to the selling exhausting itself. |

## 4. Ma, Xiao & Zeng (2022)

| Field | Content |
|---|---|
| Cite as | Ma, Y., K. Xiao and Y. Zeng (2022). "Mutual Fund Liquidity Transformation and Reverse Flight to Liquidity." *Review of Financial Studies* 35(10), 4674–4711. |
| How much read | Full text of the 29 Nov 2020 working draft (Rodney White Center). The published price-impact shares come from the published abstract via search. |
| Claim + location | Fixed-income mutual funds lost **$264bn** of AUM in March 2020 (§2, Fig. 2). Cumulative outflows from 1 Jan to 15 Mar were 1.6% (IG), 5.6% (HY) and 11.6% (loan funds) (Fig. 6). There is a **pecking order**: funds sell the most liquid assets first. Treasury holdings fell 11% and AAA/AA+ holdings about 5% (Fig. 7). Mutual funds sold **$236bn of Treasuries in 2020Q1**, the most of any financial sector in the Flow of Funds (Fig. 8, Table 1). The published abstract puts the funds' price impact at about **one third of the rise in Treasury yields and one quarter of the rise in corporate yields**. |
| Supports card? | **Partly.** It supports forced selling by funds. It also shows that the **Treasury leg was itself sold**, so "credit vs Treasuries" was not a clean safe-haven pair in March 2020. |
| Caveats | The pecking order puts IG and Treasuries ahead of HY in the selling, so the forced-selling signal is strongest in IG (LQD), not HY. |

## 5. Aramonte & Avalos (2020): the venue in the card is wrong

| Field | Content |
|---|---|
| Cite as | Aramonte, S. and F. Avalos (2020). "The recent distress in corporate bond markets: cues from ETFs." **BIS Bulletin No 6**, 14 April 2020. (**Not** the BIS Quarterly Review. The related QR piece is Todorov, "The anatomy of bond ETF arbitrage", *BIS Quarterly Review*, March 2021.) |
| How much read | Full text (9 pp). The PDF is at `bis.org/publications/bulletin-6-recent-distress-corporate-bond-markets-cues-etfs.pdf`; `bisbull06.pdf` redirects to the HTML page. |
| Claim + location | In mid-March, "some of the largest ETFs in both the IG and HY segments recorded NAV discounts in excess of 5%" (p.3, Graph 2 panels 1 and 4; the panels show LQD and IHYG, the European HY ETF). The median discount was larger in IG. Some HY ETFs were above 9% (panel 5, wide dispersion). The discount spiked on 12 Mar (VIX peak), narrowed after the Fed's 15 Mar purchases, and reopened on 19 Mar, the day after the MMLF, as money rotated from short-duration IG ETFs to money market funds (short-duration IG ETFs at 6.9% vs 5.3% overall). After **23 Mar** discounts reverted and some turned into premiums (p.4–5). Causes: **(i) stale NAVs, since illiquid bonds update slowly**, (ii) reduced dealer risk-taking, (iii) policy-driven flows (p.1, p.5, Graph 4). |
| Supports card? | **Partly.** It confirms discounts above 5% and dealer retreat. |
| Caveats | The BIS attributes part of the discount to **NAV staleness**, a measurement artefact; HMM's twin-fund test argues the gap is real. The 19 Mar spike was a flow rotation caused by policy, not credit forced selling. The paper does not report the US HYG discount on its own. |

## 6. Asvanunt & Richardson (2017)

| Field | Content |
|---|---|
| Cite as | Asvanunt, A. and S. A. Richardson (2017). "The Credit Risk Premium." *Journal of Fixed Income* 26(3), 6–24. doi:10.3905/jfi.2017.26.3.006. LBS lists the title as "Credit risk premium". Working-paper title (2015): "Credit Risk Premium: Its Existence and Implications for Asset Allocation". |
| How much read | **Abstract only** (LBS repository, AQR summary page). The full text is not open: LBS has no full text and the AQR PDF is only the summary page. |
| Claim + location | After a proper term-risk (duration-matched Treasury) hedge there is strong evidence of a credit premium. Data: about 80 years of US data (working paper: cash bonds 1927–2014; synthetic CDS 2004–2014) and about 20 years of Europe. The premium is not spanned by equity or term premia. It **varies over time with economic growth and aggregate default rates**: it is larger in growth periods and when defaults come in below expectations. Secondary coverage cites about 11 bp/month (1936–2014) and a Sharpe ratio of about 0.37. |
| Supports card? | **Partly.** It supports a credit premium that exists and varies over time. **Not verified: whether the spread *level* predicts credit excess returns in this paper.** The abstract ties the variation to growth and defaults, not to spreads. |
| Caveats | Do not cite this paper for "wide spreads predict high returns" until the tables are read (needs a JFI or AQR login, or the SSRN WP). Its finding that the premium is larger *in growth* sits uneasily with "buy when spreads are wide in a bust". |

## 7. Giesecke, Longstaff, Schaefer & Strebulaev (2011)

| Field | Content |
|---|---|
| Cite as | Giesecke, K., F. A. Longstaff, S. Schaefer and I. Strebulaev (2011). "Corporate bond default risk: A 150-year perspective." *Journal of Financial Economics* 102(2), 233–250. NBER WP 15848. |
| How much read | **Abstract only** (EconPapers). NBER PDF returns 403. |
| Claim + location | Defaults 1866–2008. The 1873–75 railroad crisis defaulted 36% of par. In a regime-switching model, stock returns, stock volatility and GDP changes predict default rates; credit spreads do not ("Surprisingly, however, credit spreads are not."). Over the long run **spreads are about 2x default losses**, giving a premium of about **80 bp**. Spreads do not respond to realized defaults. |
| Supports card? | **Yes** for "spread is mostly a premium, not an expected loss". This also means spread level is not a default forecast. |
| Caveats | The 80 bp is a long-run average. The paper does not test whether spread level predicts *excess returns*. |

## 8. Greenwood & Hanson (2013): cuts against buying into frothy issuance

| Field | Content |
|---|---|
| Cite as | Greenwood, R. and S. G. Hanson (2013). "Issuer Quality and Corporate Bond Returns." *Review of Financial Studies* 26(6), 1483–1525. (Circulated as "Issuer Quality and the Credit Cycle", NBER WP 17197 / HBS WP 11-065.) |
| How much read | Full text of the June 2011 draft (AEA 2012 conference PDF). Published metadata and abstract from EconPapers. |
| Claim + location | Issuer quality (EDF of high-issuance vs low-issuance firms, ISS^EDF; the high-yield share of issuance since 1926) worsens in credit booms. **Low issuer quality forecasts low, even negative, excess returns** on corporate bonds vs Treasuries. Univariate R² reaches about **30% at 3 years for HY**; IG is weaker (Introduction p.2–3). Issuer quality **adds to credit spreads** as a predictor, controlling for spread, term spread and short rate (draft Table 4, Panel B), and is better than aggregate credit growth. Spreads also forecast: "Credit spreads positively forecast excess returns on corporate bonds" (§II). ISS^EDF forecasts spread widening and defaults (§IV.E, Table 6). |
| Supports card? | **Partly / against.** It supports "wide spread → higher return" as a side result. It **cuts against** entering whenever spreads look acceptable while issuance quality is poor: a high junk share or low issuer quality predicts poor credit returns even at a given spread. |
| Caveats | Annual horizons (1–3 years) and overlapping returns. The predictor is slow-moving and is not the forced-selling trigger. |

## 9. López-Salido, Stein & Zakrajšek (2017)

| Field | Content |
|---|---|
| Cite as | López-Salido, D., J. C. Stein and E. Zakrajšek (2017). "Credit-Market Sentiment and the Business Cycle." *Quarterly Journal of Economics* 132(3), 1373–1426. doi:10.1093/qje/qjx014. FEDS 2015-028r1. |
| How much read | Full text of FEDS 2015-028r1 (30 Dec 2016, "forthcoming in QJE"). |
| Claim + location | Data 1929–2015. First stage (Table 2, lower panel): the change in the Baa–Treasury spread in year *t* is predicted by the HY issuance share in *t−2* (+) and the spread *level* in *t−2* (−). So "when the credit spread is low … it is expected to mean revert" (widen), with R² about 0.10. Second stage: the predicted widening forecasts lower real GDP per capita in *t* and *t+1* (§3; abstract "When credit risk is aggressively priced, spreads subsequently widen."). |
| Supports card? | **Yes**, on the tight-spread side: tight spreads and frothy issuance predict widening, which fits underweighting credit at tight spreads. |
| Caveats | Annual data. It forecasts spread *changes* and activity, not sleeve returns directly. Nothing in it times the bottom after a selloff. |

## 10. Ellul, Jotikasthira & Lundblad (2011)

| Field | Content |
|---|---|
| Cite as | Ellul, A., C. Jotikasthira and C. T. Lundblad (2011). "Regulatory pressure and fire sales in the corporate bond market." *Journal of Financial Economics* 101(3), 596–620. |
| How much read | Abstract only (EconPapers). |
| Claim + location | Insurers hold more than a third of IG bonds. Capital-constrained insurers are more likely to sell downgraded bonds. Bonds likely to be sold by regulation show **price declines followed by reversals**, larger when insurers are distressed and other buyers lack capital. |
| Supports card? | **Yes.** Forced selling leads to a temporary discount and then a reversal. |
| Caveats | The trigger is downgrades and insurers, not fund flows. Another check covers it in detail. |

## 11. Volatility-managed credit: evidence runs AGAINST the card's claim

| Field | Content |
|---|---|
| Cite as | Harvey, C. R., E. Hoyle, R. Korgaonkar, S. Rattray, M. Sargaison and O. Van Hemert (2018). "The Impact of Volatility Targeting." *Journal of Portfolio Management* 45(1), 14–33. doi:10.3905/jpm.2018.45.1.014 |
| How much read | Full text (Duke-hosted published PDF, 21 pp). |
| Claim + location | Credit is BofAML US Corporate Master, Treasury-hedged (like synthetic CDX IG), 1988–2017 (data section; Exhibit 15). Vol scaling (EWMA, 20-day half-life): "The Sharpe ratio improves slightly for equity indexes and credit", and vol-of-vol and the left tail improve for almost all assets. The paper attributes this to the **leverage effect** in risk assets (equity, credit): returns are lower when vol is high (Exhibits 18–19 discussion). |
| Supports card? | **No, it contradicts it.** In this sample, vol-targeted IG credit did *not* underperform. It slightly improved risk-adjusted return and cut tails. |
| Caveats | IG only, no HY. Daily rebalancing; costs are assumed at 0.5 bp. A Sharpe "slight" improvement does not rule out the card's narrower claim that vol targeting sells right at the spread peak (March 2020) and misses the rebound. That claim has to be shown in our own backtest, not cited. |
| Also | Moreira, A. and T. Muir (2017). "Volatility-Managed Portfolios." *Journal of Finance* 72(4), 1611–1644. Cited **from memory**: its factors are equity factors plus currency carry, with no credit factor, so it cannot be cited for credit. Cederburg, O'Doherty, Wang and Yan (2020, *JFE*) find vol-managed equity factors show no systematic out-of-sample gain (from search abstracts only). Neither tests credit. **I found no paper showing vol-managed credit underperforms.** |

## 12. ICI weekly estimated long-term mutual fund flows

| Field | Content |
|---|---|
| Series | "Estimated Long-Term Mutual Fund Flows", Investment Company Institute. Weekly **estimates** of net new cash flow to long-term mutual funds. "Flow estimates are derived from data covering 98 percent of industry assets". **ETFs and funds of funds are excluded.** Actual flows are collected monthly ("Trends in Mutual Fund Investing"), so weekly and monthly figures differ. **Revisions**: "Data for previous weeks reflect revisions because of data adjustments, reclassifications, and changes in the number of funds reporting." Source: release of 14 Jan 2026 on PR Newswire. |
| Categories | Total equity (domestic, world), hybrid, total bond (**taxable, municipal**), total. The report now also splits taxable bond into **investment grade, high yield, government, multisector, global** (plus equity sub-categories). The start date of that split is not found. A IG/HY split is what the card needs. |
| Timing | Weeks end **Wednesday**. Released the following **Wednesday** (PR Newswire timestamp 12:40 ET, 14 Jan 2026, for the week ended Wed 7 Jan). Holiday weeks can cover 8 days. Lag is about 7 days. Percent-of-assets figures use month-end assets about 1–2 months old. |
| History file | One Excel file per year: `https://www.ici.org/flows_data_2026.xls` (linked from the release); also `flows_data_2025.xls`, `flows_data_2024.xls`. The start of the weekly series: a search summary of ICI's launch notice says it **launched 28 Jan 2009**, with weekly history then only since the last monthly report. Not confirmed; it may not reach back before 2009 in weekly form. Whether earlier yearly files exist is not verified. |
| Script access | **Blocked.** `ici.org` returns **HTTP 403 "Access Denied" (Akamai)** to curl with a browser UA, to a python-requests UA, and to WebFetch. Tested: `/research/stats/flows`, `/research/stats`, `/research/stats/combined_flows`, `/flows_data_2024.xls`, `/flows_data_2025.xls`, `/terms-of-use`, `/system/files/2023-12/stats-subs-public-info.pdf`. PR Newswire copies of each weekly release return 200 and carry the 5-week table. |
| Terms of use | **Not read** (the page returns 403). Redistribution rights are unknown. |
| Implication | Ingest would be a hand download into `data_lake/inbox/ici/` (G106 pattern). Alternatively, scrape PR Newswire releases, which only gives back 5 weeks per release. The point-in-time date for row *t* is the release Wednesday, not the week-end. |

## 13. LQD / HYG NAV and premium/discount history

| Field | Content |
|---|---|
| iShares pages | LQD `https://www.ishares.com/us/products/239566/ishares-iboxx-investment-grade-corporate-bond-etf` (inception **22 Jul 2002**). HYG `https://www.ishares.com/us/products/239565/ishares-iboxx-high-yield-corporate-bond-etf` (inception **4 Apr 2007**). Both return HTTP 200 to a script. |
| Daily NAV | The page has a "Data Download" link: `…/1521942788811.ajax?fileType=xls&fileName=iShares-iBoxx--Investment-Grade-Corporate-Bond-ETF_fund&dataType=fund`. From memory, it is an Excel-2003 XML workbook with Holdings, Historical (daily NAV since inception) and Performance sheets. **Today a script got the HTML product page back** (status 200 with an Excel content-type), even with cookies and a referrer. A browser or hand download is needed, then a check of the Historical sheet's start date. Not verified. |
| Premium/discount | The page shows a Premium/Discount chart and a day-count table. The page text says "Quarterly data is available beginning at the end of the quarter in which the fund incepted". The current premium/discount is shown (e.g. 0.05). From memory, SEC Rule 6c-11 requires daily premium/discount for the most recent calendar year plus quarters since, as a chart; **no full daily premium/discount file was found.** Build it as close price ÷ NAV − 1 from the NAV history plus a close-price series from the **same vendor**, timed at the 4 pm close (DX146 one-vendor rule). |
| Vanguard | Not checked. Vanguard does not run LQD or HYG; its corporate ETFs (VCIT, VCLT, VCSH) are other funds. |

---

## Contradictions and corrections for the card

1. **The venue for Aramonte & Avalos is wrong.** It is BIS Bulletin No 6 (14 Apr 2020), not the BIS Quarterly Review.
2. **In March 2020 recovery came from the Fed, not from the selling running out** (HMM; FGH). IG rose about 7% on the 23 Mar announcement, and outflows only fully reversed after 9 Apr. A rule that waits for outflows to stop would have bought after the jump. It is one episode, so the rule cannot be built on it.
3. **The HY ETF discount was near zero in 2020** (HMM). The forced selling concentrated in IG and Treasuries through the pecking order (MXZ). An HYG-discount trigger may not fire. BIS shows discounts above 5% in IG and in European HY.
4. **Treasuries were sold too** (MXZ: $236bn by mutual funds in 2020Q1). The "vs Treasuries" leg was not a clean haven in the stress.
5. **Part of the ETF discount is stale NAV** (BIS). The HMM twin-fund test says the gap is still real.
6. **Vol targeting of IG credit slightly improved Sharpe** over 1988–2017 (Harvey et al. 2018, leverage effect). I found no paper showing vol-managed credit underperforms. The card's "vol targeting cuts credit when the premium is highest" must be shown in our own data; it cannot be cited.
7. **Spread level alone is not enough.** GH (2013) and LSZ (2017) show that frothy issuance (high junk share, low issuer quality) predicts poor credit returns even controlling for spreads. GLSS: spreads do not forecast defaults, and the long-run premium is about 80 bp.

## Could not verify

- Asvanunt & Richardson (2017) beyond the abstract: whether the spread **level** predicts credit excess returns, and their tables and periods. The full text is behind JFI or an AQR login.
- GLSS (2011) and Ellul–Jotikasthira–Lundblad (2011): abstracts only (NBER returns 403; the JFE copies are paywalled).
- Published-version section, table and page numbers for GJN, FGH, MXZ and GH. I read working drafts, and numbering may differ.
- Moreira & Muir (2017) factor list and Cederburg et al. (2020) details: from memory and search snippets.
- ICI: the start date of the weekly history file; whether `flows_data_YYYY.xls` exists for years before 2024; the start date of the IG/HY taxable-bond split; and the terms of use. ici.org returns 403 to every script I tried.
- iShares: the content and start date of the "Historical" NAV sheet (the script got HTML back), and whether any daily premium/discount history file exists.
- Vanguard pages: not checked.
