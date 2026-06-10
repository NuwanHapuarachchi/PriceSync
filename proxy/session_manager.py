import json
import secrets
import time

import redis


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
        existing = self.redis.get(key)
        if existing:
            session = json.loads(existing)
            if (
                session["request_count"] < self.SESSION_MAX_REQUESTS
                and time.time() - session["created_at"] < self.SESSION_MAX_AGE_MIN * 60
            ):
                return session

        session_id = secrets.token_hex(4)
        session = {
            "session_id": session_id,
            "created_at": time.time(),
            "request_count": 0,
            "domain": domain,
            "geo": geo,
        }
        self.redis.setex(key, self.SESSION_MAX_AGE_MIN * 60, json.dumps(session))
        return session

    def increment(self, domain: str, geo: str) -> None:
        key = self._key(domain, geo)
        data = self.redis.get(key)
        if data:
            session = json.loads(data)
            session["request_count"] += 1
            ttl = self.redis.ttl(key)
            self.redis.setex(key, max(ttl, 1), json.dumps(session))

    def retire(self, domain: str, geo: str) -> None:
        self.redis.delete(self._key(domain, geo))
