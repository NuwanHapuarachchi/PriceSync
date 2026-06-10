"""Tests for extractors.registry — domain-to-extractor mapping."""

from extractors.registry import get_extractor
from extractors import amazon, bestbuy, generic, mouser, newegg


class TestGetExtractor:
    def test_newegg(self):
        assert get_extractor("newegg.com") is newegg.extract

    def test_amazon(self):
        assert get_extractor("amazon.com") is amazon.extract

    def test_bestbuy(self):
        assert get_extractor("bestbuy.com") is bestbuy.extract

    def test_mouser(self):
        assert get_extractor("mouser.com") is mouser.extract

    def test_unknown_domain_uses_generic(self):
        assert get_extractor("unknownshop.com") is generic.extract

    def test_empty_domain_uses_generic(self):
        assert get_extractor("") is generic.extract

    def test_similar_domain_not_matched(self):
        # www.newegg.com would NOT match because registry uses exact keys
        assert get_extractor("www.newegg.com") is generic.extract
