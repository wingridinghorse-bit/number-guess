"""Who is signed in? Checks the header the platform adds to requests from signed-in people.

    from sign_in import signed_in_user
    user = signed_in_user(request_headers)   # "3f2a9c1e-..." or None

The ID is random and belongs to this app only: the same person has another one
in every other app. The platform does not share names or email addresses.

To sign people in, link to   /__platform/login?return_to=/page
To sign them out, post to    /__platform/logout

Always go through signed_in_user. Never trust the header without checking it.
"""

from __future__ import annotations

import logging
import os

import jwt

log = logging.getLogger("sign-in")

HEADER = "X-Platform-Identity"
# The platform sets these when it starts the app. On your own computer they are missing, and nobody is signed in.
APP_ID = os.environ.get("PLATFORM_APP_ID", "")
ISSUER = os.environ.get("PLATFORM_IDENTITY_ISSUER", "")
_KEYS = os.environ.get("PLATFORM_IDENTITY_KEYS", "")
KEYS = {key.key_id: key for key in jwt.PyJWKSet.from_json(_KEYS).keys} if _KEYS else {}

AVAILABLE = bool(APP_ID and ISSUER and KEYS)


def signed_in_user(headers) -> str | None:
    """The signed-in person's ID in this app, or None if nobody is signed in or the header is not genuine."""
    token = headers.get(HEADER)
    if not token or not AVAILABLE:
        return None
    try:
        key = KEYS[jwt.get_unverified_header(token)["kid"]]
        claims = jwt.decode(
            token,
            key,
            algorithms=["EdDSA"],  # never let the token choose
            audience=APP_ID,  # made for this app, not another one
            issuer=ISSUER,
            leeway=10,  # seconds the two clocks may differ
            options={"require": ["exp", "iat", "aud", "iss", "sub"]},
        )
    except (jwt.PyJWTError, KeyError):
        log.warning("refused an identity header that is not genuine or has expired")
        return None
    return claims["sub"]
