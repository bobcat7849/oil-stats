"""Manuell gepflegte Konstanten des Build-Schritts (einziger Ort für Handpflege)."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE_DIR = ROOT / "site"
PUBLISH_DIR = ROOT / "publish"


DOTENV_KEYS = frozenset({"COMTRADE_SUBSCRIPTION_KEY"})


def load_dotenv(path: Path | None = None) -> None:
    """Liest .env im Repo-Wurzelverzeichnis; vorhandene Umgebungsvariablen haben Vorrang."""
    env_path = path if path is not None else ROOT / ".env"
    try:
        lines = env_path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, _, value = stripped.partition("=")
        key = key.strip()
        if key in DOTENV_KEYS:
            os.environ.setdefault(key, value.strip())


# NFR-005: Werte werden auf drei Dezimalstellen gerundet (Rundierungsregel).
ROUNDING_DECIMALS = 3

# Einheitlicher Netz-Timeout für Live-Abrufe (OWID, UN Comtrade).
HTTP_TIMEOUT_SECONDS = 60

# User-Agent für Live-Abrufe; nicht-curl-artige Agenten können von APIs abgewiesen werden.
LIVE_USER_AGENT = "curl/8.5.0"

OWID_RELEASE_URL = "https://catalog.ourworldindata.org/energy/owid_energy/"
OWID_CSV_URL = OWID_RELEASE_URL + "owid_energy.csv"
OWID_SOURCE_NAME = "Our World in Data"
OWID_DATASET_NAME = "OWID Energy Dataset"
OWID_LICENSE = "CC BY 4.0"
OWID_LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"

# FR-009 / NFR-005: Pflichtspalten der OWID-CSV.
OWID_REQUIRED_COLUMNS = (
    "country",
    "year",
    "iso_code",
    "oil_production_twh",
    "oil_energy_twh",
)

# Metrik-ID -> OWID-Spalte (Quelleinheit TWh).
OWID_METRIC_COLUMNS = {
    "production": "oil_production_twh",
    "consumption": "oil_energy_twh",
}

# Glossar "Region": Welt, Kontinente, Europäische Union. Weitere OWID-Aggregate
# (Energieinstitut-/Ember-Gruppen, Einkommensklassen) werden ebenfalls als
# Region geführt, damit sie nicht als Länder in der Top-10-Rangliste stehen.
REGION_NAMES = frozenset(
    {
        "World",
        "Africa",
        "Asia",
        "Europe",
        "North America",
        "South America",
        "Oceania",
        "European Union (27)",
        "Africa (EI)",
        "Africa (Ember)",
        "Asia (Ember)",
        "Asia Pacific (EI)",
        "CIS (EI)",
        "EU (Ember)",
        "Europe (EI)",
        "Europe (Ember)",
        "G20 (Ember)",
        "G7 (Ember)",
        "High-income countries",
        "Latin America and Caribbean (Ember)",
        "Low-income countries",
        "Lower-middle-income countries",
        "Middle East (EI)",
        "Middle East (Ember)",
        "North America (EI)",
        "North America (Ember)",
        "OECD (EI)",
        "OECD (Ember)",
        "OPEC (EI)",
        "South and Central America (EI)",
        "Upper-middle-income countries",
    }
)

# Glossar "Land": Kosovo wird manuell gepflegt (kein iso_code in der OWID-CSV).
# comtrade_reporter_code 383 und reporterISO "XKX" sind unbestätigte Annahmen
# (ADR-006), beim ersten Live-Build zu verifizieren.
KOSOVO = {
    "name": "Kosovo",
    "iso_code": "OWID_KOS",
    "comtrade_reporter_code": "383",
    "comtrade_iso_code": "XKX",
}

# Umrechnungsfaktoren (Glossar Umrechnungsfaktor, OQ-003, ADR-006).
FACTORS = {
    "twh_to_tonnes": 86000,
    "tonnes_to_barrels": 7.33,
}

# ADR-006: UN Comtrade meldet netWgt in Kilogramm; der Build rechnet in Tonnen um.
KG_PER_TONNE = 1000

# Quelleinheiten je Metrik (Handel: t, im Build aus kg umgerechnet).
METRIC_UNITS = {
    "production": "TWh",
    "consumption": "TWh",
    "import": "t",
    "export": "t",
}
