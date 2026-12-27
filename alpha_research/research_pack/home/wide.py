"""The home page and the card page on a computer (G294): they fill the window, and more width means more columns.

The owner, 2026-12-24: every page was too narrow, it should fill the screen of his computer. The numbers (from which
window on, the margin at the side, the longest line of text) are those of ``knowledge/shared/page_look.py``, which the
saved reports use too. Every rule stands inside a ``min-width`` block, so a phone and a tablet keep the page they had.
"""

from __future__ import annotations

from knowledge.shared.page_look import LINE, SIDE, WIDE_FROM

MORE = 1600  # px of the window: room for one more column of cards

CSS = f"""
@media (min-width: {WIDE_FROM}px) {{
  .rh .rh-top .rh-in, .rh .rh-panes {{ max-width: none; padding-left: {SIDE}; padding-right: {SIDE}; }}
  .rh .rh-panes :is(p, li, .rh-verdict, .rh-passn, .rh-edge, .rh-dflt, .rh-fzh, .rh-fsub) {{ max-width: {LINE}; }}
  .rh .rh-panes li:is(.rh-ev, .rh-fitem), .rh .rh-panes :is(ul.rh-run, ul.rh-fresh) li {{ max-width: none; }}
  .rh .rh-panes p.rh-full {{ max-width: none; }} /* one line over a full row of blocks, not a paragraph to read */
  /* a card's page: its words and its curve on the left; the two reports, the steps, what the curve says and the
     comparison on the right */
  .rh .rh-tmain {{ display: flow-root; }}
  .rh .rh-tmain > :is(.rh-ttext, .rh-tfig) {{ float: left; clear: left; width: calc(61% - 12px); }}
  .rh .rh-tmain > :is(.rh-tfacts, .rh-tnote, .rh-tmore) {{ float: right; clear: right; width: calc(39% - 12px); }}
  .rh .rh-tfacts .rh-doors {{ grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); margin-top: 0; }}
  .rh .rh-tcols {{ grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: var(--desk-gap-4); }}
  /* what waits on the owner stands side by side, the most urgent at the left; the pipeline follows under it */
  .rh .rh-ov {{ grid-template-columns: minmax(0, 1fr); }}
  .rh .rh-asks, .rh .rh-qs {{ grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); align-items: start; }}
  .rh .rh-asks {{ grid-template-columns: repeat(auto-fit, minmax(380px, 1fr)); }}
  /* a table of sentences: its rows stand side by side as blocks, each cell in the place it has in the row. The names of
     the columns go: the cells say what they are (a card and its name, a state, a day, a link). */
  .rh :is(.rh-p-team, .rh-p-pipe) table.rh-stack {{ display: block; }}
  .rh :is(.rh-p-team, .rh-p-pipe) table.rh-stack > tbody {{ display: grid; column-gap: 36px;
    grid-template-columns: repeat(auto-fill, minmax(540px, 1fr)); }}
  .rh :is(.rh-p-team, .rh-p-pipe) table.rh-stack tr {{ display: grid; border-bottom: 1px solid var(--line2);
    grid-template-columns: minmax(0, 1fr) 76px 7em; }}
  .rh :is(.rh-p-team, .rh-p-pipe) table.rh-stack tr.rh-h {{ display: none; }}
  .rh :is(.rh-p-team, .rh-p-pipe) table.rh-stack td {{ border: 0; max-width: {LINE}; }}
  .rh .rh-p-pipe table.rh-cards > tbody {{ grid-template-columns: repeat(auto-fill, minmax(820px, 1fr)); }}
  .rh .rh-p-pipe table.rh-cards tr {{ grid-template-columns: minmax(13em, 1fr) 9em minmax(0, {LINE}) 4.6em 8.4em; }}
  .rh .rh-p-pipe table.rh-cards td {{ min-width: 0; }}
  .rh .rh-p-pipe details[data-k="pipe-pool"] table.rh-stack tr {{ grid-template-columns: minmax(0, 1fr) 7em 12em; }}
  /* blocks that follow each other stand in columns */
  .rh :is(.rh-p-rules, .rh-p-themes, .rh-p-src) > .rh-panel {{ columns: 520px; column-gap: 32px; }}
  .rh :is(.rh-p-themes, .rh-p-src) > .rh-panel {{ columns: 700px; }}
  .rh :is(.rh-p-rules, .rh-p-themes, .rh-p-src) > .rh-panel > .rh-phead {{ column-span: all; }}
  .rh .rh-p-rules > .rh-panel > h3 {{ column-span: all; }}
  .rh .rh-p-src > .rh-panel > h3 {{ break-after: avoid; }}
  .rh :is(.rh-p-themes, .rh-p-src) > .rh-panel > * {{ break-inside: avoid; }}
  .rh .rh-p-rules .rh-rule {{ break-inside: avoid; margin-top: 0; padding-bottom: 8px; }}
  .rh ul.rh-mlist {{ columns: 480px; column-gap: 32px; }}
  .rh ul.rh-flist {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(520px, 1fr)); column-gap: 36px; }}
  .rh .rh-side ul.rh-flist {{ display: block; }}
}}
@media (min-width: {MORE}px) {{
  .rh .rh-asks {{ grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); }}
  .rh .rh-tcols {{ grid-template-columns: minmax(0, 1fr) minmax(0, 2fr); }}
  .rh .rh-side {{ columns: 400px; column-gap: var(--desk-gap-4); }}
  .rh .rh-side h2 {{ break-after: avoid; }}
  .rh .rh-side :is(.rh-blk, li, details, p) {{ break-inside: avoid; }}
  .rh .rh-tile {{ display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 0 14px; align-items: center; }}
  .rh .rh-tile .rh-tlab {{ grid-column: 1 / -1; }}
  /* what a chart says stands beside it */
  .rh .rh-cpanel {{ display: grid; grid-template-columns: minmax(0, 1fr) minmax(240px, 24em); gap: 0 20px; align-content: start; }}
  .rh .rh-cpanel > * {{ grid-column: 1; }}
  .rh .rh-cpanel > :is(h3, p, details) {{ grid-column: 1 / -1; }}
  .rh .rh-cpanel > .rh-read {{ grid-column: 2; grid-row: 3 / span 3; align-self: center; }}
}}
"""
