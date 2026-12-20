"""Gemeinsame HTTP-Transport-Helfer: JSON-Decode, 429- und Timeout-Backoff."""

from __future__ import annotations

import json
import time
import urllib.error
from collections.abc import Callable, Sequence

from ..errors import BuildError


def decode_json(
    payload: object, *, source: str, context: str, hint: str = ""
) -> object:
    try:
        text = payload.decode("utf-8") if isinstance(payload, bytes) else str(payload)
        return json.loads(text)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        suffix = f". {hint}" if hint else ""
        raise BuildError(
            f"{source}-Antwort fehlerhaft ({context}): kein gültiges JSON ({exc}){suffix}"
        ) from exc


def _is_transient(exc: BaseException) -> bool:
    # Transiente Transportfehler: Timeout beim Lesen/Verbinden (live verifiziert
    # im siebten Live-Build 2026-12-20, Lesezeit 60 s überschritten). HTTP 429
    # und andere HTTP-Statuscodes laufen über den eigenen Pfad.
    if isinstance(exc, TimeoutError):
        return True
    if isinstance(exc, urllib.error.URLError):
        reason = exc.reason
        return isinstance(reason, TimeoutError)
    return False


def retry_on_rate_limit(
    request: Callable[[], bytes],
    *,
    source: str,
    max_attempts: int,
    backoff: Sequence[float],
    hint: str,
    sleep: Callable[[float], None] | None = None,
) -> bytes:
    for attempt in range(max_attempts):
        try:
            return request()
        except urllib.error.HTTPError as exc:
            if exc.code != 429:
                raise
            if attempt < max_attempts - 1:
                delay = backoff[min(attempt, len(backoff) - 1)]
                sleep_fn = sleep or time.sleep
                sleep_fn(delay)
                continue
            raise BuildError(
                f"{source}-API antwortet auch nach {max_attempts} Versuchen mit "
                f"HTTP 429 (Rate-Limit). {hint}"
            ) from exc
        except (TimeoutError, urllib.error.URLError) as exc:
            if not _is_transient(exc):
                raise
            if attempt < max_attempts - 1:
                delay = backoff[min(attempt, len(backoff) - 1)]
                sleep_fn = sleep or time.sleep
                sleep_fn(delay)
                continue
            raise BuildError(
                f"{source}-API nicht erreichbar auch nach {max_attempts} "
                f"Versuchen (transienter Timeout). {hint}"
            ) from exc
    raise BuildError(
        f"{source}-API antwortet auch nach {max_attempts} Versuchen mit "
        f"HTTP 429 (Rate-Limit). {hint}"
    )
