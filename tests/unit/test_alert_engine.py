"""Tests for api.services.alert_engine — price drop and stockout alert logic."""

import uuid
from decimal import Decimal
from unittest.mock import MagicMock, patch

from api.services.alert_engine import evaluate_alerts, get_active_alerts


def _make_event(price_usd=Decimal("100"), stock_status="in_stock", competitor_url_id=None):
    event = MagicMock()
    event.id = uuid.uuid4()
    event.sku_id = uuid.uuid4()
    event.competitor_url_id = competitor_url_id or uuid.uuid4()
    event.price_usd = price_usd
    event.stock_status = stock_status
    event.domain = "newegg.com"
    return event


def _make_sku():
    sku = MagicMock()
    sku.id = uuid.uuid4()
    return sku


class TestEvaluateAlertsPriceDrop:
    def test_price_drop_fires_alert(self):
        """A 10% price drop should fire a price_drop alert."""
        db = MagicMock()
        event = _make_event(price_usd=Decimal("90"))
        prev_event = _make_event(price_usd=Decimal("100"))

        db.get.side_effect = lambda model, id: event if id == event.id else _make_sku()
        db.scalar.return_value = prev_event

        alerts = evaluate_alerts(db, event.id)
        # Should have created a price_drop alert
        alert_types = [call.kwargs.get("alert_type") or call.args[0].alert_type
                       if hasattr(call, "args") else None
                       for call in db.add.call_args_list]
        assert db.add.called
        assert db.commit.called

    def test_small_price_drop_no_alert(self):
        """A 2% price drop should NOT fire an alert (threshold is 5%)."""
        db = MagicMock()
        event = _make_event(price_usd=Decimal("98"))
        prev_event = _make_event(price_usd=Decimal("100"))

        db.get.side_effect = lambda model, id: event if id == event.id else _make_sku()
        db.scalar.return_value = prev_event

        alerts = evaluate_alerts(db, event.id)
        # Should NOT have committed any alerts (no add calls for price_drop)
        # However stockout won't fire either since stock_status is in_stock
        # So commit should not be called
        assert not db.commit.called

    def test_price_increase_no_alert(self):
        """A price increase should NOT fire a price_drop alert."""
        db = MagicMock()
        event = _make_event(price_usd=Decimal("110"))
        prev_event = _make_event(price_usd=Decimal("100"))

        db.get.side_effect = lambda model, id: event if id == event.id else _make_sku()
        db.scalar.return_value = prev_event

        alerts = evaluate_alerts(db, event.id)
        assert not db.commit.called


class TestEvaluateAlertsStockout:
    def test_stockout_fires_alert(self):
        """Out of stock should fire a stockout_opportunity alert."""
        db = MagicMock()
        event = _make_event(price_usd=Decimal("100"), stock_status="out_of_stock")

        db.get.side_effect = lambda model, id: event if id == event.id else _make_sku()
        db.scalar.return_value = None  # no previous event

        alerts = evaluate_alerts(db, event.id)
        assert db.add.called
        assert db.commit.called

    def test_in_stock_no_stockout_alert(self):
        """In stock should NOT fire a stockout_opportunity alert."""
        db = MagicMock()
        event = _make_event(price_usd=Decimal("100"), stock_status="in_stock")

        db.get.side_effect = lambda model, id: event if id == event.id else _make_sku()
        db.scalar.return_value = None

        alerts = evaluate_alerts(db, event.id)
        assert not db.commit.called


class TestEvaluateAlertsEdgeCases:
    def test_none_price_returns_empty(self):
        db = MagicMock()
        event = _make_event(price_usd=None)
        db.get.return_value = event
        alerts = evaluate_alerts(db, event.id)
        assert alerts == []

    def test_event_not_found_returns_empty(self):
        db = MagicMock()
        db.get.return_value = None
        alerts = evaluate_alerts(db, uuid.uuid4())
        assert alerts == []

    def test_sku_not_found_returns_empty(self):
        db = MagicMock()
        event = _make_event()
        # First call returns event, second returns None (sku not found)
        db.get.side_effect = [event, None]
        alerts = evaluate_alerts(db, event.id)
        assert alerts == []
