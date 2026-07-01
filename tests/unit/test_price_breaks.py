"""Tests for normalizer.price_breaks — quantity/unit price selection."""

from normalizer.price_breaks import parse_html_price_break_table, pick_unit_offer


def _get_ci(node, *keys):
    wanted = {k.lower() for k in keys}
    for k, v in node.items():
        if str(k).lower() in wanted:
            return v
    return None


class TestPickUnitOffer:
    def test_picks_lowest_quantity_offer(self):
        offers = [
            ({"eligibleQuantity": {"value": "100"}}, 0.057, "USD"),
            ({"eligibleQuantity": {"value": "1"}}, 0.10, "USD"),
            ({"eligibleQuantity": {"value": "10"}}, 0.082, "USD"),
        ]
        idx, breaks = pick_unit_offer(offers, _get_ci)
        assert idx == 1
        assert [b["quantity"] for b in breaks] == [1, 10, 100]

    def test_no_quantity_info_returns_none(self):
        offers = [({"price": "199.00"}, 199.0, "USD"), ({"price": "259.00"}, 259.0, "USD")]
        assert pick_unit_offer(offers, _get_ci) is None


class TestHtmlPriceBreakTable:
    def test_parses_table_and_sorts_by_quantity(self):
        html = (
            "<table>"
            "<tr><th>Qty</th><th>Price</th></tr>"
            "<tr><td>100+</td><td>$0.057</td></tr>"
            "<tr><td>1+</td><td>$0.10</td></tr>"
            "<tr><td>10+</td><td>$0.082</td></tr>"
            "</table>"
        )
        breaks = parse_html_price_break_table(html)
        assert breaks == [
            {"quantity": 1.0, "price": 0.10, "currency": "USD"},
            {"quantity": 10.0, "price": 0.082, "currency": "USD"},
            {"quantity": 100.0, "price": 0.057, "currency": "USD"},
        ]

    def test_preserves_sub_cent_precision(self):
        html = "<table><tr><td>1+</td><td>$0.0824</td></tr></table>"
        breaks = parse_html_price_break_table(html)
        assert breaks == [{"quantity": 1.0, "price": 0.0824, "currency": "USD"}]

    def test_no_table_returns_none(self):
        assert parse_html_price_break_table("<div>$14.99</div>") is None
