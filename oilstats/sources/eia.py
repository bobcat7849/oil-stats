"""EIA International Data API: Facet-Verifikation, Paging, Fehlerbehandlung (ADR-005)."""

from __future__ import annotations

import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from ..config import HTTP_TIMEOUT_SECONDS, KOSOVO
from ..errors import BuildError
from ..sources.owid import Country
from ._transport import decode_json, retry_on_rate_limit

# Live verifiziert am 2026-12-20: die Facet-Route der EIA-API v2 liegt unter
# /v2/international/facet/{facetId}/ (ohne das /data-Segment der Datenroute).
EIA_API_ROOT = "https://api.eia.gov/v2/international"
EIA_DATA_URL = EIA_API_ROOT + "/data/"
EIA_FACET_URL = EIA_API_ROOT + "/facet/{facet_id}/"

# Facet-Konstanten (ADR-005/ADR-006; EIA liefert nur noch den Ölimport).
EIA_PRODUCT_ID = "5"
EIA_ACTIVITY_IMPORTS = "3"
EIA_FREQUENCY = "annual"
EIA_PAGE_LENGTH = 5000
EIA_MAX_ATTEMPTS = 3
EIA_RETRY_BACKOFF_SECONDS: tuple[float, ...] = (1.0, 2.0)

EIA_METRICS = {
    "import": EIA_ACTIVITY_IMPORTS,
}


@dataclass
class EiaData:
    # metric ("import") -> country name -> {year: value in TBPD}
    series: dict[str, dict[str, dict[int, float]]] = field(default_factory=dict)
    facets: dict[str, object] = field(default_factory=dict)
    skipped_codes: list[str] = field(default_factory=list)


def _live_opener(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "oil-stats-build/1.0"})
    with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT_SECONDS) as response:
        payload = response.read()
        if isinstance(payload, str):
            return payload.encode("utf-8")
        return payload


def _facet_url(facet_id: str) -> str:
    return EIA_FACET_URL.format(facet_id=facet_id)


def _facet_curl(facet_id: str) -> str:
    return f'curl -s "{_facet_url(facet_id)}?api_key=$EIA_API_KEY"'


def _data_params(activity_id: str, offset: int = 0) -> list[tuple[str, str]]:
    return [
        ("frequency", EIA_FREQUENCY),
        ("data[]", "value"),
        ("facets[productId][]", EIA_PRODUCT_ID),
        ("facets[activityId][]", activity_id),
        ("offset", str(offset)),
        ("length", str(EIA_PAGE_LENGTH)),
    ]


def _data_url(activity_id: str, offset: int = 0, api_key: str | None = None) -> str:
    params = _data_params(activity_id, offset)
    if api_key is not None:
        params.insert(0, ("api_key", api_key))
    return f"{EIA_DATA_URL}?{urllib.parse.urlencode(params)}"


def _data_curl(activity_id: str, offset: int = 0) -> str:
    query = urllib.parse.urlencode(_data_params(activity_id, offset))
    return f'curl -s "{EIA_DATA_URL}?api_key=$EIA_API_KEY&{query}"'


class EiaClient:
    """Zugriff auf die EIA-API; Fixture-Verzeichnis ersetzt nur die Quelle."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        fixture_dir: Path | str | None = None,
        opener: Callable[[str], bytes] | None = None,
        sleep: Callable[[float], None] | None = None,
    ) -> None:
        self.fixture_dir = Path(fixture_dir) if fixture_dir is not None else None
        self.api_key = api_key
        self.opener = opener
        self._sleep = sleep

        if self.fixture_dir is not None:
            if not self.fixture_dir.is_dir():
                raise BuildError(
                    f"EIA-Fixture-Verzeichnis nicht gefunden: {self.fixture_dir}"
                )
        else:
            if not self.api_key:
                raise BuildError(
                    "EIA_API_KEY fehlt in der Umgebung (C-006). Der Live-Modus benötigt "
                    "die Umgebungsvariable EIA_API_KEY; für Offline-Läufe --eia-fixture-dir nutzen."
                )

    # --- Transport -------------------------------------------------------
    def _fixture_bytes(self, filename: str) -> bytes:
        if self.fixture_dir is None:
            raise BuildError("EIA-Fixture-Pfad fehlt.")
        path = self.fixture_dir / filename
        try:
            return path.read_bytes()
        except FileNotFoundError as exc:
            raise BuildError(f"EIA-Fixture fehlt: {path}") from exc
        except OSError as exc:
            raise BuildError(f"EIA-Fixture nicht lesbar ({path}): {exc}") from exc

    def _request_live(self, url: str, curl_hint: str) -> bytes:
        opener = self.opener or _live_opener

        def request() -> bytes:
            payload = opener(url)
            if isinstance(payload, str):
                return payload.encode("utf-8")
            return payload

        try:
            return retry_on_rate_limit(
                request,
                source="EIA",
                max_attempts=EIA_MAX_ATTEMPTS,
                backoff=EIA_RETRY_BACKOFF_SECONDS,
                hint=f"Nachprüfen: {curl_hint}",
                sleep=self._sleep,
            )
        except urllib.error.HTTPError as exc:
            raise BuildError(
                f"EIA-API antwortet mit HTTP {exc.code}. Nachprüfen: {curl_hint}"
            ) from exc
        except urllib.error.URLError as exc:
            raise BuildError(
                f"EIA-API nicht erreichbar ({exc.reason}). Nachprüfen: {curl_hint}"
            ) from exc
        except OSError as exc:
            raise BuildError(
                f"EIA-API nicht erreichbar ({exc}). Nachprüfen: {curl_hint}"
            ) from exc

    def _load_payload(
        self, *, fixture_name: str, live_url: str, curl_hint: str
    ) -> object:
        if self.fixture_dir is not None:
            payload = self._fixture_bytes(fixture_name)
        else:
            payload = self._request_live(live_url, curl_hint)
        return decode_json(payload, source="EIA", context=fixture_name)

    # --- Facets ----------------------------------------------------------
    def _facet_entries(self, facet_id: str) -> list[tuple[str, str]]:
        if self.fixture_dir is not None:
            live_url = ""
        else:
            live_url = f"{_facet_url(facet_id)}?{urllib.parse.urlencode([('api_key', self.api_key or '')])}"
        payload = self._load_payload(
            fixture_name=f"facet-{facet_id}.json",
            live_url=live_url,
            curl_hint=_facet_curl(facet_id),
        )
        if not isinstance(payload, dict):
            raise BuildError(
                f"EIA-Facet-Antwort fehlerhaft für Facet '{facet_id}'; "
                f"Nachprüfen: {_facet_curl(facet_id)}"
            )
        response = payload.get("response")
        if not isinstance(response, dict):
            raise BuildError(
                f"EIA-Facet-Antwort fehlerhaft für Facet '{facet_id}'; "
                f"Nachprüfen: {_facet_curl(facet_id)}"
            )
        facets = response.get("facets")
        if not isinstance(facets, list):
            raise BuildError(
                f"EIA-Facet-Antwort fehlerhaft für Facet '{facet_id}'; "
                f"Nachprüfen: {_facet_curl(facet_id)}"
            )

        entries: list[tuple[str, str]] = []
        for item in facets:
            if isinstance(item, dict) and "id" in item:
                entries.append((str(item["id"]), str(item.get("name", ""))))
            elif isinstance(item, dict) and isinstance(item.get("facets"), list):
                for nested in item["facets"]:
                    if isinstance(nested, dict) and "id" in nested:
                        entries.append((str(nested["id"]), str(nested.get("name", ""))))
        if not entries:
            raise BuildError(
                f"EIA-Facet-Liste leer für Facet '{facet_id}'; "
                f"Nachprüfen: {_facet_curl(facet_id)}"
            )
        return entries

    def _require_facet(
        self,
        facet_id: str,
        expected: str,
        label: str,
        entries: Sequence[tuple[str, str]],
    ) -> None:
        ids = [entry_id for entry_id, _ in entries]
        if expected in ids:
            return
        found = ", ".join(
            f"'{entry_id}'" + (f" ({name})" if name else "")
            for entry_id, name in entries
        )
        raise BuildError(
            f"EIA-Facet-Prüfung fehlgeschlagen (Facet '{facet_id}'): erwarteter Wert "
            f"'{expected}' ({label}) nicht in der Facet-Liste. Gefundene Werte: {found}. "
            f"Nachprüfen: {_facet_curl(facet_id)}"
        )

    def verify_facets(self) -> dict[str, object]:
        product_entries = self._facet_entries("productId")
        self._require_facet(
            "productId", EIA_PRODUCT_ID, "Petroleum and other liquids", product_entries
        )
        activity_entries = self._facet_entries("activityId")
        self._require_facet(
            "activityId", EIA_ACTIVITY_IMPORTS, "Imports", activity_entries
        )
        return {
            "productId": EIA_PRODUCT_ID,
            "activityId": {
                "import": EIA_ACTIVITY_IMPORTS,
            },
        }

    # --- Daten -----------------------------------------------------------
    def _fetch_rows(self, metric: str) -> list[dict[str, object]]:
        if metric not in EIA_METRICS:
            raise BuildError(f"Unbekannte EIA-Metrik: {metric}")
        activity_id = EIA_METRICS[metric]
        offset = 0
        rows: list[dict[str, object]] = []
        for _page in range(200):  # Sicherheitsgrenze gegen Endlosschleifen
            if self.fixture_dir is not None:
                fixture_name = (
                    f"data-{metric}.json"
                    if offset == 0
                    else f"data-{metric}-offset{offset}.json"
                )
                live_url = ""
            else:
                fixture_name = ""
                live_url = _data_url(activity_id, offset, self.api_key)
            payload = self._load_payload(
                fixture_name=fixture_name,
                live_url=live_url,
                curl_hint=_data_curl(activity_id, offset),
            )
            if not isinstance(payload, dict):
                raise BuildError(
                    f"EIA-Antwort fehlerhaft ({metric}, offset {offset}). "
                    f"Nachprüfen: {_data_curl(EIA_METRICS[metric], offset)}"
                )
            response = payload.get("response")
            if not isinstance(response, dict) or not isinstance(
                response.get("data"), list
            ):
                raise BuildError(
                    f"EIA-Antwort fehlerhaft ({metric}, offset {offset}): response.data fehlt. "
                    f"Nachprüfen: {_data_curl(EIA_METRICS[metric], offset)}"
                )
            page_rows = response["data"]
            if offset == 0 and len(page_rows) == 0:
                raise BuildError(
                    f"EIA-Datenabfrage leer ({metric}, activityId '{EIA_METRICS[metric]}', "
                    f"productId '{EIA_PRODUCT_ID}', offset {offset}): rows: []. "
                    f"Nachprüfen: {_data_curl(EIA_METRICS[metric], offset)}"
                )
            if len(page_rows) == 0:
                break
            rows.extend(page_rows)
            offset += len(page_rows)

            total_raw = response.get("total")
            if total_raw is None:
                if len(page_rows) < EIA_PAGE_LENGTH:
                    break
                continue
            try:
                total = int(str(total_raw))
            except ValueError as exc:
                raise BuildError(
                    f"EIA-Antwort fehlerhaft ({metric}): ungültiges total {total_raw!r}."
                ) from exc
            if offset >= total:
                break
        else:
            raise BuildError(
                f"EIA-Paging überschreitet die Sicherheitsgrenze ({metric}); "
                f"Nachprüfen: {_data_curl(activity_id)}"
            )
        return rows

    def _country_map(self, countries: Iterable[Country]) -> dict[str, str]:
        mapping: dict[str, str] = {}
        available = {country.name for country in countries}
        for country in countries:
            if country.is_region:
                continue
            if country.iso_code:
                mapping.setdefault(country.iso_code, country.name)
        if KOSOVO["name"] in available:
            mapping[str(KOSOVO["eia_country_code"])] = str(KOSOVO["name"])
        return mapping

    def _series_for_metric(
        self,
        metric: str,
        country_map: dict[str, str],
        skipped: set[str],
    ) -> dict[str, dict[int, float]]:
        rows = self._fetch_rows(metric)
        series: dict[str, dict[int, float]] = {}
        for row in rows:
            if not isinstance(row, dict):
                raise BuildError(
                    f"EIA-Antwort fehlerhaft ({metric}): Zeile ist kein Objekt."
                )
            period_raw = row.get("period")
            try:
                year = int(str(period_raw).strip()[:4])
            except (TypeError, ValueError) as exc:
                raise BuildError(
                    f"EIA-Antwort fehlerhaft ({metric}): ungültige period {period_raw!r}."
                ) from exc
            raw_value = row.get("value")
            if raw_value is None or str(raw_value).strip() == "":
                continue
            value_text = str(raw_value).strip()
            if value_text.lower() in {"na", "nan", "null"}:
                continue
            try:
                value = float(value_text)
            except ValueError as exc:
                raise BuildError(
                    f"EIA-Antwort fehlerhaft ({metric}): ungültiger Wert {raw_value!r} "
                    f"für {year}."
                ) from exc
            code = str(row.get("countryRegionId") or "").strip()
            if not code:
                raise BuildError(
                    f"EIA-Antwort fehlerhaft ({metric}): countryRegionId fehlt in Zeile für {year}."
                )
            mapped = country_map.get(code)
            if mapped is None:
                skipped.add(code)
                continue
            series.setdefault(mapped, {})[year] = value
        return series

    def fetch_all(self, countries: Iterable[Country]) -> EiaData:
        countries_list = list(countries)
        facets = self.verify_facets()
        country_map = self._country_map(countries_list)
        skipped: set[str] = set()
        series: dict[str, dict[str, dict[int, float]]] = {}
        for metric in EIA_METRICS:
            series[metric] = self._series_for_metric(metric, country_map, skipped)
        return EiaData(
            series=series,
            facets=facets,
            skipped_codes=sorted(skipped),
        )


def fetch_eia(
    countries: Sequence[Country],
    *,
    api_key: str | None = None,
    fixture_dir: Path | str | None = None,
    opener: Callable[[str], bytes] | None = None,
    sleep: Callable[[float], None] | None = None,
) -> EiaData:
    client = EiaClient(
        api_key=api_key,
        fixture_dir=fixture_dir,
        opener=opener,
        sleep=sleep,
    )
    return client.fetch_all(countries)
