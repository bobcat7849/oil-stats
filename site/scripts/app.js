// Zustand und DOM-Verdrahtung: Metrik, Länder 1–10, Zeitraum, Einheit, Jahr, Tabelle, Top-10.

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

const state = {
  metric: "production",
  unit: "tonnes",
  countries: [],
  countryMap: new Map(),
  slices: new Map(),
  selected: [],
  startYear: null,
  endYear: null,
  tableYear: null,
  sortDir: "desc",
  pickerQuery: "",
  metadata: null,
  chart: null,
};

const elements = {
  tabs: Array.from(document.querySelectorAll(".metric-tab")),
  appStatus: document.getElementById("app-status"),
  search: document.getElementById("country-search"),
  pickerMessage: document.getElementById("picker-message"),
  selectedList: document.getElementById("selected-countries"),
  results: document.getElementById("country-results"),
  startYear: document.getElementById("start-year"),
  endYear: document.getElementById("end-year"),
  periodError: document.getElementById("period-error"),
  unitRadios: Array.from(document.querySelectorAll('input[name="unit"]')),
  canvas: document.getElementById("chart"),
  yearSelect: document.getElementById("year-select"),
  tableCaption: document.getElementById("table-caption"),
  tbody: document.getElementById("comparison-body"),
  valueHeader: document.getElementById("value-header"),
  sortButton: document.getElementById("sort-value"),
  sortLabel: document.getElementById("sort-label"),
  sortIndicator: document.getElementById("sort-indicator"),
  chartEmpty: document.getElementById("chart-empty"),
  top10Caption: document.getElementById("top10-caption"),
  top10List: document.getElementById("top10-list"),
  footerLinkOwid: document.getElementById("link-owid"),
  footerLinkLicense: document.getElementById("link-license"),
  footerLinkEia: document.getElementById("link-eia"),
  footerLinkComtrade: document.getElementById("link-comtrade"),
  footerLinkComtradeLicense: document.getElementById("link-comtrade-license"),
  owidRetrieved: document.getElementById("owid-retrieved"),
  owidRelease: document.getElementById("owid-release"),
  eiaRetrieved: document.getElementById("eia-retrieved"),
  comtradeRetrieved: document.getElementById("comtrade-retrieved"),
  unitFactors: document.getElementById("unit-factors"),
};

function metricEntries() {
  return state.slices.get(state.metric) || [];
}

function metricRange(entries) {
  if (!entries || entries.length === 0) {
    return { min: 0, max: 0 };
  }
  let min = Infinity;
  let max = -Infinity;
  for (const entry of entries) {
    min = Math.min(min, entry.s);
    max = Math.max(max, entry.s + entry.v.length - 1);
  }
  return { min, max };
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

function compareNames(a, b) {
  if (a < b) return -1;
  if (a > b) return 1;
  return 0;
}

function sortedRowsForYear(year, { countriesOnly = false, metric = state.metric } = {}) {
  const entries = state.slices.get(metric) || [];
  const byName = new Map(entries.map((entry) => [entry.n, entry]));
  const rows = [];
  for (const country of state.countries) {
    if (countriesOnly && country.r) {
      continue;
    }
    const raw = valueAt(byName.get(country.n), year);
    if (raw === null || raw === undefined) {
      continue;
    }
    const converted = convertValue(raw, metric, state.unit);
    rows.push({
      name: country.n,
      isRegion: Boolean(country.r),
      raw,
      converted,
    });
  }
  rows.sort((a, b) => {
    const diff = state.sortDir === "desc" ? b.converted - a.converted : a.converted - b.converted;
    return diff !== 0 ? diff : compareNames(a.name, b.name);
  });
  return rows;
}

function defaultSelectedFor(entries) {
  const latest = latestYearWithData(entries);
  const byName = new Map(entries.map((entry) => [entry.n, entry]));
  const rows = [];
  for (const country of state.countries) {
    if (country.r) continue;
    const raw = valueAt(byName.get(country.n), latest);
    if (raw === null || raw === undefined) continue;
    rows.push({ name: country.n, value: raw });
  }
  rows.sort((a, b) => (b.value - a.value) || compareNames(a.name, b.name));
  return rows.slice(0, 5).map((row) => row.name);
}

function renderFooter() {
  if (!state.metadata) return;
  const owid = state.metadata.sources?.owid || {};
  const eia = state.metadata.sources?.eia || {};
  const comtrade = state.metadata.sources?.comtrade || {};
  if (owid.release_url && elements.footerLinkOwid) {
    elements.footerLinkOwid.href = owid.release_url;
  }
  if (owid.license_url && elements.footerLinkLicense) {
    elements.footerLinkLicense.href = owid.license_url;
  }
  if (eia.url && elements.footerLinkEia) {
    elements.footerLinkEia.href = eia.url;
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
  if (elements.eiaRetrieved) {
    elements.eiaRetrieved.textContent = eia.retrieved || "";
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
  const tbpd = factorFormatter.format(factors.tbpd_to_barrels_per_year);
  elements.unitFactors.textContent =
    `Umrechnung: 1 TWh × ${twh} = Tonnen; Tonnen ÷ ${t2b} = Barrel; ` +
    `1 TBPD × ${tbpd} = Barrel pro Jahr.`;
}

function renderTabs() {
  for (const tab of elements.tabs) {
    const active = tab.dataset.metric === state.metric;
    tab.setAttribute("aria-pressed", active ? "true" : "false");
  }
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
  renderChart();
}

function showPeriodError(message) {
  if (!message) {
    elements.periodError.textContent = "";
    elements.periodError.hidden = true;
    elements.startYear.removeAttribute("aria-invalid");
    elements.endYear.removeAttribute("aria-invalid");
    return;
  }
  elements.periodError.textContent = message;
  elements.periodError.hidden = false;
  elements.startYear.setAttribute("aria-invalid", "true");
  elements.endYear.setAttribute("aria-invalid", "true");
}

function renderPeriodInputs() {
  const range = metricRange(metricEntries());
  elements.startYear.min = String(range.min);
  elements.startYear.max = String(range.max);
  elements.endYear.min = String(range.min);
  elements.endYear.max = String(range.max);
  elements.startYear.value = state.startYear === null ? "" : String(state.startYear);
  elements.endYear.value = state.endYear === null ? "" : String(state.endYear);
  showPeriodError("");
}

function handlePeriodInput() {
  const start = Number(elements.startYear.value);
  const end = Number(elements.endYear.value);
  const range = metricRange(metricEntries());
  let error = "";
  if (!Number.isInteger(start) || !Number.isInteger(end)) {
    error = "Bitte gültige Jahreszahlen eingeben.";
  } else if (start > end) {
    error = "Das Startjahr darf nicht nach dem Endjahr liegen.";
  } else if (start < range.min || end > range.max) {
    error = `Der Zeitraum muss zwischen ${range.min} und ${range.max} liegen.`;
  }
  if (error) {
    showPeriodError(error);
    return;
  }
  showPeriodError("");
  state.startYear = start;
  state.endYear = end;
  renderChart();
}

function renderUnitControls() {
  for (const radio of elements.unitRadios) {
    radio.checked = radio.value === state.unit;
  }
}

function renderChart() {
  if (!state.startYear || !state.endYear) return;
  updateChart(state.chart, {
    slice: metricEntries(),
    selected: state.selected,
    countryMap: state.countryMap,
    metric: state.metric,
    unit: state.unit,
    startYear: state.startYear,
    endYear: state.endYear,
  });
  const selectedLabels = state.selected.map((name) => {
    const info = state.countryMap.get(name) || { n: name, r: false };
    return info.r ? `${info.n} (Region)` : info.n;
  });
  const hasData = state.chart.data.datasets.some((dataset) =>
    dataset.data.some((value) => value !== null && value !== undefined),
  );
  elements.chartEmpty.hidden = hasData;
  elements.canvas.setAttribute(
    "aria-label",
    `Liniendiagramm: ${METRIC_LABELS[state.metric]} in ${unitLabel(state.unit)} von ${state.startYear} bis ${state.endYear} für ${selectedLabels.join(", ")}${hasData ? "" : " (keine Daten vorhanden)"}.`,
  );
}

function renderYearSelect() {
  const range = metricRange(metricEntries());
  elements.yearSelect.textContent = "";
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
  const label = unitLabel(state.unit);
  elements.tableCaption.textContent = `Vergleichstabelle ${METRIC_LABELS[state.metric]} ${year} in ${label}`;
  elements.sortLabel.textContent = `Wert (${label})`;
  elements.valueHeader.setAttribute(
    "aria-sort",
    state.sortDir === "desc" ? "descending" : "ascending",
  );
  elements.sortIndicator.textContent = state.sortDir === "desc" ? "▼" : "▲";
  elements.sortButton.setAttribute(
    "aria-label",
    `Nach Wert sortieren, aktuell ${state.sortDir === "desc" ? "absteigend" : "aufsteigend"}`,
  );

  const rows = sortedRowsForYear(year);
  elements.tbody.textContent = "";
  if (rows.length === 0) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 3;
    td.textContent = "Keine Daten für dieses Jahr.";
    tr.appendChild(td);
    elements.tbody.appendChild(tr);
    return;
  }
  rows.forEach((row, index) => {
    const tr = document.createElement("tr");
    const rankCell = document.createElement("td");
    rankCell.textContent = String(index + 1);
    const nameCell = document.createElement("td");
    const nameSpan = document.createElement("span");
    nameSpan.textContent = row.name;
    nameCell.appendChild(nameSpan);
    if (row.isRegion) {
      nameCell.appendChild(document.createTextNode(" "));
      const badge = document.createElement("span");
      badge.className = "region-badge";
      badge.textContent = "Region";
      nameCell.appendChild(badge);
    }
    const valueCell = document.createElement("td");
    valueCell.textContent = formatNumber(row.converted);
    tr.append(rankCell, nameCell, valueCell);
    elements.tbody.appendChild(tr);
  });
}

function renderTop10() {
  const year = state.tableYear;
  if (year === null) return;
  const label = unitLabel(state.unit);
  elements.top10Caption.textContent =
    `Top-10-Länder: ${METRIC_LABELS[state.metric]} ${year} in ${label} (Regionen nehmen nicht teil).`;
  const rows = sortedRowsForYear(year, { countriesOnly: true }).slice(0, 10);
  elements.top10List.textContent = "";
  for (const row of rows) {
    const item = document.createElement("li");
    const nameSpan = document.createElement("span");
    nameSpan.className = "top10-name";
    nameSpan.textContent = row.name;
    item.appendChild(nameSpan);
    item.appendChild(document.createTextNode(": "));
    const valueSpan = document.createElement("span");
    valueSpan.className = "top10-value";
    valueSpan.textContent = `${formatNumber(row.converted)} ${label}`;
    item.appendChild(valueSpan);
    elements.top10List.appendChild(item);
  }
}

async function selectMetric(metric) {
  if (metric === state.metric) return;
  try {
    elements.appStatus.textContent = "Daten werden geladen …";
    const slice = state.slices.get(metric) || (await loadSlice(metric));
    state.slices.set(metric, slice);
    state.metric = metric;
    const range = metricRange(slice);
    state.startYear = range.min;
    state.endYear = range.max;
    state.tableYear = latestYearWithData(slice);
    elements.appStatus.textContent = "";
    renderTabs();
    renderPeriodInputs();
    renderYearSelect();
    renderChart();
    renderTable();
    renderTop10();
  } catch (error) {
    elements.appStatus.textContent = `Fehler: ${error.message}`;
  }
}

function renderAll() {
  renderFooter();
  renderFactors();
  renderTabs();
  renderSelected();
  renderResults();
  renderPeriodInputs();
  renderUnitControls();
  renderYearSelect();
  renderChart();
  renderTable();
  renderTop10();
}

function wireEvents() {
  for (const tab of elements.tabs) {
    tab.addEventListener("click", () => {
      selectMetric(tab.dataset.metric);
    });
  }
  elements.search.addEventListener("input", (event) => {
    state.pickerQuery = event.target.value;
    renderResults();
  });
  elements.startYear.addEventListener("input", handlePeriodInput);
  elements.endYear.addEventListener("input", handlePeriodInput);
  elements.endYear.addEventListener("change", handlePeriodInput);
  elements.startYear.addEventListener("change", handlePeriodInput);
  for (const radio of elements.unitRadios) {
    radio.addEventListener("change", (event) => {
      if (!event.target.checked) return;
      state.unit = event.target.value;
      renderUnitControls();
      renderChart();
      renderTable();
      renderTop10();
    });
  }
  elements.yearSelect.addEventListener("change", (event) => {
    state.tableYear = Number(event.target.value);
    renderTable();
    renderTop10();
  });
  elements.sortButton.addEventListener("click", () => {
    state.sortDir = state.sortDir === "desc" ? "asc" : "desc";
    renderTable();
  });
}

async function init() {
  try {
    const [countries, metadata, productionSlice] = await Promise.all([
      loadCountries(),
      loadMetadata(),
      loadSlice("production"),
    ]);
    configureData(metadata);
    state.countries = countries;
    state.countryMap = new Map(countries.map((country) => [country.n, country]));
    state.metadata = metadata;
    state.slices.set("production", productionSlice);
    state.metric = "production";
    state.unit = "tonnes";
    const range = metricRange(productionSlice);
    state.startYear = range.min;
    state.endYear = range.max;
    state.tableYear = latestYearWithData(productionSlice);
    state.selected = defaultSelectedFor(productionSlice);
    if (state.selected.length === 0 && countries.length > 0) {
      state.selected = [countries[0].n];
    }
    state.chart = createChart(elements.canvas);
    wireEvents();
    renderAll();
    document.documentElement.dataset.ready = "true";
  } catch (error) {
    elements.appStatus.textContent = `Fehler beim Laden: ${error.message}`;
    document.documentElement.dataset.ready = "error";
  }
}

init();
