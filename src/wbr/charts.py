"""Charts for the README and the WBR memo.

Usage:
    python -m wbr.charts
"""

from __future__ import annotations

import json
import sqlite3

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import pandas as pd

from wbr import DB_PATH, FIGURES, REPORTS

INK = "#1f2937"
TY = "#2563eb"   # this year
LY = "#9ca3af"   # last year
POS = "#16a34a"
NEG = "#dc2626"


def _style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=INK, labelsize=9)
    ax.yaxis.label.set_color(INK)


def weekly_trend(w: pd.DataFrame, h: dict) -> None:
    c = w[w["is_complete"] == 1]
    ty = c[c["iso_year"] == 2011].set_index("iso_week")
    ly = c[c["iso_year"] == 2010].set_index("iso_week")
    fig, ax = plt.subplots(figsize=(9, 3.6))
    ax.plot(ly.index, ly["net_sales"] / 1000, color=LY, lw=1.8, label="2010 net sales")
    ax.plot(ty.index, ty["net_sales"] / 1000, color=TY, lw=2.2, label="2011 net sales")
    ax.plot(ty.index, ty["core_sales"] / 1000, color=TY, lw=1.2, ls="--",
            label="2011 core sales (excl. orders of 5K GBP+)")
    rw = int(h["report_week"]["label"].split("-W")[1])
    ax.axvline(rw, color=INK, lw=0.8, ls=":")
    ax.text(rw, ax.get_ylim()[1] * 0.97, f" W{rw}", fontsize=8, color=INK, va="top")
    ax.set_xlabel("ISO week", color=INK)
    ax.set_ylabel("GBP thousands")
    ax.set_title("Weekly net sales, 2011 vs 2010", loc="left", color=INK, fontsize=11)
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    _style(ax)
    fig.tight_layout()
    fig.savefig(FIGURES / "weekly_net_sales.png", dpi=150)
    plt.close(fig)


def bridge_chart(h: dict) -> None:
    b = h["trailing"]["bridge"]
    steps = [("13 weeks LY", b["base_net_sales"], "total"),
             ("Fewer orders", b["volume_effect"], "delta"),
             ("Bigger baskets", b["basket_size_effect"], "delta"),
             ("Price / mix", b["price_mix_effect"], "delta"),
             ("Fewer cancellations", b["cancellation_effect"], "delta"),
             ("13 weeks TY", b["current_net_sales"], "total")]
    fig, ax = plt.subplots(figsize=(8, 3.6))
    running = 0.0
    for i, (name, val, kind) in enumerate(steps):
        if kind == "total":
            ax.bar(i, val / 1e6, color=TY if i else LY)
            running = val
            ax.text(i, val / 1e6, f"{val / 1e6:.2f}M", ha="center", va="bottom", fontsize=8, color=INK)
        else:
            bottom = running if val >= 0 else running + val
            ax.bar(i, abs(val) / 1e6, bottom=bottom / 1e6, color=POS if val >= 0 else NEG)
            ax.text(i, (running + max(val, 0)) / 1e6, f"{val / 1e3:+,.0f}K", ha="center",
                    va="bottom", fontsize=8, color=INK)
            running += val
    ax.set_xticks(range(len(steps)), [s[0] for s in steps], fontsize=8)
    lo = min(b["base_net_sales"], b["current_net_sales"]) / 1e6
    ax.set_ylim(lo * 0.9, max(b["base_net_sales"], b["current_net_sales"]) / 1e6 * 1.06)
    ax.set_ylabel("Net sales, GBP millions")
    t = h["trailing"]
    ax.set_title(f"What moved net sales: {t['current_range'][0]} to {t['current_range'][1]} vs a year earlier",
                 loc="left", color=INK, fontsize=11)
    _style(ax)
    fig.tight_layout()
    fig.savefig(FIGURES / "revenue_bridge_13w.png", dpi=150)
    plt.close(fig)


def large_order_chart(w: pd.DataFrame) -> None:
    c = w[(w["is_complete"] == 1) & (w["week_start"] >= "2011-01-03")]
    fig, ax = plt.subplots(figsize=(9, 2.8))
    ax.bar(range(len(c)), c["large_order_share"], color=TY)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(1.0, decimals=0))
    ticks = list(range(0, len(c), 4))
    ax.set_xticks(ticks, [c["week_label"].iloc[i][-3:] for i in ticks], fontsize=8)
    ax.set_ylabel("Share of gross sales")
    ax.set_title("Orders of 5K GBP or more swing from week to week (2011)", loc="left",
                 color=INK, fontsize=11)
    _style(ax)
    fig.tight_layout()
    fig.savefig(FIGURES / "large_order_share.png", dpi=150)
    plt.close(fig)


def main() -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    w = pd.read_sql("SELECT * FROM v_weekly_wbr", con)
    h = json.loads((REPORTS / "headline_metrics.json").read_text())
    weekly_trend(w, h)
    bridge_chart(h)
    large_order_chart(w)
    print(f"Saved charts to {FIGURES}")


if __name__ == "__main__":
    main()
