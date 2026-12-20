"""UN Comtrade Subscription-Data-API: Ölimport/-export HS 2709 (ADR-006)."""

from __future__ import annotations

import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from ..config import HTTP_TIMEOUT_SECONDS, KG_PER_TONNE, KOSOVO, LIVE_USER_AGENT
from ..errors import BuildError
from ..sources.owid import Country
from ._transport import decode_json, retry_on_rate_limit

# Live verifiziert am 2026-12-20 an der keylosen Public-Preview-Route (Export):
# https://comtradeapi.un.org/public/v1/preview/C/A/HS
# Subscription-Route mit Key (ADR-006, beim ersten Live-Build je Flow zu bestätigen).
COMTRADE_API_ROOT = "https://comtradeapi.un.org"
COMTRADE_DATA_PATH = "/data/v1/get/C/A/HS"
COMTRADE_PREVIEW_PATH = "/public/v1/preview/C/A/HS"
COMTRADE_HS_CODE = "2709"
COMTRADE_PARTNER_CODE = "0"
COMTRADE_REPORTER_CODE = "all"
COMTRADE_FLOWS = {
    "import": "M",
    "export": "X",
}
COMTRADE_MAX_ATTEMPTS = 3
COMTRADE_RETRY_BACKOFF_SECONDS: tuple[float, ...] = (1.0, 2.0)
COMTRADE_PREFLIGHT_FIELDS = ("refYear", "reporterISO", "netWgt", "isAggregate")
# ADR-006: HS-Annualreihen ab 1988 (HS-88, unstats.un.org).
COMTRADE_MIN_YEAR = 1988


@dataclass
class ComtradeData:
    # metric ("import"/"export") -> country name -> {year: value in tonnes (t)}
    series: dict[str, dict[str, dict[int, float]]] = field(default_factory=dict)
    route: str = COMTRADE_DATA_PATH
    hs_code: str = COMTRADE_HS_CODE
    partner_code: str = COMTRADE_PARTNER_CODE
    reporter_code: str = COMTRADE_REPORTER_CODE
    flow_codes: dict[str, str] = field(default_factory=lambda: dict(COMTRADE_FLOWS))
    skipped_iso_codes: dict[str, list[str]] = field(default_factory=dict)
    skipped_missing_netwgt: dict[str, int] = field(default_factory=dict)


def _preview_params(flow_code: str, year: int | None) -> list[tuple[str, str]]:
    return [
        ("reporterCode", COMTRADE_REPORTER_CODE),
        ("period", str(year) if year is not None else "<jahr>"),
        ("partnerCode", COMTRADE_PARTNER_CODE),
        ("cmdCode", COMTRADE_HS_CODE),
        ("flowCode", flow_code),
    ]


def _preview_curl(flow_code: str, year: int | None) -> str:
    query = urllib.parse.urlencode(_preview_params(flow_code, year))
    return f'curl -s "{COMTRADE_API_ROOT}{COMTRADE_PREVIEW_PATH}?{query}"'


def _abort_hint(metric: str, year: int | None) -> str:
    flow_code = COMTRADE_FLOWS[metric]
    return (
        "Annahme: Route GET /data/v1/get/C/A/HS, "
        f"Flow {metric} (flowCode {flow_code}), HS-Code 2709 (nur Rohöl), "
        "reporterCode=all, partnerCode=0. "
        f"Keylose Prüfung (Preview-Route): {_preview_curl(flow_code, year)}"
    )


def _data_params(
    metric: str, year: int, offset: int = 0, api_key: str | None = None
) -> list[tuple[str, str]]:
    flow_code = COMTRADE_FLOWS[metric]
    params = [
        ("reporterCode", COMTRADE_REPORTER_CODE),
        ("period", str(year)),
        ("partnerCode", COMTRADE_PARTNER_CODE),
        ("cmdCode", COMTRADE_HS_CODE),
        ("flowCode", flow_code),
    ]
    if offset > 0:
        params.append(("offset", str(offset)))
    if api_key is not None:
        params.append(("subscription-key", api_key))
    return params


def _data_url(
    metric: str, year: int, offset: int = 0, api_key: str | None = None
) -> str:
    query = urllib.parse.urlencode(_data_params(metric, year, offset, api_key))
    return f"{COMTRADE_API_ROOT}{COMTRADE_DATA_PATH}?{query}"


def _live_opener(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": LIVE_USER_AGENT})
    with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT_SECONDS) as response:
        return response.read()


class ComtradeClient:
    """Zugriff auf UN Comtrade; Fixture-Verzeichnis ersetzt nur die Quelle."""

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

        if self.fixture_dir is not None and not self.fixture_dir.is_dir():
            raise BuildError(
                f"Comtrade-Fixture-Verzeichnis nicht gefunden: {self.fixture_dir}"
            )

    # --- Transport -------------------------------------------------------
    def _fixture_bytes(self, filename: str, metric: str, year: int | None) -> bytes:
        if self.fixture_dir is None:
            raise BuildError(
                f"Comtrade-Fixture-Pfad fehlt. {_abort_hint(metric, year)}"
            )
        path = self.fixture_dir / filename
        try:
            return path.read_bytes()
        except FileNotFoundError as exc:
            raise BuildError(
                f"Comtrade-Fixture fehlt: {path}. {_abort_hint(metric, year)}"
            ) from exc
        except OSError as exc:
            raise BuildError(
                f"Comtrade-Fixture nicht lesbar ({path}): {exc}. "
                f"{_abort_hint(metric, year)}"
            ) from exc

    def _request_live(self, url: str, metric: str, year: int | None) -> bytes:
        opener = self.opener or _live_opener
        hint = _abort_hint(metric, year)

        def request() -> bytes:
            return opener(url)

        try:
            return retry_on_rate_limit(
                request,
                source="Comtrade",
                max_attempts=COMTRADE_MAX_ATTEMPTS,
                backoff=COMTRADE_RETRY_BACKOFF_SECONDS,
                hint=hint,
                sleep=self._sleep,
            )
        except urllib.error.HTTPError as exc:
            raise BuildError(
                f"Comtrade-API antwortet mit HTTP {exc.code}. {hint}"
            ) from exc
        except urllib.error.URLError as exc:
            raise BuildError(
                f"Comtrade-API nicht erreichbar ({exc.reason}). {hint}"
            ) from exc
        except OSError as exc:
            raise BuildError(f"Comtrade-API nicht erreichbar ({exc}). {hint}") from exc

    def _load_payload(self, metric: str, year: int, offset: int) -> object:
        if self.fixture_dir is not None:
            filename = (
                f"data-{metric}.json"
                if offset == 0
                else f"data-{metric}-offset{offset}.json"
            )
            payload = self._fixture_bytes(filename, metric, year)
        else:
            payload = self._request_live(
                _data_url(metric, year, offset, self.api_key), metric, year
            )
        return decode_json(
            payload,
            source="Comtrade",
            context=f"Flow {metric}, Jahr {year}, offset {offset}",
            hint=_abort_hint(metric, year),
        )

    @staticmethod
    def _response_rows(
        payload: object, metric: str, year: int, offset: int
    ) -> tuple[list[object], object]:
        hint = _abort_hint(metric, year)
        if not isinstance(payload, dict):
            raise BuildError(
                f"Comtrade-Antwort fehlerhaft (Flow {metric}, Jahr {year}, "
                f"offset {offset}): kein JSON-Objekt. {hint}"
            )
        error = payload.get("error")
        if error:
            raise BuildError(
                f"Comtrade-Antwort meldet Fehler (Flow {metric}, Jahr {year}, "
                f"offset {offset}): {error}. {hint}"
            )
        rows = payload.get("data")
        if not isinstance(rows, list):
            raise BuildError(
                f"Comtrade-Antwort fehlerhaft (Flow {metric}, Jahr {year}, "
                f"offset {offset}): data fehlt. {hint}"
            )
        return rows, payload.get("count")

    def _verify_preflight(self, metric: str, year: int) -> object:
        payload = self._load_payload(metric, year, 0)
        rows, _count = self._response_rows(payload, metric, year, 0)
        hint = _abort_hint(metric, year)
        if not rows:
            raise BuildError(
                f"Comtrade-Preflight leer (Flow {metric}, Jahr {year}): data: []. {hint}"
            )
        present: set[str] = set()
        for row in rows:
            if not isinstance(row, dict):
                raise BuildError(
                    f"Comtrade-Preflight fehlerhaft (Flow {metric}, Jahr {year}): "
                    f"Zeile ist kein Objekt. {hint}"
                )
            present.update(str(key) for key in row)
        missing = [name for name in COMTRADE_PREFLIGHT_FIELDS if name not in present]
        if missing:
            raise BuildError(
                f"Comtrade-Preflight fehlerhaft (Flow {metric}, Jahr {year}): "
                f"erwartete Felder fehlen: {', '.join(missing)}. {hint}"
            )
        return payload

    def _fetch_year_rows(
        self, metric: str, year: int, *, first_page: object | None = None
    ) -> list[dict[str, object]]:
        offset = 0
        rows: list[dict[str, object]] = []
        hint = _abort_hint(metric, year)
        for _page in range(200):  # Sicherheitsgrenze gegen Endlosschleifen
            if offset == 0 and first_page is not None:
                payload = first_page
            else:
                payload = self._load_payload(metric, year, offset)
            page_raw, count_raw = self._response_rows(payload, metric, year, offset)
            if offset == 0 and len(page_raw) == 0:
                raise BuildError(
                    f"Comtrade-Datenabfrage leer (Flow {metric}, Jahr {year}): "
                    f"data: []. {hint}"
                )
            if len(page_raw) == 0:
                break
            page_rows: list[dict[str, object]] = []
            for row in page_raw:
                if not isinstance(row, dict):
                    raise BuildError(
                        f"Comtrade-Antwort fehlerhaft (Flow {metric}, Jahr {year}): "
                        f"Zeile ist kein Objekt. {hint}"
                    )
                page_rows.append(row)
            rows.extend(page_rows)
            offset += len(page_rows)
            if count_raw is None:
                break
            try:
                total = int(str(count_raw))
            except ValueError as exc:
                raise BuildError(
                    f"Comtrade-Antwort fehlerhaft (Flow {metric}, Jahr {year}): "
                    f"ungültiges count {count_raw!r}. {hint}"
                ) from exc
            if offset >= total:
                break
        else:
            raise BuildError(
                f"Comtrade-Paging überschreitet die Sicherheitsgrenze "
                f"(Flow {metric}, Jahr {year}). {hint}"
            )
        return rows

    # --- Zuordnung -------------------------------------------------------
    @staticmethod
    def _country_map(countries: Iterable[Country]) -> dict[str, str]:
        mapping: dict[str, str] = {}
        available = {country.name for country in countries}
        for country in countries:
            if country.is_region:
                continue
            if country.iso_code:
                mapping.setdefault(country.iso_code, country.name)
        if KOSOVO["name"] in available:
            mapping[str(KOSOVO["comtrade_iso_code"])] = str(KOSOVO["name"])
        return mapping

    def _parse_rows(
        self,
        rows: Sequence[dict[str, object]],
        country_map: dict[str, str],
        skipped_iso: set[str],
        requested_year: int,
        metric: str,
    ) -> tuple[dict[str, dict[int, float]], int]:
        series: dict[str, dict[int, float]] = {}
        skipped_missing_netwgt = 0
        for row in rows:
            raw_year = row.get("refYear")
            if raw_year is None or str(raw_year).strip() == "":
                raw_year = row.get("period")
            try:
                year = int(str(raw_year).strip()[:4])
            except (TypeError, ValueError) as exc:
                raise BuildError(
                    f"Comtrade-Antwort fehlerhaft (Flow {metric}): ungültiges "
                    f"refYear/period {raw_year!r}. {_abort_hint(metric, None)}"
                ) from exc
            if year != requested_year:
                continue
            iso = str(row.get("reporterISO") or "").strip()
            mapped = country_map.get(iso)
            if mapped is None:
                skipped_iso.add(iso or "(leer)")
                continue
            raw_netwgt = row.get("netWgt")
            if raw_netwgt is None or str(raw_netwgt).strip() == "":
                skipped_missing_netwgt += 1
                continue
            netwgt_text = str(raw_netwgt).strip()
            try:
                netwgt_kg = float(netwgt_text)
            except ValueError as exc:
                raise BuildError(
                    f"Comtrade-Antwort fehlerhaft (Flow {metric}): ungültiges netWgt "
                    f"{raw_netwgt!r} für {iso} im Jahr {year}. "
                    f"{_abort_hint(metric, year)}"
                ) from exc
            series.setdefault(mapped, {})[year] = netwgt_kg / KG_PER_TONNE
        return series, skipped_missing_netwgt

    def fetch_all(
        self, countries: Iterable[Country], years: Sequence[int]
    ) -> ComtradeData:
        countries_list = list(countries)
        years_list = sorted({int(year) for year in years})
        if not years_list:
            raise BuildError(
                f"Comtrade: keine Jahresliste übergeben. {_abort_hint('import', None)}"
            )
        latest = years_list[-1]
        if self.fixture_dir is None and not self.api_key:
            raise BuildError(
                "COMTRADE_SUBSCRIPTION_KEY fehlt in der Umgebung (C-006). Der Live-Modus "
                "benötigt die Umgebungsvariable COMTRADE_SUBSCRIPTION_KEY; für "
                f"Offline-Läufe --comtrade-fixture-dir nutzen. "
                f"{_abort_hint('import', latest)}"
            )

        preflight_pages = {
            metric: self._verify_preflight(metric, latest) for metric in COMTRADE_FLOWS
        }
        country_map = self._country_map(countries_list)
        result_series: dict[str, dict[str, dict[int, float]]] = {}
        skipped_iso_codes: dict[str, list[str]] = {}
        skipped_missing_netwgt: dict[str, int] = {}
        for metric in COMTRADE_FLOWS:
            skipped_iso: set[str] = set()
            series: dict[str, dict[int, float]] = {}
            missing_netwgt = 0
            for year in years_list:
                first_page = preflight_pages[metric] if year == latest else None
                rows = self._fetch_year_rows(metric, year, first_page=first_page)
                year_series, missing = self._parse_rows(
                    rows, country_map, skipped_iso, year, metric
                )
                missing_netwgt += missing
                for country, values in year_series.items():
                    series.setdefault(country, {}).update(values)
            result_series[metric] = series
            skipped_iso_codes[metric] = sorted(skipped_iso)
            skipped_missing_netwgt[metric] = missing_netwgt

        return ComtradeData(
            series=result_series,
            skipped_iso_codes=skipped_iso_codes,
            skipped_missing_netwgt=skipped_missing_netwgt,
        )


def fetch_comtrade(
    countries: Sequence[Country],
    *,
    years: Sequence[int],
    api_key: str | None = None,
    fixture_dir: Path | str | None = None,
    opener: Callable[[str], bytes] | None = None,
    sleep: Callable[[float], None] | None = None,
) -> ComtradeData:
    client = ComtradeClient(
        api_key=api_key,
        fixture_dir=fixture_dir,
        opener=opener,
        sleep=sleep,
    )
    return client.fetch_all(countries, years)
