"""Captures the HTTP exchanges of a ``requests`` session for the evidence.

Imported by Robot (keyword ``Capture HTTP Evidence``) and by EvidenceListener, which owns the
lifecycle: ``start`` before each test, ``take`` after each step, ``stop`` before the cleanup.

It uses the response hook that ``requests`` offers per session, so nothing changes for other
code that uses the library. The hook runs once per ``Session.send``: retries made by urllib3
inside a call are not visible, only the final response is.
"""

from __future__ import annotations

import json
import threading

import requests
from robot.api.deco import keyword

from evidence.masking import mask

__all__ = ["capture_http_evidence"]  # the only Robot keyword of this module

HTTP_BODY_LIMIT = 1500
_state = threading.local()


@keyword("Capture HTTP Evidence")
def capture_http_evidence(session: requests.Session) -> None:
    """Records every exchange of ``session`` (masked) in the evidence of the running test.

    Does nothing when EvidenceListener is not active."""
    if _on_response not in session.hooks["response"]:
        session.hooks["response"].append(_on_response)


def start() -> None:
    """Starts an empty capture in the current thread."""
    _state.sink = []


def take() -> list[str]:
    """Returns the exchanges captured since the last call and starts over."""
    captured = list(getattr(_state, "sink", None) or [])
    _state.sink = []
    return captured


def stop() -> None:
    """Ignores the exchanges from now on."""
    _state.sink = None


def _on_response(response: requests.Response, **_kwargs) -> None:
    try:
        _record(response.request, response)
    except Exception:  # noqa: BLE001 - evidence must never break a request
        pass


def _record(request: requests.PreparedRequest, response: requests.Response) -> None:
    sink = getattr(_state, "sink", None)
    if sink is None:
        return
    body = request.body.decode("utf-8", "replace") if isinstance(request.body, bytes) else (request.body or "")
    try:  # requests escapes non-ASCII characters in JSON bodies (á); show them readable
        body = json.dumps(json.loads(body), ensure_ascii=False)
    except ValueError:
        pass
    text = f"{request.method} {request.url} -> HTTP {response.status_code}"
    if body:
        text += f"\nRequest: {body[:HTTP_BODY_LIMIT]}"
    text += f"\nResponse: {response.text[:HTTP_BODY_LIMIT]}"
    sink.append(mask(text))
