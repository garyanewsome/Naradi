"""Single-password session auth. Naradi is a personal, single-user app —
there's no account system, just one shared password gating access, backed
by a signed cookie so the browser doesn't have to keep resending it.

Deliberately app-level rather than enforced at the Traefik Ingress: Naradi
is also reachable via a NodePort (see k8s/naradi-api.yaml) so phones/tablets
on the LAN can hit it by bare IP:port with no DNS/hosts setup, and a
NodePort routes straight to the pod, bypassing Traefik and any
ingress-level middleware entirely. Checking auth inside the app itself
covers both paths with one implementation instead of two.
"""

import hmac
import time
from hashlib import sha256

from app.config import AUTH_PASSWORD, SESSION_SECRET

COOKIE_NAME = "naradi_session"
SESSION_LIFETIME_SECONDS = 90 * 24 * 60 * 60  # 90 days — a phone shouldn't need re-login every visit


# Wrong passwords allowed in the window, from everyone together: there is one
# user, and addresses behind a proxy are not to be trusted.
LOGIN_TRIES, LOGIN_WINDOW_SECONDS = 5, 300
_failed_logins: list[float] = []


def login_wait() -> int:
    """Seconds until another password may be tried, or 0."""
    now = time.monotonic()
    _failed_logins[:] = [at for at in _failed_logins if now - at < LOGIN_WINDOW_SECONDS]
    if len(_failed_logins) < LOGIN_TRIES:
        return 0
    return int(LOGIN_WINDOW_SECONDS - (now - _failed_logins[0])) + 1


def record_failed_login() -> None:
    _failed_logins.append(time.monotonic())


def clear_failed_logins() -> None:
    _failed_logins.clear()


def _sign(expiry: str) -> str:
    return hmac.new(SESSION_SECRET.encode(), expiry.encode(), sha256).hexdigest()


def check_password(password: str) -> bool:
    return hmac.compare_digest(password, AUTH_PASSWORD)


def create_session_token() -> str:
    expiry = str(int(time.time()) + SESSION_LIFETIME_SECONDS)
    return f"{expiry}.{_sign(expiry)}"


def verify_session_token(token: str | None) -> bool:
    if not token or "." not in token:
        return False
    expiry, signature = token.split(".", 1)
    if not hmac.compare_digest(signature, _sign(expiry)):
        return False
    return int(expiry) > time.time()
