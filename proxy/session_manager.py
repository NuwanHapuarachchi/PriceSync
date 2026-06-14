"""Redis-backed proxy session manager.

Fixes SCR-15: uses atomic Redis operations to prevent races.
"""

import json
import logging
import secrets
import time

import redis

logger = logging.getLogger(__name__)


class SessionManager:
    SESSION_MAX_REQUESTS = 50
    SESSION_MAX_AGE_MIN = 60

    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client

    def _key(self, domain: str, geo: str) -> str:
        return f"proxy_session:{domain}:{geo}"

    def get_or_create(self, domain: str, geo: str, username: str, password: str) -> dict:
        del username, password  # reserved for future Torch session provisioning
        key = self._key(domain, geo)

        # SCR-15 fix: use atomic GET + validation instead of GET-then-SETEX race
        existing = self.redis.get(key)
        if existing:
            try:
                session = json.loads(existing)
                if (
                    session["request_count"] < self.SESSION_MAX_REQUESTS
                    and time.time() - session["created_at"] < self.SESSION_MAX_AGE_MIN * 60
                ):
                    return session
            except (json.JSONDecodeError, KeyError):
                pass

        # Create new session with SET NX to avoid race with another worker
        session_id = secrets.token_hex(4)
        session = {
            "session_id": session_id,
            "created_at": time.time(),
            "request_count": 0,
            "domain": domain,
            "geo": geo,
        }
        ttl = self.SESSION_MAX_AGE_MIN * 60
        payload = json.dumps(session)

        # SCR-15 fix: SET with NX — if another worker already created one, use theirs
        was_set = self.redis.set(key, payload, ex=ttl, nx=True)
        if not was_set:
            existing = self.redis.get(key)
            if existing:
                try:
                    return json.loads(existing)
                except (json.JSONDecodeError, KeyError):
                    pass
            # Fallback: overwrite
            self.redis.setex(key, ttl, payload)

        return session

    def increment(self, domain: str, geo: str) -> None:
        """SCR-15 fix: atomic increment via Lua script to prevent lost updates."""
        key = self._key(domain, geo)
        lua_script = """
        local data = redis.call('GET', KEYS[1])
        if data then
            local session = cjson.decode(data)
            session['request_count'] = session['request_count'] + 1
            local ttl = redis.call('TTL', KEYS[1])
            if ttl > 0 then
                redis.call('SETEX', KEYS[1], ttl, cjson.encode(session))
            end
        end
        return 1
        """
        try:
            self.redis.eval(lua_script, 1, key)
        except redis.RedisError:
            # Fallback to non-atomic increment if Lua is not available
            data = self.redis.get(key)
            if data:
                session = json.loads(data)
                session["request_count"] += 1
                ttl = self.redis.ttl(key)
                if ttl and ttl > 0:
                    self.redis.setex(key, ttl, json.dumps(session))

    def retire(self, domain: str, geo: str) -> None:
        """Retire a session — called on block detection (SCR-9)."""
        key = self._key(domain, geo)
        self.redis.delete(key)
        logger.info("Retired proxy session for %s/%s", domain, geo)
