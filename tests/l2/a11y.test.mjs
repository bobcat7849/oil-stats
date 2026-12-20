// L3 a11y-Tests T7/T12: axe-core-Matrix, Hidden-Data-Tables, Tastaturpfad, Kontrast,
// Canvas-Rolle/Label, Breitensweep, Browsermatrix.

import test, { after, before } from "node:test";
import assert from "node:assert/strict";
import AxeBuilder from "@axe-core/playwright";
import { webkit } from "playwright";

import {
  BASE_PUBLISH,
  buildPublish,
  chartInfo,
  chartTableRows,
  launchChromium,
  openPage,
  selectPeriod,
  selectYear,
  startServer,
  tableRows,
} from "./helpers.mjs";

const METRICS = ["production", "consumption", "import", "export"];
const METRIC_LABELS = {
  production: "Ölproduktion",
  consumption: "Ölverbrauch",
  import: "Ölimport",
  export: "Ölexport",
};
const deFormat = new Intl.NumberFormat("de-DE", {
  maximumFractionDigits: 1,
  minimumFractionDigits: 0,
});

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
  return new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
}

async function selectOnly(page, name) {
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
}

async function setState(page, { unit = "tonnes", period = "100", empty = false } = {}) {
  if (unit === "barrels") {
    await page.check('input[name="unit"][value="barrels"]');
  }
  await selectPeriod(page, period);
  if (empty) {
    await selectOnly(page, "Kosovo");
    assert.ok(await page.locator("#chart-empty-import").isVisible());
    assert.ok(await page.locator("#chart-empty-export").isVisible());
  }
}

test("TD-T12-01 axe-Matrix ohne Metrik-Dimension: 2 Einheiten × 3 Fenster × Leerzustand", async () => {
  for (const unit of ["tonnes", "barrels"]) {
    for (const period of ["100", "50", "25"]) {
      for (const empty of [false, true]) {
        await withPage(async ({ page }) => {
          await setState(page, { unit, period, empty });
          const results = await analyzeAxe(page);
          assert.equal(
            results.violations.length,
            0,
            `${unit}/${period}/${empty ? "leer" : "standard"}: ` +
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

async function tableMeta(page, metric) {
  return page.evaluate((metricName) => {
    const table = document.getElementById(`chart-table-${metricName}`);
    if (!table) return null;
    const wrapper = table.closest(".visually-hidden");
    const style = wrapper ? getComputedStyle(wrapper) : null;
    const rows = Array.from(table.querySelectorAll("tbody tr"));
    return {
      caption: table.querySelector("caption")?.textContent.trim() || "",
      headers: Array.from(table.querySelectorAll("thead th")).map((th) =>
        th.textContent.trim(),
      ),
      rowCount: table.querySelectorAll("tbody tr").length,
      firstYear: rows[0]?.querySelector("th")?.textContent.trim() || "",
      lastYear: rows.at(-1)?.querySelector("th")?.textContent.trim() || "",
      wrapperClass: wrapper ? wrapper.className : "",
      hidden: table.hidden || Boolean(table.closest("[hidden]")),
      style: style
        ? {
            position: style.position,
            width: style.width,
            height: style.height,
            overflow: style.overflow,
          }
        : null,
    };
  }, metric);
}

async function assertTablesMatchCharts(page, unitLabel) {
  for (const metric of METRICS) {
    const info = await chartInfo(page, metric);
    const meta = await tableMeta(page, metric);
    assert.ok(meta, `Datentabelle fehlt für ${metric}`);
    assert.equal(meta.wrapperClass, "visually-hidden", metric);
    assert.equal(meta.hidden, false, `Tabelle ${metric} darf nicht versteckt sein`);
    assert.ok(meta.style, `Wrapper-Stil fehlt für ${metric}`);
    assert.equal(meta.style.position, "absolute");
    assert.equal(meta.style.width, "1px");
    assert.equal(meta.style.height, "1px");
    assert.equal(meta.style.overflow, "hidden");
    assert.ok(meta.caption.includes(METRIC_LABELS[metric]), meta.caption);
    assert.ok(meta.caption.includes(unitLabel), meta.caption);
    assert.ok(meta.caption.includes(String(info.labels[0])), meta.caption);
    assert.ok(meta.caption.includes(String(info.labels.at(-1))), meta.caption);

    const expectedHeaders = ["Jahr", ...info.datasets.map((dataset) => dataset.label)];
    assert.deepEqual(meta.headers, expectedHeaders, `${metric}: Spaltenköpfe`);
    const rows = await chartTableRows(page, metric);
    assert.equal(rows.length, info.labels.length, `${metric}: Zeilenzahl`);
    assert.equal(meta.rowCount, info.labels.length, `${metric}: Tabellenzeilen`);
    assert.equal(meta.firstYear, String(info.labels[0]), `${metric}: erstes Jahr`);
    assert.equal(meta.lastYear, String(info.labels.at(-1)), `${metric}: letztes Jahr`);

    const mismatches = [];
    for (let yearIndex = 0; yearIndex < info.labels.length; yearIndex += 1) {
      if (rows[yearIndex][0] !== String(info.labels[yearIndex])) {
        mismatches.push({
          metric,
          year: info.labels[yearIndex],
          expected: String(info.labels[yearIndex]),
          actual: rows[yearIndex][0],
        });
      }
      for (let colIndex = 0; colIndex < info.datasets.length; colIndex += 1) {
        const dataset = info.datasets[colIndex];
        const value = dataset.data[yearIndex];
        const expected = value === null || value === undefined
          ? "– keine Daten"
          : deFormat.format(value);
        const actual = rows[yearIndex][colIndex + 1];
        if (actual !== expected) {
          mismatches.push({
            metric,
            year: info.labels[yearIndex],
            country: dataset.label,
            expected,
            actual,
          });
        }
      }
    }
    assert.deepEqual(mismatches.slice(0, 10), [], `${metric}: Tabellenwerte ≠ Diagrammdaten`);
  }
}

test("TD-T12-02 Hidden-Data-Table je Diagramm", async () => {
  await withPage(async ({ page }) => {
    await assertTablesMatchCharts(page, "Tonnen pro Jahr");

    const gaps = await page.evaluate(() => {
      const table = document.getElementById("chart-table-production");
      const headers = Array.from(table.querySelectorAll("thead th")).map((th) =>
        th.textContent.trim(),
      );
      const column = headers.indexOf("Germany");
      const result = [];
      for (const year of [1990, 1995, 1999]) {
        const row = Array.from(table.querySelectorAll("tbody tr")).find(
          (item) => item.querySelector("th")?.textContent.trim() === String(year),
        );
        const cell = row.cells[column];
        result.push({
          year,
          text: cell.textContent.replace(/\s+/g, " ").trim(),
          visible: Array.from(cell.childNodes)
            .filter(
              (node) =>
                !(
                  node.nodeType === Node.ELEMENT_NODE &&
                  node.classList.contains("visually-hidden")
                ),
            )
            .map((node) => node.textContent)
            .join("")
            .trim(),
          hidden: Array.from(cell.querySelectorAll(".visually-hidden"))
            .map((node) => node.textContent.trim())
            .join(" "),
        });
      }
      return result;
    });
    for (const gap of gaps) {
      assert.equal(gap.visible, "–", `Lücke ${gap.year}`);
      assert.equal(gap.hidden, "keine Daten", `Lücke ${gap.year}`);
    }

    await page.locator('#country-results .result-item[data-name="World"]').click();
    await assertTablesMatchCharts(page, "Tonnen pro Jahr");

    await selectPeriod(page, "50 Jahre");
    await page.waitForFunction(
      () =>
        document.querySelector("#chart-table-production tbody tr th")?.textContent.trim() ===
        "1971",
    );
    await assertTablesMatchCharts(page, "Tonnen pro Jahr");

    await page.check('input[name="unit"][value="barrels"]');
    await page.waitForFunction(
      () =>
        document.getElementById("chart-table-production")?.querySelector("caption")?.textContent
          .includes("Barrel pro Jahr") === true,
    );
    await assertTablesMatchCharts(page, "Barrel pro Jahr");
  });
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

test("TD-T12-03 Tastaturpfad über die neuen Bedienelemente", async () => {
  await withPage(async ({ page }) => {
    const search = await tabUntil(
      page,
      (info) => info.id === "country-search",
      "Suchfeld",
    );
    assert.equal(search.tag, "INPUT");
    await page.keyboard.type("World");
    const result = await tabUntil(
      page,
      (info) => info.className.includes("result-item") && info.text.startsWith("World"),
      "World-Treffer",
    );
    assert.ok(result.focusVisible);
    await page.keyboard.press("Enter");
    assert.ok((await page.textContent("#selected-countries")).includes("World"));

    const isUnit = (info) => info.name === "unit";
    const isYear = (info) => info.id === "year-select";
    const sortIds = [
      "sort-production",
      "sort-consumption",
      "sort-import",
      "sort-export",
    ];
    const isSort = (info) => sortIds.includes(info.id);

    const collect = async (predicate, label, later = []) => {
      for (let index = 0; index < 250; index += 1) {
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
        for (const item of later) {
          assert.ok(
            !item.predicate(info),
            `${item.name} kommt im Tastaturpfad vor ${label}`,
          );
        }
        if (predicate(info)) {
          return info;
        }
      }
      throw new Error(`Ziel nicht per Tab erreicht: ${label}`);
    };

    const periodInfo = await collect(
      (info) => info.id === "period-select",
      "Zeitraum-Auswahl",
      [
        { predicate: isUnit, name: "Einheiten-Radio" },
        { predicate: isYear, name: "Jahr-Auswahl" },
        { predicate: isSort, name: "Sortier-Kopf" },
      ],
    );
    assert.equal(periodInfo.tag, "SELECT");
    assert.equal(periodInfo.value, "100");
    await page.keyboard.press("ArrowDown");
    await page.waitForFunction(
      () => document.getElementById("period-select").value !== "100",
    );
    assert.equal(await page.inputValue("#period-select"), "50");
    await page.waitForFunction(
      () => Chart.getChart(document.getElementById("chart-production"))?.data.labels[0] === 1971,
    );

    const unitInfo = await collect(isUnit, "Einheiten-Radio", [
      { predicate: isYear, name: "Jahr-Auswahl" },
      { predicate: isSort, name: "Sortier-Kopf" },
    ]);
    assert.equal(unitInfo.tag, "INPUT");
    assert.equal(unitInfo.value, "tonnes");
    await page.keyboard.press("ArrowRight");
    await page.waitForFunction(
      () =>
        document.querySelector('input[name="unit"][value="barrels"]')?.checked === true &&
        Chart.getChart(document.getElementById("chart-production"))?.options.scales.y.title.text.includes(
          "Barrel pro Jahr",
        ) === true,
    );

    const yearInfo = await collect(isYear, "Jahr-Auswahl", [
      { predicate: isSort, name: "Sortier-Kopf" },
    ]);
    assert.equal(yearInfo.tag, "SELECT");
    const yearBefore = await page.inputValue("#year-select");
    await page.keyboard.press("ArrowLeft");
    await page.waitForFunction(
      (previous) => document.getElementById("year-select").value !== previous,
      yearBefore,
    );

    for (let index = 0; index < sortIds.length; index += 1) {
      const sortId = sortIds[index];
      const laterSorts = sortIds.slice(index + 1).map((id) => ({
        predicate: (info) => info.id === id,
        name: id,
      }));
      const sortInfo = await collect((info) => info.id === sortId, sortId, laterSorts);
      assert.equal(sortInfo.tag, "BUTTON");
      const metric = sortId.replace("sort-", "");
      const headerId = `header-${metric}`;
      const before = await page.getAttribute(`#${headerId}`, "aria-sort");
      await page.keyboard.press(index === 0 ? "Space" : "Enter");
      const expected = before === "descending" ? "ascending" : "descending";
      await page.waitForFunction(
        ([id, value]) => document.getElementById(id)?.getAttribute("aria-sort") === value,
        [headerId, expected],
      );
      if (metric !== "production") {
        assert.equal(
          await page.getAttribute("#header-production", "aria-sort"),
          "none",
        );
      }
    }

    await tabUntil(page, (info) => info.id === "link-owid", "Quellenlink");
  });
});

test("TD-T12-04 Canvas-Rolle und Label je Diagramm", async () => {
  await withPage(async ({ page }) => {
    for (const metric of METRICS) {
      const info = await chartInfo(page, metric);
      assert.equal(info.role, "img", metric);
      assert.ok(info.ariaLabel.includes("Liniendiagramm"), metric);
      assert.ok(info.ariaLabel.includes(METRIC_LABELS[metric]), info.ariaLabel);
      assert.ok(info.ariaLabel.includes("Tonnen pro Jahr"), info.ariaLabel);
      assert.ok(info.ariaLabel.includes("1921"), info.ariaLabel);
      assert.ok(info.ariaLabel.includes("2020"), info.ariaLabel);
      assert.ok(info.ariaLabel.includes("Germany"), info.ariaLabel);

      const table = await page.evaluate((metricName) => {
        const tableElement = document.getElementById(`chart-table-${metricName}`);
        const wrapper = tableElement?.closest(".visually-hidden");
        if (!tableElement || !wrapper) return null;
        return {
          caption: tableElement.querySelector("caption")?.textContent.trim() || "",
          hidden: tableElement.hidden || Boolean(tableElement.closest("[hidden]")),
          width: getComputedStyle(wrapper).width,
          height: getComputedStyle(wrapper).height,
          position: getComputedStyle(wrapper).position,
        };
      }, metric);
      assert.ok(table, `Hidden-Data-Table fehlt für ${metric}`);
      assert.equal(table.hidden, false);
      assert.equal(table.width, "1px");
      assert.equal(table.height, "1px");
      assert.equal(table.position, "absolute");
      assert.ok(table.caption.includes(METRIC_LABELS[metric]));
    }

    await selectPeriod(page, "50 Jahre");
    await page.check('input[name="unit"][value="barrels"]');
    await page.locator('#country-results .result-item[data-name="World"]').click();
    for (const metric of METRICS) {
      const info = await chartInfo(page, metric);
      assert.ok(info.ariaLabel.includes(METRIC_LABELS[metric]), info.ariaLabel);
      assert.ok(info.ariaLabel.includes("Barrel pro Jahr"), info.ariaLabel);
      assert.ok(info.ariaLabel.includes("1971"), info.ariaLabel);
      assert.ok(info.ariaLabel.includes("2020"), info.ariaLabel);
      assert.ok(info.ariaLabel.includes("World (Region)"), info.ariaLabel);
    }
  });
});

test("TD-T7-03 Textkontrast mindestens 4,5:1 überall", async () => {
  await withPage(async ({ page }) => {
    await selectOnly(page, "Kosovo");
    assert.ok(await page.locator("#chart-empty-import").isVisible());
    await page.locator('#selected-countries .chip-remove[aria-label="Kosovo entfernen"]').click();
    assert.ok(await page.locator("#picker-message").isVisible());
    assert.match(await page.textContent("#picker-message"), /Mindestens ein/);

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

test("TD-T7-05 Breitensweep 320/375/768/1280/1920 ohne horizontales Scrollen", async () => {
  const chartWidths = [];
  for (const width of [320, 375, 768, 1280, 1920]) {
    await withPage(
      async ({ page }) => {
        const metrics = await page.evaluate(() => {
          const canvases = ["production", "consumption", "import", "export"].map((metric) => {
            const canvas = document.getElementById(`chart-${metric}`);
            const chart = Chart.getChart(canvas);
            const rect = canvas.getBoundingClientRect();
            return {
              metric,
              width: rect.width,
              height: rect.height,
              internal: chart?.width ?? 0,
              chartHeight: chart?.height ?? 0,
            };
          });
          return {
            doc: document.documentElement.scrollWidth,
            body: document.body.scrollWidth,
            inner: window.innerWidth,
            canvases,
          };
        });
        assert.ok(metrics.doc <= metrics.inner, `${width}: ${JSON.stringify(metrics)}`);
        assert.ok(metrics.body <= metrics.inner, `${width}: ${JSON.stringify(metrics)}`);
        for (const canvas of metrics.canvases) {
          assert.ok(canvas.width > 0 && canvas.width <= width, `${width}/${canvas.metric}`);
          assert.ok(canvas.height > 0, `${width}/${canvas.metric}`);
          assert.ok(canvas.internal > 0, `${width}/${canvas.metric}`);
          assert.ok(canvas.chartHeight > 0, `${width}/${canvas.metric}`);
        }
        chartWidths.push({ width, chartWidth: metrics.canvases[0].width });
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
    await selectPeriod(page, "50 Jahre");
    await page.check('input[name="unit"][value="barrels"]');
    await selectYear(page, 2015);
    const rows = await tableRows(page);
    assert.ok(rows.some((row) => row[0].startsWith("Germany")));
    for (const metric of METRICS) {
      const info = await chartInfo(page, metric);
      assert.ok(info.yTitle.includes("Barrel pro Jahr"), `${metric}: ${info.yTitle}`);
      assert.equal(info.labels[0], 1971);
      assert.equal(info.labels.at(-1), 2020);
      assert.ok(info.datasets.some((dataset) => dataset.data.some((value) => value !== null)));
    }
    await page.locator("#sort-production").focus();
    await page.keyboard.press("Enter");
    assert.equal(await page.getAttribute("#header-production", "aria-sort"), "ascending");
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
