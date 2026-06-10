"""Tests for proxy.proxy_builder — Torch Labs proxy URL construction."""

from proxy.proxy_builder import build_isp_proxy, build_rotating_proxy, build_sticky_proxy


class TestBuildRotatingProxy:
    def test_basic_no_geo(self):
        url = build_rotating_proxy("user1", "pass1")
        assert url.startswith("http://user1:pass1@")
        assert "country-" not in url

    def test_with_geo(self):
        url = build_rotating_proxy("user1", "pass1", country="US")
        assert "country-US" in url

    def test_geo_uppercased(self):
        url = build_rotating_proxy("user1", "pass1", country="gb")
        assert "country-GB" in url

    def test_password_url_encoded(self):
        url = build_rotating_proxy("user1", "p@ss:w0rd!")
        # @ and : should be encoded in the password portion
        assert "p%40ss%3Aw0rd%21" in url

    def test_uses_residential_host(self):
        url = build_rotating_proxy("user1", "pass1")
        assert "resi.torchlabs.xyz" in url or "localhost" in url


class TestBuildStickyProxy:
    def test_returns_tuple(self):
        result = build_sticky_proxy("user1", "pass1")
        assert isinstance(result, tuple)
        assert len(result) == 2

    def test_session_id_generated(self):
        url, sid = build_sticky_proxy("user1", "pass1")
        assert len(sid) == 8  # secrets.token_hex(4) = 8 hex chars
        assert f"session-{sid}" in url

    def test_reuses_provided_session_id(self):
        url, sid = build_sticky_proxy("user1", "pass1", session_id="abcd1234")
        assert sid == "abcd1234"
        assert "session-abcd1234" in url

    def test_with_geo_and_session(self):
        url, sid = build_sticky_proxy("user1", "pass1", country="US", session_id="abc12345")
        assert "country-US" in url
        assert "session-abc12345" in url
        # Country should come before session in the URL
        assert url.index("country-US") < url.index("session-abc12345")

    def test_password_url_encoded(self):
        url, _ = build_sticky_proxy("user1", "p@ss!")
        assert "p%40ss%21" in url


class TestBuildIspProxy:
    def test_basic(self):
        url = build_isp_proxy("user1", "pass1")
        assert url.startswith("http://user1:pass1@")
        # Should use ISP host, not residential
        assert "isp" in url.lower() or "localhost" in url

    def test_password_url_encoded(self):
        url = build_isp_proxy("user1", "p@ss!")
        assert "p%40ss%21" in url
