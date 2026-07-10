"""Tests for the LLM fallback extractor and the registry LLM-fallback composite.

All network-free: the OpenRouter/Gemini call is monkeypatched. These lock in the
guardrails that matter — gating, JSON parsing (incl. markdown fences), the
anti-hallucination price check, and that the composite only calls the LLM when the
deterministic extractor misses.
"""

import pytest

from extractors import llm, registry


# --------------------------------------------------------------------------- #
# _price_appears — anti-hallucination
# --------------------------------------------------------------------------- #
class TestPriceAppears:
    def test_plain_us(self):
        assert llm._price_appears(1299.99, "Buy now for $1,299.99 today")

    def test_plain_no_grouping(self):
        assert llm._price_appears(129.99, "Price: 129.99 USD")

    def test_eu_grouped(self):
        assert llm._price_appears(1234.56, "Jetzt nur 1.234,56 € kaufen")

    def test_eu_decimal_only(self):
        assert llm._price_appears(49.95, "Preis 49,95 EUR")

    def test_integer_us_grouped(self):
        assert llm._price_appears(1500.0, "Only $1,500 left")

    def test_integer_eu_grouped(self):
        assert llm._price_appears(1500.0, "Nur 1.500 verfügbar")

    def test_rejects_offpage_number(self):
        assert not llm._price_appears(499.0, "Weighs 500 grams, ships in 2 days")


# --------------------------------------------------------------------------- #
# _parse_content — model output -> contract dict
# --------------------------------------------------------------------------- #
class TestParseContent:
    def test_plain_json(self):
        r = llm._parse_content('{"price": 12.5, "currency": "usd", "stock_status": "in_stock", "shipping_cost": 0}')
        assert r["price"] == 12.5
        assert r["currency"] == "USD"
        assert r["stock_status"] == "in_stock"
        assert r["shipping_cost"] == 0.0
        assert r["quantity"] == 1.0

    def test_markdown_fenced_json(self):
        r = llm._parse_content('```json\n{"price": 699.0, "currency": "USD"}\n```')
        assert r["price"] == 699.0

    def test_null_price(self):
        r = llm._parse_content('{"price": null, "currency": null}')
        assert r["price"] is None
        assert r["quantity"] is None

    def test_invalid_stock_dropped(self):
        r = llm._parse_content('{"price": 5, "stock_status": "maybe"}')
        assert r["stock_status"] is None

    def test_garbage_returns_empty(self):
        assert llm._parse_content("not json at all")["price"] is None

    def test_none_returns_empty(self):
        assert llm._parse_content(None)["price"] is None


# --------------------------------------------------------------------------- #
# extract — gating + anti-hallucination integration (network mocked)
# --------------------------------------------------------------------------- #
class TestExtract:
    def setup_method(self):
        llm._cache.clear()

    def test_disabled_returns_empty_without_network(self, monkeypatch):
        monkeypatch.setattr(llm.settings, "llm_extractor_enabled", False)

        def _boom(_text):
            raise AssertionError("network must not be called when disabled")

        monkeypatch.setattr(llm, "_call_openrouter", _boom)
        assert llm.extract("<html>$9.99</html>")["price"] is None

    def test_missing_key_returns_empty(self, monkeypatch):
        monkeypatch.setattr(llm.settings, "llm_extractor_enabled", True)
        monkeypatch.setattr(llm.settings, "openrouter_api_key", "")
        monkeypatch.setattr(llm, "_call_openrouter", lambda _t: '{"price": 9.99}')
        assert llm.extract("<html>$9.99</html>")["price"] is None

    def test_happy_path(self, monkeypatch):
        monkeypatch.setattr(llm.settings, "llm_extractor_enabled", True)
        monkeypatch.setattr(llm.settings, "openrouter_api_key", "k")
        monkeypatch.setattr(
            llm, "_call_openrouter",
            lambda _t: '{"price": 139.99, "currency": "USD", "stock_status": "in_stock"}',
        )
        r = llm.extract("<html><body>Anker power bank $139.99 In stock</body></html>")
        assert r["price"] == 139.99
        assert r["currency"] == "USD"

    def test_hallucinated_price_rejected(self, monkeypatch):
        monkeypatch.setattr(llm.settings, "llm_extractor_enabled", True)
        monkeypatch.setattr(llm.settings, "openrouter_api_key", "k")
        # Model claims $499 but the page never shows it -> discarded.
        monkeypatch.setattr(llm, "_call_openrouter", lambda _t: '{"price": 499.0, "currency": "USD"}')
        r = llm.extract("<html><body>Great gadget, weighs 500g, ships free</body></html>")
        assert r["price"] is None

    def test_result_is_cached(self, monkeypatch):
        monkeypatch.setattr(llm.settings, "llm_extractor_enabled", True)
        monkeypatch.setattr(llm.settings, "openrouter_api_key", "k")
        calls = {"n": 0}

        def _once(_text):
            calls["n"] += 1
            return '{"price": 10.0, "currency": "USD"}'

        monkeypatch.setattr(llm, "_call_openrouter", _once)
        html = "<html><body>Widget $10.00</body></html>"
        llm.extract(html)
        llm.extract(html)  # same html -> served from cache
        assert calls["n"] == 1


# --------------------------------------------------------------------------- #
# build_extractor — composite behaviour
# --------------------------------------------------------------------------- #
class TestBuildExtractor:
    def test_disabled_returns_base_extractor(self, monkeypatch):
        monkeypatch.setattr(registry.settings, "llm_extractor_enabled", False)
        assert registry.build_extractor("newegg.com") is registry.get_extractor("newegg.com")

    def test_deterministic_hit_skips_llm(self, monkeypatch):
        monkeypatch.setattr(registry.settings, "llm_extractor_enabled", True)

        def _boom(_html):
            raise AssertionError("LLM must not run when the deterministic price is found")

        monkeypatch.setattr(registry.llm, "extract", _boom)
        # Structured extractor reads this JSON-LD price without the LLM.
        html = (
            '<html><head><script type="application/ld+json">'
            '{"@type":"Product","offers":{"price":"59.99","priceCurrency":"USD"}}'
            '</script></head><body>x</body></html>'
        )
        result = registry.build_extractor("target.com")(html)
        assert result["price"] == 59.99

    def test_deterministic_miss_calls_llm(self, monkeypatch):
        monkeypatch.setattr(registry.settings, "llm_extractor_enabled", True)
        monkeypatch.setattr(
            registry.llm, "extract",
            lambda _html: {"price": 42.0, "currency": "USD", "stock_status": "in_stock",
                           "shipping_cost": None, "quantity": 1.0, "price_breaks": None},
        )
        # Uncovered domain + no structured data -> generic misses -> LLM recovers.
        result = registry.build_extractor("random-shop.example")("<html><body>no parseable price</body></html>")
        assert result["price"] == 42.0

    def test_unknown_domain_llm_wins_over_generic_wrong_grab(self, monkeypatch):
        # Regression: on an unknown domain generic grabs the first "$N" ($1.99
        # AppleCare add-on), which is wrong. The LLM must run FIRST and win.
        monkeypatch.setattr(registry.settings, "llm_extractor_enabled", True)
        monkeypatch.setattr(
            registry.llm, "extract",
            lambda _html: {"price": 249.0, "currency": "USD", "stock_status": "in_stock",
                           "shipping_cost": None, "quantity": 1.0, "price_breaks": None},
        )
        html = "<html><body>AppleCare $1.99/mo. AirPods Pro 2 $249.00. In stock.</body></html>"
        result = registry.build_extractor("apple.com")(html)  # apple.com is uncovered
        assert result["price"] == 249.0  # not 1.99 from generic

    def test_unknown_domain_falls_back_to_generic_when_llm_empty(self, monkeypatch):
        # If the LLM yields nothing (e.g. unavailable), generic is still the safety net.
        monkeypatch.setattr(registry.settings, "llm_extractor_enabled", True)
        monkeypatch.setattr(
            registry.llm, "extract",
            lambda _html: {"price": None, "currency": None, "stock_status": None,
                           "shipping_cost": None, "quantity": None, "price_breaks": None},
        )
        result = registry.build_extractor("apple.com")("<html><body>Only $19.99 today</body></html>")
        assert result["price"] == 19.99  # generic fallback

    def test_llm_backfills_deterministic_fields(self, monkeypatch):
        monkeypatch.setattr(registry.settings, "llm_extractor_enabled", True)
        # LLM gets the price but not stock; generic found stock from visible text.
        monkeypatch.setattr(
            registry.llm, "extract",
            lambda _html: {"price": 42.0, "currency": "USD", "stock_status": None,
                           "shipping_cost": None, "quantity": 1.0, "price_breaks": None},
        )
        result = registry.build_extractor("random-shop.example")(
            "<html><body>In stock. Buy today.</body></html>"
        )
        assert result["price"] == 42.0
        assert result["stock_status"] == "in_stock"  # backfilled from generic
