"""Render the one-page WBR memo from reports/headline_metrics.json.

Every number in the memo comes from the JSON, so rerunning the pipeline for a
different week (python -m wbr.metrics --week 2011-W46) produces a consistent memo.

Usage:
    python -m wbr.memo
"""

from __future__ import annotations

import json

from wbr import REPORTS


def gbp(x: float, digits: int = 0) -> str:
    if abs(x) >= 1_000_000:
        return f"£{x / 1_000_000:,.2f}M"
    if abs(x) >= 10_000:
        return f"£{x / 1_000:,.1f}K"
    return f"£{x:,.{digits}f}"


def signed_gbp(x: float) -> str:
    return ("+" if x >= 0 else "-") + gbp(abs(x))


def pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x:+.1%}"


def moved(x: float, up: str = "rose", down: str = "fell") -> str:
    """'rose 10.5%' / 'fell 4.1%' instead of 'fell -4.1%'."""
    return f"{up if x >= 0 else down} {abs(x):.1%}"


def pts(x: float | None) -> str:
    return "n/a" if x is None else f"{x:+.1f} pts"


def kpi_rows(h: dict) -> str:
    c, p, ly = h["current"], h["prior_week"], h["last_year"]
    rows = [
        ("Net sales", gbp(c["net_sales"]), pct(h["wow"]["net_sales"]), gbp(ly["net_sales"]), pct(h["yoy"]["net_sales"])),
        ("Core sales (excl. orders of £5K+)", gbp(c["core_sales"]), pct(h["wow"]["core_sales"]), gbp(ly["core_sales"]), pct(h["yoy"]["core_sales"])),
        ("Orders", f"{c['orders']:,.0f}", pct(h["wow"]["orders"]), f"{ly['orders']:,.0f}", pct(h["yoy"]["orders"])),
        ("Average order value", gbp(c["aov"]), pct(h["wow"]["aov"]), gbp(ly["aov"]), pct(h["yoy"]["aov"])),
        ("Active customers", f"{c['active_customers']:,.0f}", pct(h["wow"]["active_customers"]), f"{ly['active_customers']:,.0f}", pct(h["yoy"]["active_customers"])),
        ("New or reactivated customers", f"{c['new_reactivated_customers']:,.0f}",
         pct(c["new_reactivated_customers"] / p["new_reactivated_customers"] - 1),
         f"{ly['new_reactivated_customers']:,.0f}", pct(h["yoy"]["new_reactivated_customers"])),
        ("Cancellation rate", f"{c['cancel_rate']:.1%}", pts((c["cancel_rate"] - p["cancel_rate"]) * 100),
         f"{ly['cancel_rate']:.1%}", pts(h["yoy"]["cancel_rate_bps"] / 100)),
        ("International share of sales", f"{c['international_share']:.1%}",
         pts((c["international_share"] - p["international_share"]) * 100),
         f"{ly['international_share']:.1%}", pts(h["yoy"]["international_share_pts"])),
    ]
    out = ["| Metric | This week | WoW | Same week LY | YoY |", "|---|---:|---:|---:|---:|"]
    out += [f"| {a} | {b} | {c_} | {d} | {e} |" for a, b, c_, d, e in rows]
    return "\n".join(out)


def movers(items: list[dict]) -> str:
    return "; ".join(f"{m['description'].strip().rstrip('.').title()} ({signed_gbp(m['change'])})" for m in items[:3])


def render(h: dict) -> str:
    c, ly, rw = h["current"], h["last_year"], h["report_week"]
    t = h["trailing"]
    b, bw = t["bridge"], h["bridge_yoy_week"]
    large_gap = c["large_order_sales"] - ly["large_order_sales"]
    core_gap = c["core_sales"] - ly["core_sales"]
    cust, cust_ly = t["customers"], t["customers_ly"]
    aov_13 = t["current"]["gross_sales"] / t["current"]["orders"]
    aov_13_ly = t["last_year"]["gross_sales"] / t["last_year"]["orders"]
    first_time_change = cust["first_time_in_data"] / cust_ly["first_time_in_data"] - 1

    return f"""# Weekly Business Review: {rw['label']} ({rw['week_start']} to {rw['week_end']})

Online gift retailer, UK-based, mostly wholesale customers. Data: UCI Online Retail II (real transactions).
Comparisons: WoW = vs {h['prior_week_label']}; YoY = vs {h['ly_week_label']} (same ISO week, 364 days earlier).

## Summary

1. **Net sales were {gbp(c['net_sales'])}, {pct(h['yoy']['net_sales'])} YoY and {pct(h['wow']['net_sales'])} WoW.** The YoY gap
   comes from large orders: orders of £5K or more brought in {gbp(c['large_order_sales'])} vs {gbp(ly['large_order_sales'])} last year
   ({signed_gbp(large_gap)}). Core sales, without those orders, {moved(h['yoy']['core_sales'], 'grew')} ({signed_gbp(core_gap)}).
2. **More customers, smaller baskets.** Active customers {moved(h['yoy']['active_customers'])} and orders {moved(h['yoy']['orders'])},
   but average order value {moved(h['yoy']['aov'])} ({gbp(c['aov'])} vs {gbp(ly['aov'])}).
3. **The quarter is ahead.** Over the {t['weeks']} weeks {t['current_range'][0]} to {t['current_range'][1]}, net sales are
   {gbp(t['current']['net_sales'])}, {pct(t['yoy']['net_sales'])} YoY. Growth came from bigger, higher-value orders, not more orders.

## Key metrics

{kpi_rows(h)}

## What moved net sales this week (YoY bridge)

Net sales went from {gbp(bw['base_net_sales'])} to {gbp(bw['current_net_sales'])} ({signed_gbp(bw['total_change'])}):

| Driver | Effect |
|---|---:|
| Order volume ({pct(h['yoy']['orders'])} orders) | {signed_gbp(bw['volume_effect'])} |
| Basket size (units per order {c['units_per_order']:.0f} vs {ly['units_per_order']:.0f}) | {signed_gbp(bw['basket_size_effect'])} |
| Price and mix (average unit price {gbp(c['avg_unit_price'], 2)} vs {gbp(ly['avg_unit_price'], 2)}) | {signed_gbp(bw['price_mix_effect'])} |
| Lower cancellations ({c['cancel_rate']:.1%} vs {ly['cancel_rate']:.1%} of sales) | {signed_gbp(bw['cancellation_effect'])} |

Biggest product gains vs last year: {movers(h['movers_up'])}.
Biggest declines: {movers(h['movers_down'])}.

## The last {t['weeks']} weeks

![Revenue bridge](figures/revenue_bridge_13w.png)

- Orders {moved(t['yoy']['orders'])} ({t['current']['orders']:,.0f} vs {t['last_year']['orders']:,.0f}), costing
  {signed_gbp(b['volume_effect'])}. Bigger baskets ({signed_gbp(b['basket_size_effect'])}) and higher prices or a richer
  product mix ({signed_gbp(b['price_mix_effect'])}) more than made up for it. AOV was {gbp(aov_13)} vs {gbp(aov_13_ly)}.
- Retained customers' sales {moved(t['yoy']['retained_sales'], 'grew')} and guest (no customer ID) sales
  {moved(t['yoy']['guest_sales'], 'grew')}. Sales to new or reactivated customers {moved(t['yoy']['new_reactivated_sales'])}.
- Customer counts were flat: {cust['active']:,} active customers vs {cust_ly['active']:,}, of which
  {cust['new_reactivated']:,} were new or reactivated vs {cust_ly['new_reactivated']:,}.
- Orders of £5K or more were {t['large_order_share']:.1%} of gross sales (vs {t['large_order_share_ly']:.1%} last year), but
  ranged from {t['weekly_large_order_share_min']:.0%} to {t['weekly_large_order_share_max']:.0%} in a single week. That is why the
  weekly headline jumps around.

## Watch items and asks

1. **Report core sales next to net sales every week.** A handful of large orders made up as much as
   {t['weekly_large_order_share_max']:.0%} of a week's sales this quarter; core sales show the underlying trend. Owner: analytics. Proposed in this WBR.
2. **Find out why order counts are down while customer counts are flat.** Customers are ordering less often but
   buying more per order. Check whether this is a deliberate shift to bigger wholesale orders (e.g. minimum order
   changes or free-shipping thresholds) or a sign of lost repeat orders. Needs: order-frequency by customer segment.
3. **International share dropped to {c['international_share']:.1%} from {ly['international_share']:.1%} last year this week.**
   Check whether this is one or two large overseas accounts or a broad decline (see the country pivot in the Excel report).

## Data notes

- Weeks run Monday to Sunday (ISO). The shop does not trade on Saturdays. {h['data_notes']['complete_weeks']} complete weeks,
  {h['data_notes']['first_week']} to {h['data_notes']['last_week']}.
- Net sales = merchandise sales minus cancellations. Postage, fees, vouchers, bad-debt adjustments and zero-price lines
  are excluded; exact duplicate rows are dropped. See docs/decisions.md.
- "New or reactivated" means no order in the previous 39 weeks. A "first order in the data" definition would
  overstate last year's new customers, because the data starts in December 2009 and long-time customers look new
  in 2010 ({cust_ly['first_time_in_data']:,} "first-time" customers in last year's {t['weeks']} weeks vs {cust['first_time_in_data']:,} this year,
  an apparent {abs(first_time_change):.0%} {'rise' if first_time_change >= 0 else 'drop'} that is not real).
"""


def main() -> None:
    h = json.loads((REPORTS / "headline_metrics.json").read_text())
    path = REPORTS / f"wbr_{h['report_week']['label']}.md"
    path.write_text(render(h))
    print(f"Saved {path}")


if __name__ == "__main__":
    main()
