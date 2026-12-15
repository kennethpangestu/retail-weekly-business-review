import pytest

from wbr.bridge import Period, revenue_bridge


def test_effects_add_up_to_total_change():
    base = Period(gross_sales=100_000, cancelled_value=2_000, orders=200, units=40_000)
    cur = Period(gross_sales=118_000, cancelled_value=1_500, orders=190, units=41_000)
    b = revenue_bridge(base, cur)
    parts = b["volume_effect"] + b["basket_size_effect"] + b["price_mix_effect"] + b["cancellation_effect"]
    assert parts == pytest.approx(b["total_change"])
    assert b["total_change"] == pytest.approx(cur.net_sales - base.net_sales)


def test_only_more_orders_is_all_volume():
    base = Period(gross_sales=50_000, cancelled_value=0, orders=100, units=10_000)
    cur = Period(gross_sales=100_000, cancelled_value=0, orders=200, units=20_000)
    b = revenue_bridge(base, cur)
    assert b["volume_effect"] == pytest.approx(50_000)
    assert b["basket_size_effect"] == pytest.approx(0)
    assert b["price_mix_effect"] == pytest.approx(0)


def test_only_higher_prices_is_all_price_mix():
    base = Period(gross_sales=50_000, cancelled_value=0, orders=100, units=10_000)
    cur = Period(gross_sales=55_000, cancelled_value=0, orders=100, units=10_000)
    b = revenue_bridge(base, cur)
    assert b["price_mix_effect"] == pytest.approx(5_000)
    assert b["volume_effect"] == pytest.approx(0)


def test_cancellations_reduce_net_sales():
    base = Period(gross_sales=10_000, cancelled_value=100, orders=10, units=1_000)
    cur = Period(gross_sales=10_000, cancelled_value=600, orders=10, units=1_000)
    assert revenue_bridge(base, cur)["cancellation_effect"] == pytest.approx(-500)
