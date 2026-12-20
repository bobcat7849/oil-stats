// Chart.js-Konfiguration des Verlaufsdiagramms (Linien, Achsen, Tooltip, Lücken).

import { convertValue, formatNumber, unitLabel, valueAt } from "./data.js";

export const SERIES_COLORS = [
  "#0072B2",
  "#D55E00",
  "#009E73",
  "#B2182B",
  "#6A3D9A",
  "#1B7837",
  "#8C510A",
  "#C51B7D",
  "#2166AC",
  "#000000",
];

export function createChart(canvas) {
  return new Chart(canvas, {
    type: "line",
    data: { labels: [], datasets: [] },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      interaction: { mode: "index", intersect: false },
      color: "#111827",
      scales: {
        x: {
          title: {
            display: true,
            text: "Jahr",
            color: "#111827",
          },
          ticks: { color: "#111827", maxRotation: 0, autoSkip: true },
          grid: { color: "#e5e7eb" },
        },
        y: {
          beginAtZero: true,
          title: {
            display: true,
            text: "Tonnen pro Jahr",
            color: "#111827",
          },
          ticks: {
            color: "#111827",
            callback: (value) => formatNumber(Number(value)),
          },
          grid: { color: "#e5e7eb" },
        },
      },
      plugins: {
        legend: {
          position: "bottom",
          labels: { color: "#111827", usePointStyle: true },
        },
        tooltip: {
          callbacks: {
            title: (items) => (items.length ? String(items[0].label) : ""),
            label: (context) => {
              const unit = context.chart.$oilStats?.unit || "tonnes";
              return `${context.dataset.label}: ${formatNumber(context.parsed.y)} ${unitLabel(unit)}`;
            },
          },
        },
      },
    },
  });
}

export function updateChart(
  chart,
  { slice, selected, countryMap, metric, unit, startYear, endYear },
) {
  const years = [];
  for (let year = startYear; year <= endYear; year += 1) {
    years.push(year);
  }
  const sliceByCountry = new Map();
  for (const entry of slice) {
    sliceByCountry.set(entry.n, entry);
  }

  const datasets = selected.map((name, index) => {
    const entry = sliceByCountry.get(name);
    const info = countryMap.get(name) || { n: name, r: false };
    const color = SERIES_COLORS[index % SERIES_COLORS.length];
    const data = years.map((year) => {
      const raw = valueAt(entry, year);
      if (raw === null || raw === undefined) {
        return null;
      }
      return convertValue(raw, metric, unit);
    });
    return {
      label: info.r ? `${info.n} (Region)` : info.n,
      data,
      spanGaps: false,
      borderColor: color,
      backgroundColor: color,
      borderWidth: 2,
      pointRadius: 2,
      pointHoverRadius: 4,
      tension: 0,
      countryName: info.n,
      isRegion: Boolean(info.r),
    };
  });

  chart.$oilStats = { metric, unit };
  chart.data.labels = years;
  chart.data.datasets = datasets;
  chart.options.scales.x.title.text = "Jahr";
  chart.options.scales.y.title.text = unitLabel(unit);
  chart.update("none");
}
