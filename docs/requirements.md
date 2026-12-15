# Requirements: weekly business review for an online gift retailer

Written as the brief I worked from before building anything. The business is the UK online retailer in the
UCI Online Retail II dataset: it sells gift and home products, most customers are wholesalers, and it ships
to about 40 countries.

## Who reads it and what they decide

| Reader | Question they bring to the WBR | Decision it supports |
|---|---|---|
| Business lead | Are we ahead or behind last year, and why? | Where to focus the team this week |
| Category / merchandising | Which products moved the result? | Reorder, promote or drop products |
| Customer / sales team | Are we keeping customers and winning new ones? | Outreach to lapsed accounts |
| Operations | Are cancellations under control? | Investigate order or fulfillment problems |

## What the report must show

1. Output metrics: net sales, plus core sales without very large orders, for the week, vs the prior week
   and vs the same week last year.
2. Input metrics that explain the output: orders, average order value, units per order, average unit
   price, active / new or reactivated / retained customers, cancellation rate, international share.
3. A bridge that splits the YoY change in net sales into volume, basket size, price and mix, and
   cancellations, adding up exactly to the total.
4. The products that moved sales the most vs last year (up and down).
5. A 13-week trend, because one week is noisy.
6. A written summary: what happened, why, and what needs attention, with an owner for each ask.

## Acceptance criteria

- Weekly net sales add up to the fact table to the penny, and every raw row is accounted for
  (checked in `src/wbr/quality.py`; the pipeline fails if a check fails).
- Every number in the memo comes from one file (`reports/headline_metrics.json`), so the memo, the charts
  and the Excel report cannot disagree.
- Metric definitions live in one place (`src/wbr/definitions.py`) and feed both the docs and the Excel
  Definitions sheet.
- One command rebuilds everything from the raw data (`make all`). In Excel, one macro refreshes the report
  for the latest week (`RunWeeklyBusinessReview`).
- Comparisons are like-for-like: YoY uses the same ISO week, and no metric compares two periods that
  were measured differently (see decision 7 in `docs/decisions.md`).

## Out of scope

Profit and margin, marketing channels, conversion rate and inventory are not in the data. The asks in the
memo say what extra data would be needed.
