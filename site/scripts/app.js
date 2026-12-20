// Zustand und DOM-Verdrahtung: vier Metriken, Länder 1–10, rollendes
// Zeitraum-Fenster, Einheit, Referenzjahr, Vergleichstabelle und
// ausgeblendete Datentabellen je Diagramm (OQ-007, FR-003 bis FR-005).

import {
  METRIC_LABELS,
  configureData,
  convertValue,
  formatNumber,
  loadCountries,
  loadMetadata,
  loadSlice,
  unitLabel,
  valueAt,
} from "./data.js";
import { createChart, updateChart } from "./chart.js";

const METRICS = ["production", "consumption", "import", "export"];
const DEFAULT_PERIOD_YEARS = 100;

const state = {
  unit: "tonnes",
  countries: [],
  countryMap: new Map(),
  slices: new Map(),
  selected: [],
  periodYears: DEFAULT_PERIOD_YEARS,
  tableYear: null,
  sortMetric: "production",
  sortDir: "desc",
  pickerQuery: "",
  metadata: null,
  charts: new Map(),
};

const elements = {
  appStatus: document.getElementById("app-status"),
  search: document.getElementById("country-search"),
  pickerMessage: document.getElementById("picker-message"),
  selectedList: document.getElementById("selected-countries"),
  results: document.getElementById("country-results"),
  periodSelect: document.getElementById("period-select"),
  unitRadios: Array.from(document.querySelectorAll('input[name="unit"]')),
  canvases: new Map(METRICS.map((metric) => [metric, document.getElementById(`chart-${metric}`)])),
  chartEmpties: new Map(
    METRICS.map((metric) => [metric, document.getElementById(`chart-empty-${metric}`)]),
  ),
  chartTables: new Map(
    METRICS.map((metric) => [metric, document.getElementById(`chart-table-${metric}`)]),
  ),
  yearSelect: document.getElementById("year-select"),
  tableCaption: document.getElementById("table-caption"),
  tbody: document.getElementById("comparison-body"),
  sortButtons: Array.from(document.querySelectorAll(".sort-button")),
  footerLinkOwid: document.getElementById("link-owid"),
  footerLinkLicense: document.getElementById("link-license"),
  footerLinkComtrade: document.getElementById("link-comtrade"),
  footerLinkComtradeLicense: document.getElementById("link-comtrade-license"),
  owidRetrieved: document.getElementById("owid-retrieved"),
  owidRelease: document.getElementById("owid-release"),
  comtradeRetrieved: document.getElementById("comtrade-retrieved"),
  unitFactors: document.getElementById("unit-factors"),
};

function sliceEntries(metric) {
  return state.slices.get(metric) || [];
}

function allEntries() {
  return METRICS.flatMap((metric) => sliceEntries(metric));
}

function latestYearWithData(entries) {
  let latest = null;
  for (const entry of entries) {
    for (let index = 0; index < entry.v.length; index += 1) {
      if (entry.v[index] !== null && entry.v[index] !== undefined) {
        const year = entry.s + index;
        if (latest === null || year > latest) {
          latest = year;
        }
      }
    }
  }
  return latest;
}

function datasetLatestYear() {
  return latestYearWithData(allEntries());
}

function datasetRange() {
  const entries = allEntries();
  let min = null;
  let max = null;
  for (const entry of entries) {
    if (!entry.v || entry.v.length === 0) continue;
    const entryEnd = entry.s + entry.v.length - 1;
    min = min === null ? entry.s : Math.min(min, entry.s);
    max = max === null ? entryEnd : Math.max(max, entryEnd);
  }
  return { min, max };
}

function windowYears() {
  const end = datasetLatestYear();
  if (end === null) return null;
  return { start: end - state.periodYears + 1, end };
}

function compareNames(a, b) {
  if (a < b) return -1;
  if (a > b) return 1;
  return 0;
}

function defaultSelectedFor(entries, latestYear) {
  const byName = new Map(entries.map((entry) => [entry.n, entry]));
  const rows = [];
  for (const country of state.countries) {
    if (country.r) continue;
    const raw = valueAt(byName.get(country.n), latestYear);
    if (raw === null || raw === undefined) continue;
    rows.push({ name: country.n, value: raw });
  }
  rows.sort((a, b) => (b.value - a.value) || compareNames(a.name, b.name));
  return rows.slice(0, 5).map((row) => row.name);
}

function renderFooter() {
  if (!state.metadata) return;
  const owid = state.metadata.sources?.owid || {};
  const comtrade = state.metadata.sources?.comtrade || {};
  if (owid.release_url && elements.footerLinkOwid) {
    elements.footerLinkOwid.href = owid.release_url;
  }
  if (owid.license_url && elements.footerLinkLicense) {
    elements.footerLinkLicense.href = owid.license_url;
  }
  if (comtrade.url && elements.footerLinkComtrade) {
    elements.footerLinkComtrade.href = comtrade.url;
  }
  if (comtrade.license_url && elements.footerLinkComtradeLicense) {
    elements.footerLinkComtradeLicense.href = comtrade.license_url;
    elements.footerLinkComtradeLicense.textContent = comtrade.license || "Lizenz";
  }
  if (elements.owidRetrieved) {
    elements.owidRetrieved.textContent = owid.retrieved || "";
  }
  if (elements.owidRelease) {
    elements.owidRelease.href = owid.release_url || elements.owidRelease.href;
    elements.owidRelease.textContent = owid.release_url || "Release";
  }
  if (elements.comtradeRetrieved) {
    elements.comtradeRetrieved.textContent = comtrade.retrieved || "";
  }
}

const factorFormatter = new Intl.NumberFormat("de-DE", {
  maximumFractionDigits: 3,
  minimumFractionDigits: 0,
});

function renderFactors() {
  if (!state.metadata || !elements.unitFactors) return;
  const factors = state.metadata.factors || {};
  const twh = factorFormatter.format(factors.twh_to_tonnes);
  const t2b = factorFormatter.format(factors.tonnes_to_barrels);
  elements.unitFactors.textContent =
    `Umrechnung: 1 TWh × ${twh} = Tonnen; Tonnen ÷ ${t2b} = Barrel.`;
}

function setPickerMessage(text) {
  elements.pickerMessage.textContent = text;
}

function renderSelected() {
  elements.selectedList.textContent = "";
  for (const name of state.selected) {
    const info = state.countryMap.get(name) || { n: name, r: false };
    const item = document.createElement("li");
    item.className = "selected-chip";
    const nameSpan = document.createElement("span");
    nameSpan.textContent = info.n;
    item.appendChild(nameSpan);
    if (info.r) {
      const badge = document.createElement("span");
      badge.className = "region-badge";
      badge.textContent = "Region";
      item.appendChild(badge);
    }
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "chip-remove";
    remove.setAttribute("aria-label", `${info.n} entfernen`);
    remove.textContent = "×";
    remove.addEventListener("click", () => {
      toggleCountry(info.n);
      elements.search.focus();
    });
    item.appendChild(remove);
    elements.selectedList.appendChild(item);
  }
}

function renderResults() {
  const query = state.pickerQuery.trim().toLowerCase();
  elements.results.textContent = "";
  const filtered = state.countries.filter((country) =>
    country.n.toLowerCase().includes(query),
  );
  for (const country of filtered) {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.className = "result-item";
    button.dataset.name = country.n;
    button.setAttribute("aria-pressed", state.selected.includes(country.n) ? "true" : "false");
    const label = document.createElement("span");
    label.textContent = country.n;
    button.appendChild(label);
    if (country.r) {
      const badge = document.createElement("span");
      badge.className = "region-badge";
      badge.textContent = "Region";
      button.appendChild(badge);
    }
    button.addEventListener("click", () => {
      toggleCountry(country.n);
    });
    item.appendChild(button);
    elements.results.appendChild(item);
  }
}

function syncResultButtons() {
  for (const button of elements.results.querySelectorAll(".result-item")) {
    const name = button.dataset.name;
    button.setAttribute("aria-pressed", state.selected.includes(name) ? "true" : "false");
  }
}

function toggleCountry(name) {
  const index = state.selected.indexOf(name);
  if (index >= 0) {
    if (state.selected.length <= 1) {
      setPickerMessage("Mindestens ein Land oder eine Region muss ausgewählt bleiben.");
      return;
    }
    state.selected.splice(index, 1);
    setPickerMessage("");
  } else {
    if (state.selected.length >= 10) {
      setPickerMessage("Es können höchstens 10 Länder oder Regionen ausgewählt werden.");
      return;
    }
    state.selected.push(name);
    setPickerMessage("");
  }
  renderSelected();
  syncResultButtons();
  renderCharts();
  renderTable();
}

function renderUnitControls() {
  for (const radio of elements.unitRadios) {
    radio.checked = radio.value === state.unit;
  }
}

function selectedLabels() {
  return state.selected.map((name) => {
    const info = state.countryMap.get(name) || { n: name, r: false };
    return info.r ? `${info.n} (Region)` : info.n;
  });
}

function setValueCell(cell, converted) {
  cell.textContent = "";
  if (converted === null || converted === undefined) {
    const dash = document.createElement("span");
    dash.setAttribute("aria-hidden", "true");
    dash.textContent = "–";
    cell.appendChild(dash);
    cell.appendChild(document.createTextNode(" "));
    const hidden = document.createElement("span");
    hidden.className = "visually-hidden";
    hidden.textContent = "keine Daten";
    cell.appendChild(hidden);
    return;
  }
  cell.textContent = formatNumber(converted);
}

function renderCharts() {
  const windowRange = windowYears();
  if (!windowRange) return;
  const { start, end } = windowRange;
  const labels = selectedLabels();
  const unit = unitLabel(state.unit);
  for (const metric of METRICS) {
    const chart = state.charts.get(metric);
    if (!chart) continue;
    updateChart(chart, {
      slice: sliceEntries(metric),
      selected: state.selected,
      countryMap: state.countryMap,
      metric,
      unit: state.unit,
      startYear: start,
      endYear: end,
    });
    // chart.js kennt keinen Titel-Parameter; der Achsentitel-Override braucht
    // daher ein zweites update("none") (bei der nächsten chart.js-Berührung vorsehen).
    chart.options.scales.y.title.text = `${METRIC_LABELS[metric]} (${unit})`;
    chart.update("none");
    const hasData = chart.data.datasets.some((dataset) =>
      dataset.data.some((value) => value !== null && value !== undefined),
    );
    const empty = elements.chartEmpties.get(metric);
    if (empty) empty.hidden = hasData;
    const canvas = elements.canvases.get(metric);
    if (canvas) {
      canvas.setAttribute(
        "aria-label",
        `Liniendiagramm: ${METRIC_LABELS[metric]} in ${unit} von ${start} bis ${end} für ${labels.join(", ")}${hasData ? "" : " (keine Daten vorhanden)"}.`,
      );
    }
  }
  renderChartTables(windowRange, labels);
}

function renderChartTables(windowRange, labels) {
  const { start, end } = windowRange;
  const unit = unitLabel(state.unit);
  for (const metric of METRICS) {
    const table = elements.chartTables.get(metric);
    if (!table) continue;
    table.textContent = "";
    const caption = document.createElement("caption");
    caption.textContent =
      `Datentabelle: ${METRIC_LABELS[metric]} in ${unit} von ${start} bis ${end}`;
    table.appendChild(caption);

    const thead = document.createElement("thead");
    const headRow = document.createElement("tr");
    const yearHead = document.createElement("th");
    yearHead.scope = "col";
    yearHead.textContent = "Jahr";
    headRow.appendChild(yearHead);
    for (const label of labels) {
      const th = document.createElement("th");
      th.scope = "col";
      th.textContent = label;
      headRow.appendChild(th);
    }
    thead.appendChild(headRow);
    table.appendChild(thead);

    const tbody = document.createElement("tbody");
    const byName = new Map(sliceEntries(metric).map((entry) => [entry.n, entry]));
    for (let year = start; year <= end; year += 1) {
      const tr = document.createElement("tr");
      const yearCell = document.createElement("th");
      yearCell.scope = "row";
      yearCell.textContent = String(year);
      tr.appendChild(yearCell);
      for (const name of state.selected) {
        const td = document.createElement("td");
        const raw = valueAt(byName.get(name), year);
        const converted =
          raw === null || raw === undefined ? null : convertValue(raw, metric, state.unit);
        setValueCell(td, converted);
        tr.appendChild(td);
      }
      tbody.appendChild(tr);
    }
    table.appendChild(tbody);
  }
}

function updateSortHeaders(unit) {
  for (const button of elements.sortButtons) {
    const metric = button.dataset.metric;
    const active = metric === state.sortMetric;
    const header = button.closest("th");
    if (header) {
      header.setAttribute(
        "aria-sort",
        active ? (state.sortDir === "desc" ? "descending" : "ascending") : "none",
      );
    }
    const label = button.querySelector(".sort-label");
    if (label) label.textContent = `${METRIC_LABELS[metric]} (${unit})`;
    const indicator = button.querySelector(".sort-indicator");
    if (indicator) {
      indicator.textContent = active ? (state.sortDir === "desc" ? "▼" : "▲") : "";
    }
    button.setAttribute(
      "aria-label",
      active
        ? `Nach ${METRIC_LABELS[metric]} sortieren, aktuell ${state.sortDir === "desc" ? "absteigend" : "aufsteigend"}`
        : `Nach ${METRIC_LABELS[metric]} sortieren`,
    );
  }
}

function renderYearSelect() {
  const range = datasetRange();
  elements.yearSelect.textContent = "";
  if (range.min === null || range.max === null) return;
  for (let year = range.min; year <= range.max; year += 1) {
    const option = document.createElement("option");
    option.value = String(year);
    option.textContent = String(year);
    elements.yearSelect.appendChild(option);
  }
  if (state.tableYear !== null) {
    elements.yearSelect.value = String(state.tableYear);
  }
}

function renderTable() {
  const year = state.tableYear;
  if (year === null) return;
  const unit = unitLabel(state.unit);
  elements.tableCaption.textContent = `Vergleichstabelle ${year} in ${unit}`;
  updateSortHeaders(unit);

  const byMetric = new Map();
  for (const metric of METRICS) {
    byMetric.set(metric, new Map(sliceEntries(metric).map((entry) => [entry.n, entry])));
  }

  const rows = state.selected.map((name) => {
    const info = state.countryMap.get(name) || { n: name, r: false };
    const values = {};
    for (const metric of METRICS) {
      const raw = valueAt(byMetric.get(metric).get(name), year);
      values[metric] =
        raw === null || raw === undefined ? null : convertValue(raw, metric, state.unit);
    }
    return { name, info, values };
  });

  rows.sort((a, b) => {
    const aValue = a.values[state.sortMetric];
    const bValue = b.values[state.sortMetric];
    const aMissing = aValue === null || aValue === undefined;
    const bMissing = bValue === null || bValue === undefined;
    if (aMissing && bMissing) return compareNames(a.name, b.name);
    if (aMissing) return 1;
    if (bMissing) return -1;
    if (aValue !== bValue) {
      return state.sortDir === "desc" ? bValue - aValue : aValue - bValue;
    }
    return compareNames(a.name, b.name);
  });

  elements.tbody.textContent = "";
  for (const row of rows) {
    const tr = document.createElement("tr");
    const nameCell = document.createElement("td");
    const nameSpan = document.createElement("span");
    nameSpan.textContent = row.info.n;
    nameCell.appendChild(nameSpan);
    if (row.info.r) {
      nameCell.appendChild(document.createTextNode(" "));
      const badge = document.createElement("span");
      badge.className = "region-badge";
      badge.textContent = "Region";
      nameCell.appendChild(badge);
    }
    tr.appendChild(nameCell);
    for (const metric of METRICS) {
      const td = document.createElement("td");
      setValueCell(td, row.values[metric]);
      tr.appendChild(td);
    }
    elements.tbody.appendChild(tr);
  }
}

function renderAll() {
  renderFooter();
  renderFactors();
  renderSelected();
  renderResults();
  renderUnitControls();
  renderYearSelect();
  renderCharts();
  renderTable();
}

function wireEvents() {
  for (const button of elements.sortButtons) {
    button.addEventListener("click", () => {
      const metric = button.dataset.metric;
      if (state.sortMetric === metric) {
        state.sortDir = state.sortDir === "desc" ? "asc" : "desc";
      } else {
        state.sortMetric = metric;
        state.sortDir = "desc";
      }
      renderTable();
    });
  }
  elements.search.addEventListener("input", (event) => {
    state.pickerQuery = event.target.value;
    renderResults();
  });
  elements.periodSelect.addEventListener("change", (event) => {
    state.periodYears = Number(event.target.value) || DEFAULT_PERIOD_YEARS;
    renderCharts();
  });
  for (const radio of elements.unitRadios) {
    radio.addEventListener("change", (event) => {
      if (!event.target.checked) return;
      state.unit = event.target.value;
      renderUnitControls();
      renderCharts();
      renderTable();
    });
  }
  elements.yearSelect.addEventListener("change", (event) => {
    state.tableYear = Number(event.target.value);
    renderTable();
  });
}

async function init() {
  try {
    const [countries, metadata, ...slices] = await Promise.all([
      loadCountries(),
      loadMetadata(),
      ...METRICS.map((metric) => loadSlice(metric)),
    ]);
    configureData(metadata);
    state.countries = countries;
    state.countryMap = new Map(countries.map((country) => [country.n, country]));
    state.metadata = metadata;
    METRICS.forEach((metric, index) => {
      state.slices.set(metric, slices[index]);
    });
    state.unit = "tonnes";
    state.periodYears = Number(elements.periodSelect.value) || DEFAULT_PERIOD_YEARS;
    const latest = datasetLatestYear();
    state.tableYear = latest;
    state.selected = defaultSelectedFor(sliceEntries("production"), latest);
    if (state.selected.length === 0 && countries.length > 0) {
      state.selected = [countries[0].n];
    }
    for (const metric of METRICS) {
      state.charts.set(metric, createChart(elements.canvases.get(metric)));
    }
    wireEvents();
    renderAll();
    document.documentElement.dataset.ready = "true";
  } catch (error) {
    elements.appStatus.textContent = `Fehler beim Laden: ${error.message}`;
    document.documentElement.dataset.ready = "error";
  }
}

init();
