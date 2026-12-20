import { spawn, spawnSync } from "node:child_process";
import { createServer } from "node:net";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { chromium } from "playwright";

export const ROOT = path.resolve(import.meta.dirname, "..", "..");
export const BASE_OWID = path.join(ROOT, "tests", "fixtures", "owid_min.csv");
export const BASE_COMTRADE = path.join(ROOT, "tests", "fixtures", "comtrade");
export const TEST_PUBLISH = path.join(ROOT, ".l2-publish");

export const METRICS = ["production", "consumption", "import", "export"];
export const METRIC_LABELS = {
  production: "Ölproduktion",
  consumption: "Ölverbrauch",
  import: "Ölimport",
  export: "Ölexport",
};

export function baseCsv() {
  return fs.readFileSync(BASE_OWID, "utf8");
}

const tempDirs = [];
process.on("exit", () => {
  for (const dir of tempDirs) {
    try {
      fs.rmSync(dir, { recursive: true, force: true });
    } catch {
      // ignore cleanup errors
    }
  }
});

function runFixtureBuild({ csvContent = null, outDir, comtradeFixtureDir = BASE_COMTRADE }) {
  let csvPath = BASE_OWID;
  if (csvContent !== null) {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "oilstats-l2-"));
    tempDirs.push(tmp);
    csvPath = path.join(tmp, "owid.csv");
    fs.writeFileSync(csvPath, csvContent, "utf8");
  }
  const env = { ...process.env };
  delete env.COMTRADE_SUBSCRIPTION_KEY;
  const result = spawnSync(
    "python3",
    [
      path.join(ROOT, "scripts", "build_data.py"),
      "--owid-csv",
      csvPath,
      "--comtrade-fixture-dir",
      comtradeFixtureDir,
      "--out-dir",
      outDir,
      "--dotenv-path",
      path.join(os.tmpdir(), `oilstats-missing-dotenv-${process.pid}`, ".env"),
    ],
    { cwd: ROOT, encoding: "utf8", env },
  );
  if (result.status !== 0) {
    throw new Error(`Build fehlgeschlagen: ${result.stderr || result.stdout}`);
  }
  return outDir;
}

export function buildPublish({
  csvContent = null,
  outDir = TEST_PUBLISH,
  comtradeFixtureDir = BASE_COMTRADE,
} = {}) {
  return runFixtureBuild({ csvContent, outDir, comtradeFixtureDir });
}

export async function buildCustomPublish(csvContent, { transformComtrade = null } = {}) {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "oilstats-l2-"));
  tempDirs.push(tmp);
  const outDir = path.join(tmp, "publish");
  let comtradeFixtureDir = BASE_COMTRADE;
  if (transformComtrade) {
    comtradeFixtureDir = path.join(tmp, "comtrade");
    fs.mkdirSync(comtradeFixtureDir, { recursive: true });
    for (const name of fs.readdirSync(BASE_COMTRADE)) {
      fs.copyFileSync(path.join(BASE_COMTRADE, name), path.join(comtradeFixtureDir, name));
    }
    for (const flow of ["import", "export"]) {
      const filePath = path.join(comtradeFixtureDir, `data-${flow}.json`);
      const payload = JSON.parse(fs.readFileSync(filePath, "utf8"));
      transformComtrade(payload, flow);
      fs.writeFileSync(filePath, JSON.stringify(payload), "utf8");
    }
  }
  runFixtureBuild({ csvContent, outDir, comtradeFixtureDir });
  return { outDir, tmp };
}

async function freePort() {
  return new Promise((resolve, reject) => {
    const server = createServer();
    server.on("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const address = server.address();
      server.close(() => resolve(address.port));
    });
  });
}

async function waitForServer(url, child) {
  const deadline = Date.now() + 15000;
  while (Date.now() < deadline) {
    if (child.exitCode !== null) {
      throw new Error(`http.server früh beendet (Code ${child.exitCode})`);
    }
    try {
      const response = await fetch(url);
      if (response.ok) {
        return;
      }
    } catch {
      // Server noch nicht bereit
    }
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  throw new Error(`http.server auf ${url} nicht bereit`);
}

export async function startServer(directory) {
  const port = await freePort();
  const child = spawn(
    "python3",
    [
      "-m",
      "http.server",
      String(port),
      "--bind",
      "127.0.0.1",
      "--directory",
      directory,
    ],
    { cwd: ROOT, stdio: "ignore" },
  );
  const baseUrl = `http://127.0.0.1:${port}`;
  await waitForServer(`${baseUrl}/index.html`, child);
  return {
    baseUrl,
    stop: () =>
      new Promise((resolve) => {
        if (child.exitCode !== null) {
          resolve();
          return;
        }
        child.once("exit", () => resolve());
        child.kill("SIGTERM");
        setTimeout(() => {
          if (child.exitCode === null) child.kill("SIGKILL");
          resolve();
        }, 1500);
      }),
  };
}

export async function launchChromium() {
  try {
    return await chromium.launch({ channel: "chrome" });
  } catch {
    return await chromium.launch();
  }
}

export async function openPage(
  browser,
  baseUrl,
  { viewport = { width: 1280, height: 800 }, pathName = "/index.html" } = {},
) {
  const context = await browser.newContext({ viewport });
  const requests = [];
  const blocked = [];
  await context.route("**/*", async (route) => {
    const url = route.request().url();
    if (url.startsWith(`${baseUrl}/`) || url === baseUrl) {
      requests.push(url);
      await route.continue();
    } else {
      blocked.push(url);
      await route.abort();
    }
  });
  const page = await context.newPage();
  await page.goto(`${baseUrl}${pathName}`, { waitUntil: "load" });
  await page.waitForFunction(
    () =>
      document.documentElement.dataset.ready === "true" ||
      document.documentElement.dataset.ready === "error",
  );
  const ready = await page.evaluate(() => document.documentElement.dataset.ready);
  if (ready !== "true") {
    throw new Error("Seite wurde nicht fertig initialisiert");
  }
  return {
    context,
    page,
    requests,
    blocked,
    close: () => context.close(),
  };
}

export function requestPaths(requests, baseUrl) {
  return requests
    .map((url) => {
      try {
        const parsed = new URL(url);
        if (parsed.origin !== new URL(baseUrl).origin) return null;
        return parsed.pathname;
      } catch {
        return null;
      }
    })
    .filter((item) => Boolean(item));
}

export async function chartInfo(page, metric = "production") {
  return page.evaluate((metricName) => {
    const canvas = document.getElementById(`chart-${metricName}`);
    const chart = canvas ? Chart.getChart(canvas) : null;
    if (!chart) {
      return null;
    }
    return {
      labels: chart.data.labels.slice(),
      datasets: chart.data.datasets.map((dataset) => ({
        label: dataset.label,
        data: dataset.data.slice(),
        spanGaps: dataset.spanGaps,
        borderColor: dataset.borderColor,
      })),
      xTitle: chart.options.scales.x.title.text,
      yTitle: chart.options.scales.y.title.text,
      ariaLabel: canvas.getAttribute("aria-label"),
      role: canvas.getAttribute("role"),
    };
  }, metric);
}

export async function tableRows(page) {
  return page.$$eval("#comparison-body tr", (rows) =>
    rows.map((row) =>
      Array.from(row.cells).map((cell) => cell.textContent.replace(/\s+/g, " ").trim()),
    ),
  );
}

export async function chartTableRows(page, metric = "production") {
  return page.$$eval(`#chart-table-${metric} tbody tr`, (rows) =>
    rows.map((row) =>
      Array.from(row.cells).map((cell) => cell.textContent.replace(/\s+/g, " ").trim()),
    ),
  );
}

export async function selectOnly(page, name) {
  const pressed = await page
    .locator(`#country-results .result-item[data-name="${name}"]`)
    .getAttribute("aria-pressed");
  if (pressed !== "true") {
    await page.locator(`#country-results .result-item[data-name="${name}"]`).click();
  }
  let guard = 0;
  while (
    (await page.locator("#selected-countries .selected-chip").count()) > 1 &&
    guard < 30
  ) {
    guard += 1;
    const labels = await page.$$eval("#selected-countries .chip-remove", (buttons) =>
      buttons.map((button) => button.getAttribute("aria-label")),
    );
    const targetLabel = labels.find((label) => !label.startsWith(`${name} entfernen`));
    if (!targetLabel) break;
    await page.locator(`#selected-countries .chip-remove[aria-label="${targetLabel}"]`).click();
  }
  assert.equal(await page.locator("#selected-countries .selected-chip").count(), 1);
  assert.match(
    await page.locator("#selected-countries .selected-chip").textContent(),
    new RegExp(name),
  );
}

export async function selectYear(page, year) {
  await page.selectOption("#year-select", String(year));
}

export async function selectPeriod(page, option) {
  const match = String(option).match(/\d+/);
  if (!match) {
    throw new Error(`Ungültige Zeitraum-Option: ${option}`);
  }
  await page.selectOption("#period-select", match[0]);
}

export async function tooltipAt(page, metric, datasetLabel, year) {
  const canvasId = `chart-${metric}`;
  await page.locator(`#${canvasId}`).scrollIntoViewIfNeeded();
  await page.waitForTimeout(50);
  const point = await page.evaluate(
    ([canvasIdValue, label, targetYear]) => {
      const canvas = document.getElementById(canvasIdValue);
      const chart = canvas ? Chart.getChart(canvas) : null;
      if (!chart) {
        return null;
      }
      const datasetIndex = chart.data.datasets.findIndex((item) => item.label === label);
      const index = chart.data.labels.indexOf(Number(targetYear));
      if (datasetIndex < 0 || index < 0) {
        return null;
      }
      const element = chart.getDatasetMeta(datasetIndex).data[index];
      if (!element) {
        return null;
      }
      const rect = canvas.getBoundingClientRect();
      return {
        x: rect.left + element.x * (rect.width / chart.width),
        y: rect.top + element.y * (rect.height / chart.height),
      };
    },
    [canvasId, datasetLabel, year],
  );
  if (!point) {
    return null;
  }
  await page.mouse.move(point.x, point.y);
  await page.waitForTimeout(150);
  const result = await page.evaluate((canvasIdValue) => {
    const canvas = document.getElementById(canvasIdValue);
    const chart = canvas ? Chart.getChart(canvas) : null;
    const tooltip = chart?.tooltip;
    return {
      title: (tooltip?.title || []).join(" "),
      lines: (tooltip?.body || []).flatMap((item) => item.lines).join(" | "),
      opacity: tooltip?.opacity ?? 0,
    };
  }, canvasId);
  result.point = point;
  return result;
}
