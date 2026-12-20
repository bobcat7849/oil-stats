"""UN Comtrade Subscription-Data-API: Ölexporte HS 2709 (ADR-006)."""

from __future__ import annotations

import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from ..config import HTTP_TIMEOUT_SECONDS, KG_PER_TONNE, KOSOVO
from ..errors import BuildError
from ..sources.owid import Country
from ._transport import decode_json, retry_on_rate_limit

# Live verifiziert am 2026-12-20 an der keylosen Public-Preview-Route:
# https://comtradeapi.un.org/public/v1/preview/C/A/HS
# Subscription-Route mit Key (ADR-006, beim ersten Live-Build zu bestätigen).
COMTRADE_API_ROOT = "https://comtradeapi.un.org"
COMTRADE_DATA_PATH = "/data/v1/get/C/A/HS"
COMTRADE_PREVIEW_PATH = "/public/v1/preview/C/A/HS"
COMTRADE_HS_CODE = "2709"
COMTRADE_PARTNER_CODE = "0"
COMTRADE_REPORTER_CODE = "all"
COMTRADE_FLOW_CODE = "X"
COMTRADE_FIXTURE_FIRST_PAGE = "data-export.json"
COMTRADE_MAX_ATTEMPTS = 3
COMTRADE_RETRY_BACKOFF_SECONDS: tuple[float, ...] = (1.0, 2.0)
COMTRADE_PREFLIGHT_FIELDS = ("refYear", "reporterISO", "netWgt", "isAggregate")
# ADR-006: HS-Annualreihen ab 1988 (HS-88, unstats.un.org).
COMTRADE_MIN_YEAR = 1988


@dataclass
class ComtradeData:
    # metric ("export") -> country name -> {year: value in tonnes (t)}
    series: dict[str, dict[str, dict[int, float]]] = field(default_factory=dict)
    route: str = COMTRADE_DATA_PATH
    hs_code: str = COMTRADE_HS_CODE
    partner_code: str = COMTRADE_PARTNER_CODE
    reporter_code: str = COMTRADE_REPORTER_CODE
    flow_code: str = COMTRADE_FLOW_CODE
    skipped_iso_codes: list[str] = field(default_factory=list)
    skipped_missing_netwgt: int = 0


def _preview_params(year: int | None) -> list[tuple[str, str]]:
    params = [
        ("reporterCode", COMTRADE_REPORTER_CODE),
        ("period", str(year) if year is not None else "<jahr>"),
        ("partnerCode", COMTRADE_PARTNER_CODE),
        ("cmdCode", COMTRADE_HS_CODE),
        ("flowCode", COMTRADE_FLOW_CODE),
    ]
    return params


def _preview_curl(year: int | None) -> str:
    query = urllib.parse.urlencode(_preview_params(year))
    return f'curl -s "{COMTRADE_API_ROOT}{COMTRADE_PREVIEW_PATH}?{query}"'


def _abort_hint(year: int | None) -> str:
    return (
        "Annahme: Route GET /data/v1/get/C/A/HS, HS-Code 2709 (nur Rohöl), "
        "reporterCode=all, partnerCode=0, flowCode=X. "
        f"Keylose Prüfung (Preview-Route): {_preview_curl(year)}"
    )


def _data_params(
    year: int, offset: int = 0, api_key: str | None = None
) -> list[tuple[str, str]]:
    params = [
        ("reporterCode", COMTRADE_REPORTER_CODE),
        ("period", str(year)),
        ("partnerCode", COMTRADE_PARTNER_CODE),
        ("cmdCode", COMTRADE_HS_CODE),
        ("flowCode", COMTRADE_FLOW_CODE),
    ]
    if offset > 0:
        params.append(("offset", str(offset)))
    if api_key is not None:
        params.append(("subscription-key", api_key))
    return params


def _data_url(year: int, offset: int = 0, api_key: str | None = None) -> str:
    query = urllib.parse.urlencode(_data_params(year, offset, api_key))
    return f"{COMTRADE_API_ROOT}{COMTRADE_DATA_PATH}?{query}"


def _live_opener(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "oil-stats-build/1.0"})
    with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT_SECONDS) as response:
        payload = response.read()
        if isinstance(payload, str):
            return payload.encode("utf-8")
        return payload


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
    def _fixture_bytes(self, filename: str, year: int | None) -> bytes:
        if self.fixture_dir is None:
            raise BuildError(f"Comtrade-Fixture-Pfad fehlt. {_abort_hint(year)}")
        path = self.fixture_dir / filename
        try:
            return path.read_bytes()
        except FileNotFoundError as exc:
            raise BuildError(
                f"Comtrade-Fixture fehlt: {path}. {_abort_hint(year)}"
            ) from exc
        except OSError as exc:
            raise BuildError(
                f"Comtrade-Fixture nicht lesbar ({path}): {exc}. {_abort_hint(year)}"
            ) from exc

    def _request_live(self, url: str, year: int | None) -> bytes:
        opener = self.opener or _live_opener
        hint = _abort_hint(year)

        def request() -> bytes:
            payload = opener(url)
            if isinstance(payload, str):
                return payload.encode("utf-8")
            return payload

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

    def _load_payload(self, year: int, offset: int) -> object:
        if self.fixture_dir is not None:
            filename = (
                COMTRADE_FIXTURE_FIRST_PAGE
                if offset == 0
                else f"data-export-offset{offset}.json"
            )
            payload = self._fixture_bytes(filename, year)
        else:
            payload = self._request_live(_data_url(year, offset, self.api_key), year)
        return decode_json(
            payload,
            source="Comtrade",
            context=f"Jahr {year}, offset {offset}",
            hint=_abort_hint(year),
        )

    @staticmethod
    def _response_rows(
        payload: object, year: int, offset: int
    ) -> tuple[list[object], object]:
        if not isinstance(payload, dict):
            raise BuildError(
                f"Comtrade-Antwort fehlerhaft (Jahr {year}, offset {offset}): "
                f"kein JSON-Objekt. {_abort_hint(year)}"
            )
        error = payload.get("error")
        if error:
            raise BuildError(
                f"Comtrade-Antwort meldet Fehler (Jahr {year}, offset {offset}): "
                f"{error}. {_abort_hint(year)}"
            )
        rows = payload.get("data")
        if not isinstance(rows, list):
            raise BuildError(
                f"Comtrade-Antwort fehlerhaft (Jahr {year}, offset {offset}): "
                f"data fehlt. {_abort_hint(year)}"
            )
        return rows, payload.get("count")

    def _verify_preflight(self, year: int) -> object:
        payload = self._load_payload(year, 0)
        rows, _count = self._response_rows(payload, year, 0)
        if not rows:
            raise BuildError(
                f"Comtrade-Preflight leer (Jahr {year}): data: []. {_abort_hint(year)}"
            )
        present: set[str] = set()
        for row in rows:
            if not isinstance(row, dict):
                raise BuildError(
                    f"Comtrade-Preflight fehlerhaft (Jahr {year}): "
                    f"Zeile ist kein Objekt. {_abort_hint(year)}"
                )
            present.update(str(key) for key in row)
        missing = [name for name in COMTRADE_PREFLIGHT_FIELDS if name not in present]
        if missing:
            raise BuildError(
                f"Comtrade-Preflight fehlerhaft (Jahr {year}): erwartete Felder fehlen: "
                f"{', '.join(missing)}. {_abort_hint(year)}"
            )
        return payload

    def _fetch_year_rows(
        self, year: int, *, first_page: object | None = None
    ) -> list[dict[str, object]]:
        offset = 0
        rows: list[dict[str, object]] = []
        for _page in range(200):  # Sicherheitsgrenze gegen Endlosschleifen
            if offset == 0 and first_page is not None:
                payload = first_page
            else:
                payload = self._load_payload(year, offset)
            page_raw, count_raw = self._response_rows(payload, year, offset)
            if offset == 0 and len(page_raw) == 0:
                raise BuildError(
                    f"Comtrade-Datenabfrage leer (Jahr {year}): data: []. "
                    f"{_abort_hint(year)}"
                )
            if len(page_raw) == 0:
                break
            page_rows: list[dict[str, object]] = []
            for row in page_raw:
                if not isinstance(row, dict):
                    raise BuildError(
                        f"Comtrade-Antwort fehlerhaft (Jahr {year}): "
                        f"Zeile ist kein Objekt. {_abort_hint(year)}"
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
                    f"Comtrade-Antwort fehlerhaft (Jahr {year}): "
                    f"ungültiges count {count_raw!r}. {_abort_hint(year)}"
                ) from exc
            if offset >= total:
                break
        else:
            raise BuildError(
                f"Comtrade-Paging überschreitet die Sicherheitsgrenze (Jahr {year}). "
                f"{_abort_hint(year)}"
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
                    f"Comtrade-Antwort fehlerhaft: ungültiges refYear/period "
                    f"{raw_year!r}. {_abort_hint(None)}"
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
                    f"Comtrade-Antwort fehlerhaft: ungültiges netWgt {raw_netwgt!r} "
                    f"für {iso} im Jahr {year}. {_abort_hint(year)}"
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
                f"Comtrade: keine Jahresliste übergeben. {_abort_hint(None)}"
            )
        latest = years_list[-1]
        if self.fixture_dir is None and not self.api_key:
            raise BuildError(
                "COMTRADE_SUBSCRIPTION_KEY fehlt in der Umgebung (C-006). Der Live-Modus "
                "benötigt die Umgebungsvariable COMTRADE_SUBSCRIPTION_KEY; für "
                f"Offline-Läufe --comtrade-fixture-dir nutzen. {_abort_hint(latest)}"
            )

        preflight_page = self._verify_preflight(latest)
        country_map = self._country_map(countries_list)
        skipped_iso: set[str] = set()
        series: dict[str, dict[int, float]] = {}
        skipped_missing_netwgt = 0
        for year in years_list:
            first_page = preflight_page if year == latest else None
            rows = self._fetch_year_rows(year, first_page=first_page)
            year_series, missing = self._parse_rows(
                rows, country_map, skipped_iso, year
            )
            skipped_missing_netwgt += missing
            for country, values in year_series.items():
                series.setdefault(country, {}).update(values)

        return ComtradeData(
            series={"export": series},
            skipped_iso_codes=sorted(skipped_iso),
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
