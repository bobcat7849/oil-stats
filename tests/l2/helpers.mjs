import { spawn, spawnSync } from "node:child_process";
import { createServer } from "node:net";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { chromium } from "playwright";

export const ROOT = path.resolve(import.meta.dirname, "..", "..");
export const BASE_OWID = path.join(ROOT, "tests", "fixtures", "owid_min.csv");
export const BASE_EIA = path.join(ROOT, "tests", "fixtures", "eia");
export const BASE_COMTRADE = path.join(ROOT, "tests", "fixtures", "comtrade");
export const BASE_PUBLISH = path.join(ROOT, "publish");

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

function runFixtureBuild({ csvContent = null, outDir }) {
  let csvPath = BASE_OWID;
  if (csvContent !== null) {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "oilstats-l2-"));
    tempDirs.push(tmp);
    csvPath = path.join(tmp, "owid.csv");
    fs.writeFileSync(csvPath, csvContent, "utf8");
  }
  const env = { ...process.env };
  delete env.EIA_API_KEY;
  delete env.COMTRADE_SUBSCRIPTION_KEY;
  const result = spawnSync(
    "python3",
    [
      path.join(ROOT, "scripts", "build_data.py"),
      "--owid-csv",
      csvPath,
      "--eia-fixture-dir",
      BASE_EIA,
      "--comtrade-fixture-dir",
      BASE_COMTRADE,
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

export function buildPublish({ csvContent = null, outDir = BASE_PUBLISH } = {}) {
  return runFixtureBuild({ csvContent, outDir });
}

export async function buildCustomPublish(csvContent) {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "oilstats-l2-"));
  tempDirs.push(tmp);
  const outDir = path.join(tmp, "publish");
  runFixtureBuild({ csvContent, outDir });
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

export async function chartInfo(page) {
  return page.evaluate(() => {
    const canvas = document.getElementById("chart");
    const chart = Chart.getChart(canvas);
    if (!chart) {
      return null;
    }
    return {
      labels: chart.data.labels.slice(),
      datasets: chart.data.datasets.map((dataset) => ({
        label: dataset.label,
        data: dataset.data.slice(),
        spanGaps: dataset.spanGaps,
      })),
      xTitle: chart.options.scales.x.title.text,
      yTitle: chart.options.scales.y.title.text,
      ariaLabel: canvas.getAttribute("aria-label"),
      role: canvas.getAttribute("role"),
    };
  });
}

export async function tableRows(page) {
  return page.$$eval("#comparison-body tr", (rows) =>
    rows.map((row) =>
      Array.from(row.cells).map((cell) => cell.textContent.replace(/\s+/g, " ").trim()),
    ),
  );
}

export async function top10Rows(page) {
  return page.$$eval("#top10-list li", (items) =>
    items.map((item) => item.textContent.replace(/\s+/g, " ").trim()),
  );
}

export async function waitMetricActive(page, metric) {
  await page.waitForFunction(
    (m) =>
      document.querySelector(`.metric-tab[data-metric="${m}"]`)?.getAttribute("aria-pressed") ===
      "true",
    metric,
  );
}

export async function selectYear(page, year) {
  await page.selectOption("#year-select", String(year));
}

export async function tooltipAt(page, datasetLabel, year) {
  await page.locator("#chart").scrollIntoViewIfNeeded();
  await page.waitForTimeout(50);
  const point = await page.evaluate(
    ([label, targetYear]) => {
      const chart = Chart.getChart(document.getElementById("chart"));
      const datasetIndex = chart.data.datasets.findIndex((item) => item.label === label);
      const index = chart.data.labels.indexOf(targetYear);
      if (datasetIndex < 0 || index < 0) {
        return null;
      }
      const element = chart.getDatasetMeta(datasetIndex).data[index];
      if (!element) {
        return null;
      }
      const rect = chart.canvas.getBoundingClientRect();
      return {
        x: rect.left + element.x * (rect.width / chart.width),
        y: rect.top + element.y * (rect.height / chart.height),
        debug: {
          ex: element.x,
          ey: element.y,
          cw: chart.width,
          ch: chart.height,
          rw: rect.width,
          rh: rect.height,
        },
      };
    },
    [datasetLabel, year],
  );
  if (!point) {
    return null;
  }
  await page.mouse.move(point.x, point.y);
  await page.waitForTimeout(150);
  const result = await page.evaluate(() => {
    const chart = Chart.getChart(document.getElementById("chart"));
    const tooltip = chart.tooltip;
    return {
      title: (tooltip.title || []).join(" "),
      lines: (tooltip.body || []).flatMap((item) => item.lines).join(" | "),
      opacity: tooltip.opacity,
    };
  });
  result.point = point;
  return result;
}

export async function setPeriod(page, start, end) {
  await page.fill("#start-year", String(start));
  await page.fill("#end-year", String(end));
}
