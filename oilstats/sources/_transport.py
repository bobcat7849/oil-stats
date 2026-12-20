"""Gemeinsame HTTP-Transport-Helfer: JSON-Decode und 429-Backoff."""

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
    raise BuildError(
        f"{source}-API antwortet auch nach {max_attempts} Versuchen mit "
        f"HTTP 429 (Rate-Limit). {hint}"
    )
