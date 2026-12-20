"""Interaction with the asynchronous rotation service (Rust, actix-web + tokio).

The main service only asks for a rotation and returns at once; the async service waits 5–10 seconds,
computes new angles from the previous ones and sends them back with PUT /services/{id}/rotation.
The async service never touches the database directly.
"""
import json
import logging
import urllib.error
import urllib.request

from core.config import ASYNC_SERVICE_URL

log = logging.getLogger(__name__)
REQUEST_TIMEOUT_SECONDS = 3


def request_rotation(signature_id: int, rotation_x: float, rotation_y: float) -> None:
    """POST {ASYNC_SERVICE_URL}/rotate. Runs as a background task after the feed response is sent."""
    body = json.dumps({"id": signature_id, "rotation_x": rotation_x, "rotation_y": rotation_y}).encode()
    request = urllib.request.Request(f"{ASYNC_SERVICE_URL.rstrip('/')}/rotate", data=body, method="POST",
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            log.info("Async rotation of service %s accepted: %s", signature_id, response.read(200))
    except (urllib.error.URLError, TimeoutError, OSError):
        # The feed must keep working when the async service is down: the model just keeps its position.
        log.warning("Async rotation service is unavailable at %s", ASYNC_SERVICE_URL, exc_info=True)
