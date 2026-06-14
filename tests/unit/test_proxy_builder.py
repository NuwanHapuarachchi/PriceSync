"""Tests for proxy.proxy_builder — Torch Labs proxy URL construction."""

from proxy.proxy_builder import build_isp_proxy, build_rotating_proxy, build_sticky_proxy


class TestBuildRotatingProxy:
    def test_basic_no_geo(self):
        proxy = build_rotating_proxy("user1", "pass1")
        url = proxy.url
        assert url.startswith("http://user1:pass1@")
        assert "country-" not in url

    def test_with_geo(self):
        proxy = build_rotating_proxy("user1", "pass1", country="US")
        assert proxy.username == "user1"
        assert proxy.password == "pass1-country-us"
        assert proxy.playwright_dict["password"] == "pass1-country-us"

    def test_geo_uppercased(self):
        proxy = build_rotating_proxy("user1", "pass1", country="gb")
        assert "country-gb" in proxy.password

    def test_password_url_encoded(self):
        url = build_rotating_proxy("user1", "p@ss:w0rd!").url
        # @ and : should be encoded in the password portion
        assert "p%40ss%3Aw0rd%21" in url

    def test_uses_residential_host(self):
        url = build_rotating_proxy("user1", "pass1").url
        assert "nsstandard.x.proxiess.com:9000" in url or "localhost" in url

    def test_uses_asia_gateway_for_asia_country(self):
        proxy = build_rotating_proxy("user1", "pass1", country="SG")
        assert proxy.server == "nsstandardasia.x.proxiess.com:9002"

    def test_uses_eu_gateway_for_eu_country(self):
        proxy = build_rotating_proxy("user1", "pass1", country="DE")
        assert proxy.server == "nsstandardeu.x.proxiess.com:9001"


class TestBuildStickyProxy:
    def test_returns_tuple(self):
        result = build_sticky_proxy("user1", "pass1")
        assert isinstance(result, tuple)
        assert len(result) == 2

    def test_session_id_generated(self):
        proxy, sid = build_sticky_proxy("user1", "pass1")
        assert len(sid) == 8  # secrets.token_hex(4) = 8 hex chars
        assert f"_session-{sid}" in proxy.password

    def test_reuses_provided_session_id(self):
        proxy, sid = build_sticky_proxy("user1", "pass1", session_id="abcd1234")
        assert sid == "abcd1234"
        assert "_session-abcd1234" in proxy.password

    def test_with_geo_and_session(self):
        proxy, sid = build_sticky_proxy("user1", "pass1", country="US", session_id="abc12345")
        assert sid == "abc12345"
        assert proxy.username == "user1"
        assert proxy.password == "pass1-country-us_session-abc12345"
        # Country should come before session in the password
        assert proxy.password.index("country-us") < proxy.password.index("session-abc12345")

    def test_password_url_encoded(self):
        proxy, _ = build_sticky_proxy("user1", "p@ss!")
        url = proxy.url
        assert "p%40ss%21" in url


class TestBuildIspProxy:
    def test_basic(self):
        proxy = build_isp_proxy("user1", "pass1")
        url = proxy.url
        assert url.startswith("http://user1:pass1@")
        # Should use ISP host, not residential
        assert "isp" in url.lower() or "localhost" in url

    def test_password_url_encoded(self):
        url = build_isp_proxy("user1", "p@ss!").url
        assert "p%40ss%21" in url
