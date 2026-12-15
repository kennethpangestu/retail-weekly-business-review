# Decisions log

Judgment calls made while building the WBR, with the reason and the size of the effect.
Numbers are from the full dataset (1,067,371 raw rows).

## 1. Weeks are ISO weeks (Monday to Sunday); YoY compares to 364 days earlier

Comparing ISO week 48 of 2011 with ISO week 48 of 2010 keeps the same weekday mix in both weeks,
which matters because the shop never trades on Saturdays and Sunday is a lighter day. A calendar-date
comparison would put a different number of Sundays in each period.

Only complete weeks are reported (the data starts on Tuesday 1 Dec 2009 and ends on Friday 9 Dec 2011,
so the first and last weeks are partial). Weeks with fewer than 5 trading days (Easter and the Christmas
shutdown) are flagged as short weeks in `dim_week.is_short_week` but kept, because a WBR reader needs to
see them. Easter falls in week 13 of 2010 but weeks 16-17 of 2011, so YoY for those weeks is not
like-for-like.

## 2. Exact duplicate rows are dropped

34,335 rows (3.2% of the file, about £432K of line value) are identical to another row in every column,
including the timestamp to the minute. They look like double-logged lines rather than real repeat
purchases, so they are dropped before anything else. This is the largest single cleaning step and the one
most worth checking with the data owner in a real job.

## 3. Only merchandise counts as sales

A merchandise stock code is five digits with an optional letter (e.g. `85123A`) or a `DCGS` product code.
Everything else is excluded from sales: postage (`POST`, `DOT`, `C2`), manual adjustments (`M`,
`ADJUST`), discounts (`D`), bank charges, Amazon fees, charity commission (`CRUK`), samples, gift
vouchers and test products. These 5,867 lines net to about £76K; including them would mix shipping
income and fees into product sales.

## 4. Cancellations are netted in the week they are recorded

Invoices starting with `C` are cancellations (17,914 merchandise lines, about £716K). They are not
matched back to the original order, because many original orders fall in a different week or before the
data starts. Net sales = gross sales minus cancellations recorded that week. Average order value uses
gross sales, so a late cancellation does not distort the AOV of the week it lands in.

## 5. Other lines that are excluded

- Bad-debt adjustments (invoices starting with `A`, 6 lines): accounting entries, not trading.
- Zero-price lines (2,569) and negative-quantity lines that are not cancellations (3,386): stock
  write-offs and damages with no sales value.

The quality checks confirm that every raw row is either a dropped duplicate or has exactly one of these
classifications, so the totals reconcile back to the raw file.

## 6. Guest orders stay in sales but not in customer counts

22.6% of sale lines have no customer ID. They are real sales, so they count toward net sales and orders,
but they cannot be counted as customers. The guest share of sales is reported so a change in it is
visible (it was 20% in week 48 of 2011).

## 7. "New or reactivated" customers use a 39-week lookback

The first version counted a customer as new in the week of their first order in the data. That showed new
customers down 37% in the 13 weeks to week 48 of 2011. The drop was not real: the data starts in
December 2009, so in autumn 2010 every long-time customer who had not ordered since before December 2009
looked new. That inflated last year's count.

The fix is a definition both years can support: a customer is "new or reactivated" if they have no order
in the previous 39 weeks (273 days). Autumn 2010 has about 40 weeks of history, so 39 weeks is the longest
lookback that is the same in both years. On that definition, new or reactivated customers were flat (993 vs
972). The weekly YoY for this metric is shown only when last year's week had the full 39 weeks of history
(`dim_week.lookback_complete`).

## 8. Large orders are orders of £5,000 or more

Order values are very skewed: the median order is about £301, the 99th percentile about £4,100, and 275
orders (0.7%) of £5,000 or more make up 15% of all sales. Their share of a week's sales ranged from 3% to
23% in autumn 2011, enough to flip the headline YoY on its own. £5,000 is a round number just above the
99th percentile. Core sales (gross sales without these orders) is reported next to net sales so the WBR
shows the underlying trend. The threshold is one constant in `sql/weekly_metrics.sql`.

## 9. Revenue bridge convention

Net sales change is split into order volume, basket size (units per order), price and mix (average unit
price) and cancellations. Each step changes one driver, with the drivers before it held at their new value and the ones after it at
their old value, so the effects add up exactly to the total change (the code raises an error if they do
not). Price and mix
cannot be separated without a fixed product basket, so they are reported together.

## 10. What is not covered

The data has no costs, margins, marketing channels, inventory or web traffic, so the WBR does not cover
profit, conversion rate or acquisition cost. Amounts are in GBP and not adjusted for inflation.
