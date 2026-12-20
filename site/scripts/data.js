// Einziger Ort für Slice-Laden (lazy + Cache), Einheitenumrechnung und de-DE-Format.

export const SLICE_FILES = {
  production: "data/production.json",
  consumption: "data/consumption.json",
  import: "data/import.json",
  export: "data/export.json",
};

export const METRIC_LABELS = {
  production: "Ölproduktion",
  consumption: "Ölverbrauch",
  import: "Ölimport",
  export: "Ölexport",
};

export const UNIT_LABELS = {
  tonnes: "Tonnen pro Jahr",
  barrels: "Barrel pro Jahr",
};

let sourceUnits = null;
let factors = null;

export function configureData(metadata) {
  const units = metadata?.units;
  const metadataFactors = metadata?.factors;
  if (!units || !metadataFactors) {
    throw new Error("metadata.json enthält keine Einheiten oder Umrechnungsfaktoren");
  }
  sourceUnits = units;
  factors = metadataFactors;
}

const sliceCache = new Map();

async function fetchJSON(url) {
  const response = await fetch(url, { cache: "no-store" });
  if (!response.ok) {
    throw new Error(`Daten konnten nicht geladen werden (${url}, HTTP ${response.status})`);
  }
  return response.json();
}

export function loadCountries() {
  return fetchJSON("data/countries.json");
}

export function loadMetadata() {
  return fetchJSON("data/metadata.json");
}

export function loadSlice(metric) {
  if (!sliceCache.has(metric)) {
    const promise = fetchJSON(SLICE_FILES[metric]).catch((error) => {
      sliceCache.delete(metric);
      throw error;
    });
    sliceCache.set(metric, promise);
  }
  return sliceCache.get(metric);
}

export function valueAt(entry, year) {
  if (!entry) {
    return null;
  }
  const index = year - entry.s;
  if (index < 0 || index >= entry.v.length) {
    return null;
  }
  return entry.v[index];
}

export function convertValue(value, metric, unit) {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return null;
  }
  if (!sourceUnits || !factors) {
    throw new Error("Metadaten sind noch nicht geladen");
  }
  const sourceUnit = sourceUnits[metric];
  if (sourceUnit === "TWh") {
    const tonnes = value * factors.twh_to_tonnes;
    return unit === "tonnes" ? tonnes : tonnes / factors.tonnes_to_barrels;
  }
  if (sourceUnit === "t") {
    return unit === "tonnes" ? value : value / factors.tonnes_to_barrels;
  }
  if (sourceUnit === "TBPD") {
    const barrels = value * factors.tbpd_to_barrels_per_year;
    return unit === "barrels" ? barrels : barrels / factors.tonnes_to_barrels;
  }
  throw new Error(`Unbekannte Quelleinheit für Metrik ${metric}: ${sourceUnit}`);
}

const numberFormatter = new Intl.NumberFormat("de-DE", {
  maximumFractionDigits: 1,
  minimumFractionDigits: 0,
});

export function formatNumber(value) {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "–";
  }
  return numberFormatter.format(value);
}

export function unitLabel(unit) {
  return UNIT_LABELS[unit] || UNIT_LABELS.tonnes;
}
