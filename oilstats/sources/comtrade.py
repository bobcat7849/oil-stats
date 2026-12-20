"""UN Comtrade Subscription-Data-API: Ölimport/-export HS 2709 (ADR-006)."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from ..config import HTTP_TIMEOUT_SECONDS, KG_PER_TONNE, LIVE_USER_AGENT
from ..errors import BuildError
from ..sources.owid import Country
from ._transport import decode_json, retry_on_rate_limit

# Live verifiziert am 2026-12-20 (ADR-006): Subscription-Route per GET ohne
# reporterCode-Parameter; Key im Header Ocp-Apim-Subscription-Key.
COMTRADE_API_ROOT = "https://comtradeapi.un.org"
COMTRADE_DATA_PATH = "/data/v1/get/C/A/HS"
COMTRADE_PREVIEW_PATH = "/public/v1/preview/C/A/HS"
COMTRADE_REFERENCE_URL = (
    "https://comtradeapi.un.org/files/v1/app/reference/Reporters.json"
)
COMTRADE_HS_CODE = "2709"
COMTRADE_PARTNER_CODE = "0"
COMTRADE_FLOWS = {
    "import": "M",
    "export": "X",
}
COMTRADE_CUSTOMS_CODE = "C00"
COMTRADE_MAX_ATTEMPTS = 3
COMTRADE_RETRY_BACKOFF_SECONDS: tuple[float, ...] = (1.0, 2.0)
COMTRADE_PREFLIGHT_FIELDS = (
    "refYear",
    "reporterCode",
    "netWgt",
    "classificationCode",
)
# ADR-006: HS-Annualreihen ab 1988 (HS-88, unstats.un.org).
COMTRADE_MIN_YEAR = 1988


@dataclass
class ComtradeData:
    # metric ("import"/"export") -> country name -> {year: value in tonnes (t)}
    series: dict[str, dict[str, dict[int, float]]] = field(default_factory=dict)
    route: str = COMTRADE_DATA_PATH
    hs_code: str = COMTRADE_HS_CODE
    partner_code: str = COMTRADE_PARTNER_CODE
    flow_codes: dict[str, str] = field(default_factory=lambda: dict(COMTRADE_FLOWS))
    # Je Reporter-Jahr wird die neueste vorhandene Revision gewählt (H6 dominant,
    # ältere Jahre können legitim nur H5/H4 haben — Live-Befund 2026-12-20).
    revision: str = "H6-dominant, neueste je Reporter-Jahr"
    reference_url: str = COMTRADE_REFERENCE_URL
    skipped_reporter_codes: dict[str, list[str]] = field(default_factory=dict)
    skipped_missing_netwgt: dict[str, int] = field(default_factory=dict)
    skipped_gap_years: dict[str, int] = field(default_factory=dict)
    skipped_ambiguous_regimes: dict[str, int] = field(default_factory=dict)
    skipped_other_mot: dict[str, int] = field(default_factory=dict)
    skipped_other_partner2: dict[str, int] = field(default_factory=dict)
    skipped_non_c00: dict[str, int] = field(default_factory=dict)
    skipped_no_revision: dict[str, int] = field(default_factory=dict)


@dataclass
class _YearSelection:
    selected: list[tuple[str, dict[str, object]]] = field(default_factory=list)
    skipped_non_c00: int = 0
    skipped_missing_netwgt: int = 0
    skipped_other_mot: int = 0
    skipped_other_partner2: int = 0
    skipped_gap_years: int = 0
    skipped_ambiguous_regimes: int = 0
    skipped_no_revision: int = 0


def _preview_params(flow_code: str, year: int | None) -> list[tuple[str, str]]:
    return [
        ("cmdCode", COMTRADE_HS_CODE),
        ("flowCode", flow_code),
        ("period", str(year) if year is not None else "<jahr>"),
        ("partnerCode", COMTRADE_PARTNER_CODE),
    ]


def _preview_curl(flow_code: str, year: int | None) -> str:
    query = urllib.parse.urlencode(_preview_params(flow_code, year))
    return f'curl -s "{COMTRADE_API_ROOT}{COMTRADE_PREVIEW_PATH}?{query}"'


def _abort_hint(metric: str, year: int | None) -> str:
    flow_code = COMTRADE_FLOWS[metric]
    return (
        "Annahme: Route GET /data/v1/get/C/A/HS (ohne reporterCode-Parameter), "
        f"Flow {metric} (flowCode {flow_code}), HS-Code 2709 (nur Rohöl), "
        "partnerCode=0. "
        f"Keylose Prüfung (Preview-Route): {_preview_curl(flow_code, year)}"
    )


def _data_params(metric: str, year: int, offset: int = 0) -> list[tuple[str, str]]:
    flow_code = COMTRADE_FLOWS[metric]
    params = [
        ("cmdCode", COMTRADE_HS_CODE),
        ("flowCode", flow_code),
        ("period", str(year)),
        ("partnerCode", COMTRADE_PARTNER_CODE),
    ]
    if offset > 0:
        params.append(("offset", str(offset)))
    return params


def _data_url(metric: str, year: int, offset: int = 0) -> str:
    query = urllib.parse.urlencode(_data_params(metric, year, offset))
    return f"{COMTRADE_API_ROOT}{COMTRADE_DATA_PATH}?{query}"


def _live_opener(url: str, api_key: str | None = None) -> bytes:
    headers = {"User-Agent": LIVE_USER_AGENT}
    if api_key:
        headers["Ocp-Apim-Subscription-Key"] = api_key
    request = urllib.request.Request(url, headers=headers)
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
    def _read_fixture(self, filename: str, hint: str) -> bytes:
        if self.fixture_dir is None:
            raise BuildError(f"Comtrade-Fixture-Pfad fehlt. {hint}")
        path = self.fixture_dir / filename
        try:
            return path.read_bytes()
        except FileNotFoundError as exc:
            raise BuildError(f"Comtrade-Fixture fehlt: {path}. {hint}") from exc
        except OSError as exc:
            raise BuildError(
                f"Comtrade-Fixture nicht lesbar ({path}): {exc}. {hint}"
            ) from exc

    def _request_live(self, url: str, *, hint: str, api_key: str | None) -> bytes:
        if self.opener is not None:

            def request() -> bytes:
                return self.opener(url)  # pyright: ignore[reportOptionalCall]
        else:

            def request() -> bytes:
                return _live_opener(url, api_key)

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
        hint = _abort_hint(metric, year)
        if self.fixture_dir is not None:
            filename = (
                f"data-{metric}.json"
                if offset == 0
                else f"data-{metric}-offset{offset}.json"
            )
            payload = self._read_fixture(filename, hint)
        else:
            payload = self._request_live(
                _data_url(metric, year, offset),
                hint=hint,
                api_key=self.api_key,
            )
        return decode_json(
            payload,
            source="Comtrade",
            context=f"Flow {metric}, Jahr {year}, offset {offset}",
            hint=hint,
        )

    def _load_reporters(self) -> dict[str, str]:
        hint = f"Reporters.json-Referenz: {COMTRADE_REFERENCE_URL}"
        if self.fixture_dir is not None:
            payload = self._read_fixture("reporters.json", hint)
        else:
            payload = self._request_live(
                COMTRADE_REFERENCE_URL, hint=hint, api_key=None
            )
        data = decode_json(
            payload,
            source="Comtrade",
            context="Reporters.json-Referenz",
            hint=hint,
        )
        if isinstance(data, list):
            entries = data
        elif isinstance(data, dict) and isinstance(data.get("results"), list):
            entries = data["results"]
        elif isinstance(data, dict) and isinstance(data.get("data"), list):
            entries = data["data"]
        else:
            raise BuildError(
                f"Comtrade-Reporters.json fehlerhaft: Liste erwartet. {hint}"
            )
        mapping: dict[str, str] = {}
        for entry in entries:
            if not isinstance(entry, dict):
                raise BuildError(
                    f"Comtrade-Reporters.json fehlerhaft: Eintrag ist kein Objekt. {hint}"
                )
            raw_code = entry.get("reporterCode")
            raw_iso = entry.get("reporterCodeIsoAlpha3")
            if raw_code is None or raw_iso is None or str(raw_iso).strip() == "":
                raise BuildError(
                    "Comtrade-Reporters.json fehlerhaft: reporterCode oder "
                    f"reporterCodeIsoAlpha3 fehlt. {hint}"
                )
            mapping[str(raw_code).strip()] = str(raw_iso).strip()
        if not mapping:
            raise BuildError(f"Comtrade-Reporters.json enthält keine Einträge. {hint}")
        return mapping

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

    # --- Zuordnung und Zeilenauswahl ------------------------------------
    @staticmethod
    def _country_map(countries: Iterable[Country]) -> dict[str, str]:
        mapping: dict[str, str] = {}
        for country in countries:
            if country.is_region:
                continue
            if country.iso_code:
                mapping.setdefault(country.iso_code, country.name)
        return mapping

    @staticmethod
    def _is_c00_row(row: dict[str, object]) -> bool:
        partner = str(
            row.get("partnerCode") if row.get("partnerCode") is not None else ""
        )
        customs = str(row.get("customsCode") or "").strip().upper()
        return (
            partner.strip() == COMTRADE_PARTNER_CODE
            and customs == COMTRADE_CUSTOMS_CODE
        )

    @staticmethod
    def _has_netwgt(row: dict[str, object]) -> bool:
        raw = row.get("netWgt")
        return raw is not None and str(raw).strip() != ""

    @staticmethod
    def _is_zero_code(row: dict[str, object], field_name: str) -> bool:
        raw = row.get(field_name)
        if raw is None or str(raw).strip() == "":
            return False
        try:
            return float(str(raw).strip()) == 0.0
        except ValueError:
            return False

    @staticmethod
    def _is_mot_code_zero(row: dict[str, object]) -> bool:
        return ComtradeClient._is_zero_code(row, "motCode")

    @staticmethod
    def _is_partner2_code_zero(row: dict[str, object]) -> bool:
        return ComtradeClient._is_zero_code(row, "partner2Code")

    def _select_rows_for_year(
        self,
        metric: str,
        year: int,
        rows: Sequence[dict[str, object]],
    ) -> _YearSelection:
        hint = _abort_hint(metric, year)
        groups: dict[str, list[tuple[str, dict[str, object]]]] = {}
        for row in rows:
            raw_year = row.get("refYear")
            if raw_year is None or str(raw_year).strip() == "":
                raw_year = row.get("period")
            try:
                row_year = int(str(raw_year).strip()[:4])
            except (TypeError, ValueError) as exc:
                raise BuildError(
                    f"Comtrade-Antwort fehlerhaft (Flow {metric}): ungültiges "
                    f"refYear/period {raw_year!r}. {hint}"
                ) from exc
            if row_year != year:
                continue
            raw_reporter = row.get("reporterCode")
            if raw_reporter is None or str(raw_reporter).strip() == "":
                raise BuildError(
                    f"Comtrade-Antwort fehlerhaft (Flow {metric}, Jahr {year}): "
                    f"reporterCode fehlt. {hint}"
                )
            reporter = str(raw_reporter).strip()
            revision = str(row.get("classificationCode") or "").strip().upper()
            groups.setdefault(reporter, []).append((revision, row))

        selection = _YearSelection()
        for reporter in sorted(groups):
            group = groups[reporter]
            revisions = [revision for revision, _row in group if revision]
            selection.skipped_no_revision += sum(
                1 for revision, _row in group if not revision
            )
            if not revisions:
                raise BuildError(
                    f"Comtrade-Antwort ohne Klassifikationsrevision "
                    f"(Flow {metric}, Jahr {year}, Reporter {reporter}): "
                    f"classificationCode fehlt. {hint}"
                )
            # Je Reporter-Jahr die NEUESTE vorhandene Revision wählen —
            # alte Jahre haben legitime Reihen nur unter H5/H4 (Live-Befund
            # 2026-12-20: Südafrika 1988 nur H5).
            newest = max(revisions)
            newest_rows = [row for revision, row in group if revision == newest]
            c00_rows = [row for row in newest_rows if self._is_c00_row(row)]
            selection.skipped_non_c00 += len(newest_rows) - len(c00_rows)
            netwgt_rows: list[dict[str, object]] = []
            for row in c00_rows:
                if self._has_netwgt(row):
                    netwgt_rows.append(row)
                else:
                    # Spiegel-Schätz-Zeilen (isReported: false,
                    # legacyEstimationFlag 6) tragen häufig netWgt null.
                    selection.skipped_missing_netwgt += 1
            if not netwgt_rows:
                # Keine netWgt-tragende C00-Zeile (auch wenn gar keine
                # C00-Zeile vorliegt): FR-004-Lücke, kein Abbruch (ADR-006).
                selection.skipped_gap_years += 1
                continue
            if len(netwgt_rows) == 1:
                selection.selected.append((reporter, netwgt_rows[0]))
                continue
            mot_zero_rows = [row for row in netwgt_rows if self._is_mot_code_zero(row)]
            if len(mot_zero_rows) == 1:
                selection.selected.append((reporter, mot_zero_rows[0]))
                selection.skipped_other_mot += len(netwgt_rows) - 1
                continue
            if len(mot_zero_rows) > 1:
                partner2_zero_rows = [
                    row for row in mot_zero_rows if self._is_partner2_code_zero(row)
                ]
                if len(partner2_zero_rows) == 1:
                    selection.selected.append((reporter, partner2_zero_rows[0]))
                    selection.skipped_other_mot += len(netwgt_rows) - len(mot_zero_rows)
                    selection.skipped_other_partner2 += len(mot_zero_rows) - 1
                    continue
                if len(partner2_zero_rows) > 1:
                    ambiguous = partner2_zero_rows
                    detail = (
                        f"{len(partner2_zero_rows)} netWgt-tragende Zeilen mit "
                        f"motCode 0 und partner2Code 0"
                    )
                else:
                    ambiguous = mot_zero_rows
                    detail = (
                        f"{len(mot_zero_rows)} netWgt-tragende Zeilen mit "
                        f"motCode 0 ohne partner2Code 0"
                    )
            else:
                # Mehrere netWgt-tragende C00-Zeilen ohne jede motCode-0-Zeile
                # (verschiedene Transportregime, keine Gesamtzeile): FR-004-Lücke
                # statt Abbruch (Produkteinhaber-Entscheid 2026-12-20, ADR-006).
                selection.skipped_ambiguous_regimes += 1
                continue
            found = json.dumps(ambiguous, ensure_ascii=False, sort_keys=True)
            raise BuildError(
                f"Comtrade: mehrdeutige C00-Gesamtzeile (Flow {metric}, "
                f"Jahr {year}, Reporter {reporter}): {detail} gefunden: "
                f"{found}. {hint}"
            )
        return selection

    def _parse_selected_rows(
        self,
        metric: str,
        year: int,
        selected: Sequence[tuple[str, dict[str, object]]],
        reporter_map: dict[str, str],
        country_map: dict[str, str],
        skipped_codes: set[str],
    ) -> dict[str, dict[int, float]]:
        series: dict[str, dict[int, float]] = {}
        hint = _abort_hint(metric, year)
        for reporter, row in selected:
            iso = reporter_map.get(reporter)
            mapped = country_map.get(iso) if iso else None
            if mapped is None:
                skipped_codes.add(reporter)
                continue
            raw_netwgt = row.get("netWgt")
            netwgt_text = str(raw_netwgt).strip()
            try:
                netwgt_kg = float(netwgt_text)
            except ValueError as exc:
                raise BuildError(
                    f"Comtrade-Antwort fehlerhaft (Flow {metric}): ungültiges netWgt "
                    f"{raw_netwgt!r} für Reporter {reporter} im Jahr {year}. {hint}"
                ) from exc
            series.setdefault(mapped, {})[year] = netwgt_kg / KG_PER_TONNE
        return series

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
        reporter_map = self._load_reporters()
        country_map = self._country_map(countries_list)
        result_series: dict[str, dict[str, dict[int, float]]] = {}
        skipped_reporter_codes: dict[str, list[str]] = {}
        skipped_missing_netwgt: dict[str, int] = {}
        skipped_gap_years: dict[str, int] = {}
        skipped_ambiguous_regimes: dict[str, int] = {}
        skipped_other_mot: dict[str, int] = {}
        skipped_other_partner2: dict[str, int] = {}
        skipped_non_c00: dict[str, int] = {}
        skipped_no_revision: dict[str, int] = {}
        for metric in COMTRADE_FLOWS:
            skipped_codes: set[str] = set()
            series: dict[str, dict[int, float]] = {}
            missing_netwgt = 0
            gap_years = 0
            ambiguous_regimes = 0
            other_mot = 0
            other_partner2 = 0
            non_c00 = 0
            no_revision = 0
            for year in years_list:
                first_page = preflight_pages[metric] if year == latest else None
                rows = self._fetch_year_rows(metric, year, first_page=first_page)
                selection = self._select_rows_for_year(metric, year, rows)
                missing_netwgt += selection.skipped_missing_netwgt
                gap_years += selection.skipped_gap_years
                ambiguous_regimes += selection.skipped_ambiguous_regimes
                other_mot += selection.skipped_other_mot
                other_partner2 += selection.skipped_other_partner2
                non_c00 += selection.skipped_non_c00
                no_revision += selection.skipped_no_revision
                year_series = self._parse_selected_rows(
                    metric,
                    year,
                    selection.selected,
                    reporter_map,
                    country_map,
                    skipped_codes,
                )
                for country, values in year_series.items():
                    series.setdefault(country, {}).update(values)
            result_series[metric] = series
            skipped_reporter_codes[metric] = sorted(skipped_codes)
            skipped_missing_netwgt[metric] = missing_netwgt
            skipped_gap_years[metric] = gap_years
            skipped_ambiguous_regimes[metric] = ambiguous_regimes
            skipped_other_mot[metric] = other_mot
            skipped_other_partner2[metric] = other_partner2
            skipped_non_c00[metric] = non_c00
            skipped_no_revision[metric] = no_revision

        return ComtradeData(
            series=result_series,
            skipped_reporter_codes=skipped_reporter_codes,
            skipped_missing_netwgt=skipped_missing_netwgt,
            skipped_gap_years=skipped_gap_years,
            skipped_ambiguous_regimes=skipped_ambiguous_regimes,
            skipped_other_mot=skipped_other_mot,
            skipped_other_partner2=skipped_other_partner2,
            skipped_non_c00=skipped_non_c00,
            skipped_no_revision=skipped_no_revision,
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
