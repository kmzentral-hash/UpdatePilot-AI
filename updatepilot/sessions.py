"""Bounded, server-side local browser sessions."""

import secrets
from threading import RLock
from time import monotonic

COOKIE_NAME = "updatepilot_session"
IDLE_TIMEOUT = 1800
ABSOLUTE_TIMEOUT = 43200
MAX_SESSIONS = 16


class SessionStore:
    def __init__(self):
        self._sessions = {}
        self._lock = RLock()

    def _prune(self, now):
        expired = [
            key
            for key, (created, active) in self._sessions.items()
            if now - active >= IDLE_TIMEOUT or now - created >= ABSOLUTE_TIMEOUT
        ]

        for key in expired:
            self._sessions.pop(key, None)

    def create(self):
        with self._lock:
            now = monotonic()
            self._prune(now)

            if len(self._sessions) >= MAX_SESSIONS:
                oldest = min(
                    self._sessions,
                    key=lambda key: self._sessions[key][1],
                )
                del self._sessions[oldest]

            token = secrets.token_urlsafe(32)
            self._sessions[token] = (now, now)
            return token

    def valid(self, token, *, touch=True):
        if not token:
            return False

        with self._lock:
            now = monotonic()
            self._prune(now)

            session = self._sessions.get(token)

            if session is None:
                return False

            if touch:
                self._sessions[token] = (session[0], now)

            return True

    def revoke(self, token):
        with self._lock:
            self._sessions.pop(token, None)
