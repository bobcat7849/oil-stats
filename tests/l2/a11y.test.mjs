// L3 a11y-Tests T7: axe-core, Tastatur, Kontrast, Diagramm-Alternative, Breitensweep, Browsermatrix.

import test, { after, before } from "node:test";
import assert from "node:assert/strict";
import AxeBuilder from "@axe-core/playwright";
import { webkit } from "playwright";

import {
  BASE_PUBLISH,
  buildPublish,
  chartInfo,
  launchChromium,
  openPage,
  selectYear,
  setPeriod,
  startServer,
  tableRows,
  waitMetricActive,
} from "./helpers.mjs";

let browser;
let server;
let baseUrl;

before(async () => {
  buildPublish();
  server = await startServer(BASE_PUBLISH);
  baseUrl = server.baseUrl;
  browser = await launchChromium();
});

after(async () => {
  if (browser) await browser.close();
  if (server) await server.stop();
});

async function withPage(fn, options = {}) {
  const session = await openPage(browser, options.baseUrl || baseUrl, options);
  try {
    return await fn(session);
  } finally {
    await session.close();
  }
}

async function analyzeAxe(page) {
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  return results;
}

async function setState(page, { metric, unit, empty = false }) {
  if (metric !== "production") {
    await page.click(`.metric-tab[data-metric="${metric}"]`);
    await waitMetricActive(page, metric);
  }
  if (unit === "barrels") {
    await page.check('input[name="unit"][value="barrels"]');
  }
  if (empty) {
    for (const name of ["Germany", "France"]) {
      const remove = page.locator(
        `#selected-countries .chip-remove[aria-label="${name} entfernen"]`,
      );
      if ((await remove.count()) > 0) {
        await remove.click();
      }
    }
    const minYear = metric === "production" || metric === "consumption" ? 1965 : 2010;
    await setPeriod(page, minYear, minYear);
    assert.ok(await page.locator("#chart-empty").isVisible());
  }
}

test("TD-T7-01 axe-core 0 Verletzungen auf jeder Ansicht", async () => {
  const metrics = ["production", "consumption", "import", "export"];
  const units = ["tonnes", "barrels"];
  for (const metric of metrics) {
    for (const unit of units) {
      for (const empty of [false, true]) {
        await withPage(async ({ page }) => {
          await setState(page, { metric, unit, empty });
          const results = await analyzeAxe(page);
          assert.equal(
            results.violations.length,
            0,
            `${metric}/${unit}/${empty ? "leer" : "standard"}: ` +
              JSON.stringify(
                results.violations.map((violation) => ({
                  id: violation.id,
                  impact: violation.impact,
                  nodes: violation.nodes.map((node) => node.target),
                })),
                null,
                2,
              ),
          );
        });
      }
    }
  }
});

async function activeInfo(page) {
  return page.evaluate(() => {
    const element = document.activeElement;
    const style = getComputedStyle(element);
    return {
      id: element.id,
      tag: element.tagName,
      className: typeof element.className === "string" ? element.className : "",
      text: (element.textContent || "").replace(/\s+/g, " ").trim(),
      ariaLabel: element.getAttribute("aria-label") || "",
      name: element.getAttribute("name") || "",
      value: element.value || "",
      outlineStyle: style.outlineStyle,
      outlineWidth: style.outlineWidth,
      focusVisible: element.matches(":focus-visible"),
    };
  });
}

async function tabUntil(page, predicate, label, max = 200) {
  for (let index = 0; index < max; index += 1) {
    await page.keyboard.press("Tab");
    const info = await activeInfo(page);
    assert.notEqual(
      info.outlineStyle,
      "none",
      `kein sichtbarer Fokus bei ${label}: ${JSON.stringify(info)}`,
    );
    assert.ok(
      parseFloat(info.outlineWidth) >= 2,
      `Fokusrahmen zu dünn bei ${label}: ${JSON.stringify(info)}`,
    );
    assert.ok(info.focusVisible, `:focus-visible fehlt bei ${label}`);
    if (predicate(info)) {
      return info;
    }
  }
  throw new Error(`Ziel nicht per Tab erreicht: ${label}`);
}

test("TD-T7-02 Tastatur komplett: sichtbarer Fokus, sinnvolle Reihenfolge, alle Aktionen", async () => {
  await withPage(async ({ page }) => {
    const consumptionTab = await tabUntil(
      page,
      (info) =>
        info.tag === "BUTTON" &&
        info.text === "Ölverbrauch",
      "Tab Ölverbrauch",
    );
    assert.ok(consumptionTab.focusVisible);
    await page.keyboard.press("Enter");
    await waitMetricActive(page, "consumption");

    const search = await tabUntil(
      page,
      (info) => info.id === "country-search",
      "Suchfeld",
    );
    assert.equal(search.tag, "INPUT");
    await page.keyboard.type("World");

    const startInput = await tabUntil(
      page,
      (info) => info.id === "start-year",
      "Startjahr",
    );
    assert.equal(startInput.tag, "INPUT");
    const endInput = await tabUntil(
      page,
      (info) => info.id === "end-year",
      "Endjahr",
    );
    assert.equal(endInput.tag, "INPUT");

    const tonnesRadio = await tabUntil(
      page,
      (info) => info.name === "unit" && info.value === "tonnes",
      "Einheit Tonnen",
    );
    assert.equal(tonnesRadio.tag, "INPUT");
    await page.keyboard.press("ArrowRight");
    await page.waitForFunction(
      () =>
        document.querySelector('input[name="unit"][value="barrels"]')?.checked === true &&
        Chart.getChart(document.getElementById("chart")).options.scales.y.title.text ===
          "Barrel pro Jahr",
    );

    const yearSelect = await tabUntil(
      page,
      (info) => info.id === "year-select",
      "Jahr-Auswahl",
    );
    assert.equal(yearSelect.tag, "SELECT");
    const yearBefore = await page.inputValue("#year-select");
    await page.keyboard.press("ArrowLeft");
    await page.waitForFunction(
      (previous) => document.getElementById("year-select").value !== previous,
      yearBefore,
    );

    const sortButton = await tabUntil(
      page,
      (info) => info.id === "sort-value",
      "Sortier-Knopf",
    );
    assert.equal(sortButton.tag, "BUTTON");
    const sortBefore = await page.getAttribute("#value-header", "aria-sort");
    await page.keyboard.press("Space");
    const sortAfter = await page.getAttribute("#value-header", "aria-sort");
    assert.notEqual(sortAfter, sortBefore);

    await tabUntil(
      page,
      (info) => info.id === "link-owid",
      "Quellenlink",
    );
  });
});

test("TD-T7-03 Textkontrast mindestens 4,5:1 überall", async () => {
  await withPage(async ({ page }) => {
    await setPeriod(page, 2020, 1965);
    assert.ok(await page.locator("#period-error").isVisible());
    const violations = await page.evaluate(() => {
      function parseColor(value) {
        const match = value.match(/rgba?\(([^)]+)\)/);
        if (!match) return null;
        const parts = match[1].split(/[, /]+/).filter(Boolean).map(Number);
        return {
          r: parts[0],
          g: parts[1],
          b: parts[2],
          a: parts.length > 3 ? parts[3] : 1,
        };
      }
      function channel(value) {
        const normalized = value / 255;
        return normalized <= 0.03928
          ? normalized / 12.92
          : Math.pow((normalized + 0.055) / 1.055, 2.4);
      }
      function luminance(color) {
        return 0.2126 * channel(color.r) + 0.7152 * channel(color.g) + 0.0722 * channel(color.b);
      }
      function blend(top, bottom) {
        const alpha = top.a;
        return {
          r: top.r * alpha + bottom.r * (1 - alpha),
          g: top.g * alpha + bottom.g * (1 - alpha),
          b: top.b * alpha + bottom.b * (1 - alpha),
          a: 1,
        };
      }
      function effectiveBackground(element) {
        const layers = [];
        let current = element;
        while (current) {
          const color = parseColor(getComputedStyle(current).backgroundColor);
          if (color && color.a > 0) {
            layers.push(color);
            if (color.a >= 0.999) break;
          }
          current = current.parentElement;
        }
        let result = { r: 255, g: 255, b: 255, a: 1 };
        for (let index = layers.length - 1; index >= 0; index -= 1) {
          result = blend(layers[index], result);
        }
        return result;
      }
      function ratio(foreground, background) {
        const bg = blend(foreground, background);
        const l1 = luminance(background);
        const l2 = luminance(bg);
        const light = Math.max(l1, l2);
        const dark = Math.min(l1, l2);
        return (light + 0.05) / (dark + 0.05);
      }
      function describe(element) {
        const id = element.id ? `#${element.id}` : "";
        const classes =
          typeof element.className === "string" && element.className.trim()
            ? `.${element.className.trim().split(/\s+/).join(".")}`
            : "";
        return `${element.tagName.toLowerCase()}${id}${classes}`;
      }

      const failures = [];
      const all = Array.from(document.querySelectorAll("*"));
      for (const element of all) {
        if (["SCRIPT", "STYLE", "CANVAS", "OPTION"].includes(element.tagName)) continue;
        if (element.closest("[hidden]")) continue;
        if (element.classList.contains("skip-link")) continue;
        const rects = element.getClientRects();
        if (rects.length === 0) continue;
        const style = getComputedStyle(element);
        if (style.visibility === "hidden" || style.display === "none" || style.opacity === "0") {
          continue;
        }
        const directText = Array.from(element.childNodes)
          .filter((node) => node.nodeType === Node.TEXT_NODE)
          .map((node) => node.textContent.trim())
          .join(" ")
          .trim();
        const hasPlaceholder =
          (element.tagName === "INPUT" || element.tagName === "TEXTAREA") &&
          element.getAttribute("placeholder");
        if (!directText && !hasPlaceholder) continue;
        const foreground = parseColor(style.color);
        if (!foreground) continue;
        const background = effectiveBackground(element);
        if (directText) {
          const contrast = ratio(foreground, background);
          if (contrast < 4.5) {
            failures.push({
              selector: describe(element),
              text: directText.slice(0, 60),
              contrast: Number(contrast.toFixed(2)),
            });
          }
        }
        if (hasPlaceholder) {
          const placeholder = parseColor(getComputedStyle(element, "::placeholder").color);
          if (placeholder) {
            const contrast = ratio(placeholder, background);
            if (contrast < 4.5) {
              failures.push({
                selector: `${describe(element)}::placeholder`,
                text: element.getAttribute("placeholder").slice(0, 60),
                contrast: Number(contrast.toFixed(2)),
              });
            }
          }
        }
      }
      return failures;
    });
    assert.deepEqual(violations, []);
  });
});

test("TD-T7-04 Diagramm-Alternative: Canvas role/aria-label und Tabelle", async () => {
  await withPage(async ({ page }) => {
    const info = await chartInfo(page);
    assert.equal(info.role, "img");
    assert.match(info.ariaLabel, /Liniendiagramm/);
    assert.match(info.ariaLabel, /Ölproduktion/);
    assert.match(info.ariaLabel, /Tonnen pro Jahr/);
    assert.match(info.ariaLabel, /Germany/);
    const rows = await tableRows(page);
    const germanRow = rows.find((row) => row[1].startsWith("Germany"));
    assert.ok(germanRow);
    assert.equal(germanRow[2], "344.000");
    const germany = info.datasets.find((dataset) => dataset.label === "Germany");
    assert.equal(germany.data[info.labels.indexOf(2020)], 344000);
  });
});

test("TD-T7-05 Breitensweep 320/375/768/1280/1920 ohne horizontales Scrollen", async () => {
  const chartWidths = [];
  for (const width of [320, 375, 768, 1280, 1920]) {
    await withPage(
      async ({ page }) => {
        const metrics = await page.evaluate(() => {
          const chart = Chart.getChart(document.getElementById("chart"));
          const rect = chart.canvas.getBoundingClientRect();
          return {
            doc: document.documentElement.scrollWidth,
            body: document.body.scrollWidth,
            inner: window.innerWidth,
            chartWidth: rect.width,
            chartHeight: rect.height,
            chartInternal: chart.width,
          };
        });
        assert.ok(metrics.doc <= metrics.inner, `${width}: ${JSON.stringify(metrics)}`);
        assert.ok(metrics.body <= metrics.inner, `${width}: ${JSON.stringify(metrics)}`);
        assert.ok(metrics.chartWidth <= width);
        assert.ok(metrics.chartHeight > 0);
        assert.ok(metrics.chartInternal > 0);
        chartWidths.push({ width, chartWidth: metrics.chartWidth });
      },
      { viewport: { width, height: 800 } },
    );
  }
  assert.ok(
    chartWidths[0].chartWidth < chartWidths[chartWidths.length - 1].chartWidth,
    "Diagramm resizes nicht mit der Breite",
  );
});

async function coreJourney(browserInstance) {
  const session = await openPage(browserInstance, baseUrl);
  try {
    const { page } = session;
    await page.click('.metric-tab[data-metric="consumption"]');
    await waitMetricActive(page, "consumption");
    await page.check('input[name="unit"][value="barrels"]');
    await selectYear(page, 2015);
    const rows = await tableRows(page);
    assert.ok(rows.some((row) => row[1].startsWith("Germany")));
    const info = await chartInfo(page);
    assert.equal(info.yTitle, "Barrel pro Jahr");
    assert.ok(info.datasets.some((dataset) => dataset.data.some((value) => value !== null)));
    await page.locator("#sort-value").focus();
    await page.keyboard.press("Enter");
    assert.equal(await page.getAttribute("#value-header", "aria-sort"), "ascending");
  } finally {
    await session.close();
  }
}

test("TD-T7-06 Browsermatrix Chromium und WebKit", async (t) => {
  await t.test("Chromium Kernpfade", async () => {
    await coreJourney(browser);
  });

  await t.test("WebKit Kernpfade", async (st) => {
    let webkitBrowser;
    try {
      webkitBrowser = await webkit.launch();
    } catch (error) {
      const message = String(error);
      if (
        /libevent|libatomic|missing dependencies|Host system is missing|Executable doesn't exist/i.test(
          message,
        )
      ) {
        st.skip(
          `WebKit nicht startbar in dieser Umgebung (bekanntes Fleet-Problem, fehlende Systembibliotheken): ${message.split("\n").find((line) => line.trim()) || message.slice(0, 120)}`,
        );
        return;
      }
      throw error;
    }
    try {
      await coreJourney(webkitBrowser);
    } finally {
      await webkitBrowser.close();
    }
  });
});
