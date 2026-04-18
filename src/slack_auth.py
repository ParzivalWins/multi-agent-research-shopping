from __future__ import annotations

import hashlib
import hmac
import time
from typing import Mapping, Optional


def verify_slack_request(
    *,
    signing_secret: Optional[str],
    headers: Mapping[str, str],
    body: bytes,
    tolerance_seconds: int = 300,
) -> bool:
    """Validate a Slack-signed request.

    If no signing secret is configured, verification is skipped so local tests
    and bootstrapping flows can still run.
    """
    if not signing_secret:
        return True

    timestamp = headers.get("x-slack-request-timestamp", "")
    signature = headers.get("x-slack-signature", "")
    if not timestamp or not signature:
        return False

    try:
        request_ts = int(timestamp)
    except ValueError:
        return False

    if abs(time.time() - request_ts) > tolerance_seconds:
        return False

    base = f"v0:{timestamp}:{body.decode('utf-8')}".encode("utf-8")
    expected = "v0=" + hmac.new(
        signing_secret.encode("utf-8"),
        base,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)
