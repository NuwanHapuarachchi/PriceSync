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
        assert "country-US" in proxy.username
        assert proxy.playwright_dict["username"] == "user1-country-US"

    def test_geo_uppercased(self):
        proxy = build_rotating_proxy("user1", "pass1", country="gb")
        assert "country-GB" in proxy.username

    def test_password_url_encoded(self):
        url = build_rotating_proxy("user1", "p@ss:w0rd!").url
        # @ and : should be encoded in the password portion
        assert "p%40ss%3Aw0rd%21" in url

    def test_uses_residential_host(self):
        url = build_rotating_proxy("user1", "pass1").url
        assert "resi.torchlabs.xyz" in url or "localhost" in url


class TestBuildStickyProxy:
    def test_returns_tuple(self):
        result = build_sticky_proxy("user1", "pass1")
        assert isinstance(result, tuple)
        assert len(result) == 2

    def test_session_id_generated(self):
        proxy, sid = build_sticky_proxy("user1", "pass1")
        assert len(sid) == 8  # secrets.token_hex(4) = 8 hex chars
        assert f"session-{sid}" in proxy.username

    def test_reuses_provided_session_id(self):
        proxy, sid = build_sticky_proxy("user1", "pass1", session_id="abcd1234")
        assert sid == "abcd1234"
        assert "session-abcd1234" in proxy.username

    def test_with_geo_and_session(self):
        proxy, sid = build_sticky_proxy("user1", "pass1", country="US", session_id="abc12345")
        assert "country-US" in proxy.username
        assert "session-abc12345" in proxy.username
        # Country should come before session in the URL
        assert proxy.username.index("country-US") < proxy.username.index("session-abc12345")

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
