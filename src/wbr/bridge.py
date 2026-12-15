"""Revenue bridge: explain a change in net sales between two periods.

    net sales = orders x AOV - cancellations
    AOV       = units per order x average unit price

Each step changes one driver; drivers earlier in the chain are held at their new
value and later ones at their old value. That way the effects add up exactly to
the total change:

    volume effect      = (orders_1 - orders_0) * aov_0
    basket size effect = orders_1 * (upo_1 - upo_0) * price_0
    price / mix effect = orders_1 * upo_1 * (price_1 - price_0)
    cancellation effect = -(cancelled_1 - cancelled_0)
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Period:
    gross_sales: float
    cancelled_value: float
    orders: float
    units: float

    @property
    def net_sales(self) -> float:
        return self.gross_sales - self.cancelled_value

    @property
    def aov(self) -> float:
        return self.gross_sales / self.orders

    @property
    def units_per_order(self) -> float:
        return self.units / self.orders

    @property
    def unit_price(self) -> float:
        return self.gross_sales / self.units


def revenue_bridge(base: Period, current: Period) -> dict[str, float]:
    volume = (current.orders - base.orders) * base.aov
    basket = current.orders * (current.units_per_order - base.units_per_order) * base.unit_price
    price_mix = current.orders * current.units_per_order * (current.unit_price - base.unit_price)
    cancellations = -(current.cancelled_value - base.cancelled_value)
    total = current.net_sales - base.net_sales
    effects = {
        "base_net_sales": base.net_sales,
        "volume_effect": volume,
        "basket_size_effect": basket,
        "price_mix_effect": price_mix,
        "cancellation_effect": cancellations,
        "current_net_sales": current.net_sales,
        "total_change": total,
    }
    residual = total - (volume + basket + price_mix + cancellations)
    if abs(residual) > 1e-6 * max(1.0, abs(total)):
        raise ArithmeticError(f"bridge does not reconcile (residual {residual:.6f})")
    return effects
