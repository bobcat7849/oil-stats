// L2 DOM/Integrationstests T1, T3–T5, T8–T10 gegen Fixture-Build in Playwright (Chromium).

import test, { after, before } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

import {
  BASE_PUBLISH,
  baseCsv,
  buildCustomPublish,
  buildPublish,
  chartInfo,
  launchChromium,
  openPage,
  requestPaths,
  selectPeriod,
  selectYear,
  startServer,
  tableRows,
  tooltipAt,
} from "./helpers.mjs";

const METRICS = ["production", "consumption", "import", "export"];
const METRIC_LABELS = {
  production: "Ölproduktion",
  consumption: "Ölverbrauch",
  import: "Ölimport",
  export: "Ölexport",
};

let browser;
let baseServer;
let baseUrl;

before(async () => {
  buildPublish();
  baseServer = await startServer(BASE_PUBLISH);
  baseUrl = baseServer.baseUrl;
  browser = await launchChromium();
});

after(async () => {
  if (browser) await browser.close();
  if (baseServer) await baseServer.stop();
});

async function withPage(fn, options = {}) {
  const session = await openPage(browser, options.baseUrl || baseUrl, options);
  try {
    return await fn(session);
  } finally {
    await session.close();
  }
}

async function withCustomPublish(csvContent, fn, options = {}) {
  const { outDir } = await buildCustomPublish(csvContent, options);
  const server = await startServer(outDir);
  try {
    const session = await openPage(browser, server.baseUrl);
    try {
      return await fn(session);
    } finally {
      await session.close();
    }
  } finally {
    await server.stop();
  }
}

async function selectedNames(page) {
  return page.$$eval("#selected-countries .selected-chip", (chips) =>
    chips.map((chip) => chip.querySelector("span")?.textContent.trim() || ""),
  );
}

async function ensureSelection(page, names) {
  const target = new Set(names);
  const current = await selectedNames(page);
  for (const name of names) {
    if (!current.includes(name)) {
      await page.locator(`#country-results .result-item[data-name="${name}"]`).click();
    }
  }
  const extras = (await selectedNames(page)).filter((name) => !target.has(name));
  for (const name of extras) {
    await page
      .locator(`#selected-countries .chip-remove[aria-label="${name} entfernen"]`)
      .click();
  }
  const result = await selectedNames(page);
  assert.deepEqual([...result].sort(), [...names].sort());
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
  assert.match(
    await page.locator("#selected-countries .selected-chip").textContent(),
    new RegExp(name),
  );
}

function dataset(info, label) {
  return info.datasets.find((item) => item.label === label);
}

test("TD-T1-06 Vorwahl fünf größte Länder in allen vier Diagrammen", async () => {
  await withPage(async ({ page }) => {
    for (const metric of METRICS) {
      const info = await chartInfo(page, metric);
      const labels = info.datasets.map((item) => item.label);
      assert.ok(labels.includes("Germany"), `Germany fehlt in ${metric}`);
      assert.ok(labels.includes("France"), `France fehlt in ${metric}`);
      assert.ok(!labels.includes("World"), `World ist in ${metric} vorgewählt`);
      assert.ok(
        !labels.some((label) => label.includes("(Region)")),
        `Region in ${metric} vorgewählt`,
      );
    }
  });
});

test("TD-T1-07 Achsen, Tooltip, Lücke in allen vier Diagrammen", async () => {
  await withPage(async ({ page }) => {
    for (const metric of METRICS) {
      const info = await chartInfo(page, metric);
      assert.equal(info.xTitle, "Jahr");
      assert.ok(
        info.yTitle.includes(METRIC_LABELS[metric]),
        `Achse ohne Metrik in ${metric}: ${info.yTitle}`,
      );
      assert.ok(
        info.yTitle.includes("Tonnen pro Jahr"),
        `Achse ohne Einheit in ${metric}: ${info.yTitle}`,
      );
      const germany = dataset(info, "Germany");
      assert.ok(germany, `Germany fehlt in ${metric}`);
    }

    const production = await chartInfo(page, "production");
    const productionGermany = dataset(production, "Germany");
    for (const year of [1990, 1995, 1999]) {
      assert.equal(productionGermany.data[production.labels.indexOf(year)], null);
    }
    assert.equal(productionGermany.data[production.labels.indexOf(1989)], 2 * 86000);
    assert.equal(productionGermany.data[production.labels.indexOf(2000)], 2 * 86000);
    assert.equal(productionGermany.spanGaps, false);

    const consumption = await chartInfo(page, "consumption");
    const consumptionGermany = dataset(consumption, "Germany");
    for (const year of [1990, 1995, 1999]) {
      assert.equal(consumptionGermany.data[consumption.labels.indexOf(year)], null);
    }

    for (const [metric, expected] of [
      ["production", 4 * 86000],
      ["consumption", 3 * 86000],
      ["import", 12345.679],
      ["export", 30554.441],
    ]) {
      const info = await chartInfo(page, metric);
      const germany = dataset(info, "Germany");
      assert.equal(germany.data[info.labels.indexOf(2020)], expected, metric);
      const tooltip = await tooltipAt(page, metric, "Germany", 2020);
      assert.ok(tooltip, `Tooltip nicht gefunden in ${metric}`);
      assert.ok(tooltip.opacity > 0, `Tooltip nicht aktiv in ${metric}`);
      assert.equal(tooltip.title, "2020");
      assert.match(tooltip.lines, /Germany/);
      assert.match(tooltip.lines, /Tonnen pro Jahr/);
      assert.match(tooltip.lines, /[0-9]/);
    }
  });
});

test("TD-T1-08 Seite lädt offline, same-origin, alle vier Slices und lang=de", async () => {
  await withPage(async ({ page, requests, blocked }) => {
    assert.equal(await page.getAttribute("html", "lang"), "de");
    assert.deepEqual(blocked, []);
    const paths = requestPaths(requests, baseUrl);
    const expected = [
      "/index.html",
      "/styles/main.css",
      "/lib/chart.umd.min.js",
      "/scripts/app.js",
      "/scripts/data.js",
      "/scripts/chart.js",
      "/data/countries.json",
      "/data/metadata.json",
      "/data/production.json",
      "/data/consumption.json",
      "/data/import.json",
      "/data/export.json",
    ];
    for (const pathName of expected) {
      assert.ok(paths.includes(pathName), `fehlende Anfrage ${pathName}`);
    }
    for (const url of requests) {
      assert.ok(url.startsWith(`${baseUrl}/`), `fremde Anfrage: ${url}`);
    }
  });
});

test("TD-T1-09 Quellen-Footer mit Datenstand", async () => {
  await withPage(async ({ page }) => {
    const footerText = (await page.textContent("#sources")).replace(/\s+/g, " ").trim();
    assert.match(footerText, /Our World in Data, CC BY 4\.0/);
    const metadata = await (await fetch(`${baseUrl}/data/metadata.json`)).json();
    assert.ok(footerText.includes(metadata.sources.owid.retrieved));
    const owidHref = await page.getAttribute("#link-owid", "href");
    const licenseHref = await page.getAttribute("#link-license", "href");
    assert.equal(owidHref, metadata.sources.owid.release_url);
    assert.equal(licenseHref, metadata.sources.owid.license_url);
  });
});

test("TD-T3-01 Suche filtert (auch mitten im Namen)", async () => {
  await withPage(async ({ page }) => {
    await page.fill("#country-search", "Germany");
    let names = await page.$$eval("#country-results .result-item", (buttons) =>
      buttons.map((button) => button.textContent.replace(/\s+/g, " ").trim()),
    );
    assert.deepEqual(names, ["Germany"]);
    await page.fill("#country-search", "many");
    names = await page.$$eval("#country-results .result-item", (buttons) =>
      buttons.map((button) => button.textContent.replace(/\s+/g, " ").trim()),
    );
    assert.deepEqual(names, ["Germany"]);
    await page.fill("#country-search", "zzzz");
    assert.equal(await page.locator("#country-results .result-item").count(), 0);
  });
});

test("TD-T3-02 1–10-Grenze oben mit Hinweis", async () => {
  const extra = [
    ["Austria", "AUT", "0.17"],
    ["Brazil", "BRA", "0.16"],
    ["Canada", "CAN", "0.15"],
    ["China", "CHN", "0.14"],
    ["India", "IND", "0.13"],
    ["Japan", "JPN", "0.12"],
    ["Mexico", "MEX", "0.11"],
    ["Norway", "NOR", "0.10"],
  ]
    .map(
      ([name, iso, value]) =>
        `${name},2020,${iso},1000000,${value},0.05,1.0`,
    )
    .join("\n");
  const csv = `${baseCsv().trimEnd()}\n${extra}\n`;
  await withCustomPublish(csv, async ({ page }) => {
    const selectedCount = () =>
      page.locator("#selected-countries .selected-chip").count();
    let guard = 0;
    while ((await selectedCount()) < 10 && guard < 20) {
      guard += 1;
      const unselected = page.locator('#country-results .result-item[aria-pressed="false"]');
      if ((await unselected.count()) === 0) break;
      await unselected.first().click();
    }
    assert.equal(await selectedCount(), 10);
    const remaining = page.locator('#country-results .result-item[aria-pressed="false"]');
    assert.ok((await remaining.count()) >= 1);
    await remaining.first().click();
    assert.equal(await selectedCount(), 10);
    const message = await page.textContent("#picker-message");
    assert.match(message, /höchstens 10/);
    assert.ok(
      (await page.locator('#country-results .result-item[aria-pressed="false"]').count()) >= 1,
    );
  });
});

test("TD-T3-03 1-Grenze unten mit Hinweis", async () => {
  await withPage(async ({ page }) => {
    const chips = page.locator("#selected-countries .selected-chip");
    while ((await chips.count()) > 1) {
      const remove = page.locator("#selected-countries .chip-remove").first();
      await remove.click();
    }
    assert.equal(await chips.count(), 1);
    const remainingName = (
      await page.textContent("#selected-countries .selected-chip")
    ).trim();
    await page.locator("#selected-countries .chip-remove").first().click();
    assert.equal(await chips.count(), 1);
    assert.match(await page.textContent("#picker-message"), /Mindestens ein/);
    assert.ok(
      (await page.textContent("#selected-countries")).includes(
        remainingName.replace(/\s*×\s*$/, "").trim(),
      ),
    );
  });
});

test("TD-T3-04 Regionen gekennzeichnet in Picker, Diagrammlegende, Tabelle", async () => {
  await withPage(async ({ page }) => {
    const worldButton = page
      .locator("#country-results .result-item")
      .filter({ hasText: /^World/ });
    assert.match(await worldButton.textContent(), /Region/);
    await worldButton.click();
    for (const metric of METRICS) {
      const info = await chartInfo(page, metric);
      assert.ok(
        info.datasets.some((item) => item.label === "World (Region)"),
        `World (Region) fehlt in ${metric}`,
      );
    }
    const rows = await tableRows(page);
    const worldRow = rows.find((row) => row[0].startsWith("World"));
    assert.ok(worldRow, "World fehlt in der Tabelle");
    assert.match(worldRow[0], /Region/);
    assert.match(await page.textContent("#selected-countries"), /World\s*Region/);
  });
});

test("TD-T3-05 Auswahl ändert alle vier Diagramme sofort ohne Reload", async () => {
  await withPage(async ({ page, requests }) => {
    const removeFrance = page.locator(
      '#selected-countries .chip-remove[aria-label="France entfernen"]',
    );
    if ((await removeFrance.count()) > 0) {
      await removeFrance.click();
    }
    const before = {};
    for (const metric of METRICS) {
      before[metric] = await chartInfo(page, metric);
      assert.ok(!before[metric].datasets.some((item) => item.label === "France"));
    }
    const requestCountBefore = requests.length;

    await page.locator('#country-results .result-item[data-name="France"]').click();
    for (const metric of METRICS) {
      const afterAdd = await chartInfo(page, metric);
      assert.ok(afterAdd.datasets.some((item) => item.label === "France"));
      assert.equal(afterAdd.datasets.length, before[metric].datasets.length + 1);
    }
    assert.equal(requests.length, requestCountBefore);

    await page.locator('#selected-countries .chip-remove[aria-label="Germany entfernen"]').click();
    for (const metric of METRICS) {
      const afterRemove = await chartInfo(page, metric);
      assert.ok(!afterRemove.datasets.some((item) => item.label === "Germany"));
    }
    assert.equal(requests.length, requestCountBefore);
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
      outlineStyle: style.outlineStyle,
      outlineWidth: style.outlineWidth,
      focusVisible: element.matches(":focus-visible"),
    };
  });
}

async function tabUntil(page, predicate, label, max = 160) {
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
      `Fokusrahmen zu dünn: ${JSON.stringify(info)}`,
    );
    assert.ok(info.focusVisible, `:focus-visible fehlt: ${JSON.stringify(info)}`);
    if (predicate(info)) {
      return info;
    }
  }
  throw new Error(`Ziel nicht per Tab erreicht: ${label}`);
}

test("TD-T3-06 Tastaturdurchlauf: Suche, Auswahl, Abwahl, Entfernen", async () => {
  await withPage(async ({ page }) => {
    const searchInfo = await tabUntil(
      page,
      (info) => info.id === "country-search",
      "country-search",
    );
    assert.equal(searchInfo.tag, "INPUT");
    await page.keyboard.type("World");
    const resultInfo = await tabUntil(
      page,
      (info) => info.className.includes("result-item") && info.text.startsWith("World"),
      "World-Treffer",
    );
    assert.ok(resultInfo.focusVisible);
    await page.keyboard.press("Enter");
    assert.ok((await page.textContent("#selected-countries")).includes("World"));
    const selectedAfterAdd = await page.locator("#selected-countries .selected-chip").count();

    const afterEnter = await activeInfo(page);
    assert.ok(afterEnter.className.includes("result-item"));
    await page.keyboard.press("Space");
    assert.equal(
      await page.locator("#selected-countries .selected-chip").count(),
      selectedAfterAdd - 1,
    );
    assert.ok(!(await page.textContent("#selected-countries")).includes("World"));
  });

  await withPage(async ({ page }) => {
    const before = await page.locator("#selected-countries .selected-chip").count();
    const removeInfo = await tabUntil(
      page,
      (info) => info.className.includes("chip-remove"),
      "Entfernen-Knopf",
    );
    assert.match(removeInfo.ariaLabel, /entfernen$/);
    await page.keyboard.press("Enter");
    assert.equal(
      await page.locator("#selected-countries .selected-chip").count(),
      before - 1,
    );
    const after = await activeInfo(page);
    assert.equal(after.id, "country-search", "Fokus kehrt zur Suche zurück");
  });
});

test("TD-T3-07 Picker ab 320 px bedienbar, kein horizontales Scrollen", async () => {
  await withPage(
    async ({ page }) => {
      const widths = await page.evaluate(() => ({
        doc: document.documentElement.scrollWidth,
        body: document.body.scrollWidth,
        inner: window.innerWidth,
      }));
      assert.ok(widths.doc <= widths.inner, JSON.stringify(widths));
      assert.ok(widths.body <= widths.inner, JSON.stringify(widths));
      const searchBox = await page.locator("#country-search").boundingBox();
      assert.ok(searchBox.x >= 0 && searchBox.x + searchBox.width <= 320);
      await page.fill("#country-search", "World");
      await page.locator("#country-results .result-item").first().click();
      assert.ok((await page.textContent("#selected-countries")).includes("World"));
    },
    { viewport: { width: 320, height: 640 } },
  );
});

test("TD-T4-01 Standardzeitraum 100 Jahre", async () => {
  await withPage(async ({ page }) => {
    assert.equal(await page.inputValue("#period-select"), "100");
    for (const metric of METRICS) {
      const info = await chartInfo(page, metric);
      assert.equal(info.labels[0], 1921);
      assert.equal(info.labels[info.labels.length - 1], 2020);
    }
    assert.equal(await page.inputValue("#year-select"), "2020");
  });
});

test("TD-T4-03 Umrechnung TWh → Tonnen → Barrel", async () => {
  const csv = baseCsv().replace(
    "Germany,2020,DEU,80000000,4.0,3.0,50.0",
    "Germany,2020,DEU,80000000,1.0,3.0,50.0",
  );
  assert.notEqual(csv, baseCsv());
  await withCustomPublish(csv, async ({ page }) => {
    const rowsTonnes = await tableRows(page);
    const germanyTonnes = rowsTonnes.find((row) => row[0].startsWith("Germany"));
    assert.ok(germanyTonnes);
    assert.equal(germanyTonnes[1], "86.000");
    assert.equal(germanyTonnes[2], "258.000");
    for (const metric of ["production", "consumption"]) {
      const info = await chartInfo(page, metric);
      assert.ok(info.yTitle.includes("Tonnen pro Jahr"));
    }

    await page.check('input[name="unit"][value="barrels"]');
    const rowsBarrels = await tableRows(page);
    const germanyBarrels = rowsBarrels.find((row) => row[0].startsWith("Germany"));
    assert.equal(germanyBarrels[1], "11.732,6");
    assert.equal(germanyBarrels[2], "35.197,8");
    for (const metric of ["production", "consumption"]) {
      const info = await chartInfo(page, metric);
      assert.ok(info.yTitle.includes("Barrel pro Jahr"));
    }
    const productionTooltip = await tooltipAt(page, "production", "Germany", 2020);
    assert.ok(productionTooltip && productionTooltip.opacity > 0);
    assert.match(productionTooltip.lines, /11\.732,6/);
    assert.match(productionTooltip.lines, /Barrel pro Jahr/);
    const consumptionTooltip = await tooltipAt(page, "consumption", "Germany", 2020);
    assert.ok(consumptionTooltip && consumptionTooltip.opacity > 0);
    assert.match(consumptionTooltip.lines, /35\.197,8/);
    assert.match(consumptionTooltip.lines, /Barrel pro Jahr/);
  });
});

test("TD-T4-04 Umrechnung t in Barrel", async () => {
  await withPage(async ({ page }) => {
    await selectYear(page, 2020);
    const rowsTonnes = await tableRows(page);
    const germanyTonnes = rowsTonnes.find((row) => row[0].startsWith("Germany"));
    assert.ok(germanyTonnes, "Germany fehlt in der Tabelle 2020");
    assert.equal(germanyTonnes[3], "12.345,7");
    assert.equal(germanyTonnes[4], "30.554,4");
    for (const metric of ["import", "export"]) {
      const info = await chartInfo(page, metric);
      assert.ok(info.yTitle.includes("Tonnen pro Jahr"));
    }

    await page.check('input[name="unit"][value="barrels"]');
    const rowsBarrels = await tableRows(page);
    const germanyBarrels = rowsBarrels.find((row) => row[0].startsWith("Germany"));
    assert.equal(germanyBarrels[3], "1.684,3");
    assert.equal(germanyBarrels[4], "4.168,4");
    for (const metric of ["import", "export"]) {
      const info = await chartInfo(page, metric);
      assert.ok(info.yTitle.includes("Barrel pro Jahr"));
    }
    const exportTooltip = await tooltipAt(page, "export", "Germany", 2020);
    assert.ok(exportTooltip && exportTooltip.opacity > 0);
    assert.match(exportTooltip.lines, /4\.168,4/);
    assert.match(exportTooltip.lines, /Barrel pro Jahr/);
    const importTooltip = await tooltipAt(page, "import", "Germany", 2020);
    assert.ok(importTooltip && importTooltip.opacity > 0);
    assert.match(importTooltip.lines, /1\.684,3/);
    assert.match(importTooltip.lines, /Barrel pro Jahr/);
  });
});

test("TD-T4-05 Umrechnungsfaktoren sichtbar am Umschalter", async () => {
  await withPage(async ({ page }) => {
    const factors = page.locator("#unit-factors");
    assert.ok(await factors.isVisible());
    const text = await factors.textContent();
    assert.match(text, /86\.000/);
    assert.match(text, /7,33/);
    assert.doesNotMatch(text, /365\.000/);
    const fieldsetText = await page
      .locator('fieldset:has(input[name="unit"])')
      .textContent();
    assert.match(fieldsetText, /86\.000/);
  });
});

test("TD-T4-07 de-DE-Zahlenformat in Tabelle und Tooltip aller vier Diagramme", async () => {
  await withPage(async ({ page }) => {
    await selectYear(page, 1965);
    let rows = await tableRows(page);
    let germany = rows.find((row) => row[0].startsWith("Germany"));
    assert.equal(germany[1], "10.617.302");
    await page.check('input[name="unit"][value="barrels"]');
    rows = await tableRows(page);
    germany = rows.find((row) => row[0].startsWith("Germany"));
    assert.match(germany[1], /^\d{1,3}(\.\d{3})+,\d+$/);
    assert.equal(germany[1], "1.448.472,3");

    await page.check('input[name="unit"][value="tonnes"]');
    await selectYear(page, 2020);
    const expected = {
      production: "344.000",
      consumption: "258.000",
      import: "12.345,7",
      export: "30.554,4",
    };
    for (const metric of METRICS) {
      const tooltip = await tooltipAt(page, metric, "Germany", 2020);
      assert.ok(tooltip && tooltip.opacity > 0, `Tooltip fehlt in ${metric}`);
      assert.equal(tooltip.title, "2020");
      assert.ok(
        tooltip.lines.includes(`Germany: ${expected[metric]} Tonnen pro Jahr`),
        `${metric}: ${tooltip.lines}`,
      );
    }
  });
});

test("TD-T4-08 Dropdown mit genau drei Optionen; keine Start-/Endjahr-Felder", async () => {
  await withPage(async ({ page }) => {
    const options = await page.$$eval("#period-select option", (items) =>
      items.map((item) => ({ value: item.value, text: item.textContent.trim() })),
    );
    assert.deepEqual(options, [
      { value: "100", text: "100 Jahre" },
      { value: "50", text: "50 Jahre" },
      { value: "25", text: "25 Jahre" },
    ]);
    assert.equal(await page.inputValue("#period-select"), "100");
    const dom = await page.evaluate(() => ({
      startYear: document.getElementById("start-year"),
      endYear: document.getElementById("end-year"),
      periodError: document.getElementById("period-error"),
      metricTabs: document.querySelectorAll(".metric-tab").length,
      metricHeading: document.getElementById("metric-heading"),
    }));
    assert.equal(dom.startYear, null);
    assert.equal(dom.endYear, null);
    assert.equal(dom.periodError, null);
    assert.equal(dom.metricTabs, 0);
    assert.equal(dom.metricHeading, null);
  });
});

test("TD-T4-09 Rollendes Fenster je Option, gemeinsam für alle vier Diagramme", async () => {
  await withPage(async ({ page, requests }) => {
    const requestCount = requests.length;
    const cases = [
      ["100 Jahre", 1921],
      ["50 Jahre", 1971],
      ["25 Jahre", 1996],
    ];
    for (const [option, expectedStart] of cases) {
      await selectPeriod(page, option);
      await page.waitForFunction(
        (start) => {
          const chart = Chart.getChart(document.getElementById("chart-production"));
          return Boolean(chart && chart.data.labels[0] === start);
        },
        expectedStart,
      );
      let referenceLabels = null;
      for (const metric of METRICS) {
        const info = await chartInfo(page, metric);
        assert.equal(info.labels[0], expectedStart, `${option}/${metric}`);
        assert.equal(info.labels[info.labels.length - 1], 2020, `${option}/${metric}`);
        if (referenceLabels === null) {
          referenceLabels = info.labels;
        } else {
          assert.deepEqual(info.labels, referenceLabels, `${option}/${metric}`);
        }
      }
      assert.equal(requests.length, requestCount);
    }
  });
});

test("TD-T4-10 Fensterende = datensatzweites Maximum; kein Klemmen am Datenbeginn", async () => {
  await withPage(async ({ page }) => {
    for (const metric of METRICS) {
      const info = await chartInfo(page, metric);
      assert.equal(info.labels[0], 1921);
      assert.equal(info.labels[info.labels.length - 1], 2020);
    }
    const production = await chartInfo(page, "production");
    const france = dataset(production, "France");
    const firstFranceIndex = production.labels.indexOf(2015);
    for (let index = 0; index < firstFranceIndex; index += 1) {
      assert.equal(france.data[index], null, `France-Lücke vor 2015 bei ${production.labels[index]}`);
    }
    assert.notEqual(france.data[firstFranceIndex], null);
  });

  const transformComtrade = (payload) => {
    for (const row of payload.data || []) {
      if (Number(row.refYear) === 2020) {
        row.refYear = 2019;
        row.period = "2019";
      }
    }
  };
  await withCustomPublish(
    null,
    async ({ page }) => {
      for (const metric of METRICS) {
        const info = await chartInfo(page, metric);
        assert.equal(info.labels[info.labels.length - 1], 2020, `Fensterende ${metric}`);
        assert.equal(info.labels[0], 1921, `Fensterbeginn ${metric}`);
      }
      const importInfo = await chartInfo(page, "import");
      const germany = dataset(importInfo, "Germany");
      assert.notEqual(
        germany.data[importInfo.labels.indexOf(2019)],
        null,
        "Comtrade-Fixture endet 2019",
      );
      assert.equal(germany.data[importInfo.labels.indexOf(2020)], null);
    },
    { transformComtrade },
  );
});

test("TD-T5-01 Referenzjahr-Standard und Vier-Spalten-Aufbau", async () => {
  await withPage(async ({ page }) => {
    assert.equal(await page.inputValue("#year-select"), "2020");
    assert.match(await page.textContent("#table-caption"), /2020/);
    const headers = await page.$$eval("#comparison-table thead th", (items) =>
      items.map((item) => item.textContent.replace(/\s+/g, " ").trim()),
    );
    assert.equal(headers.length, 5);
    assert.equal(headers[0], "Land bzw. Region");
    assert.match(headers[1], /Ölproduktion/);
    assert.match(headers[2], /Ölverbrauch/);
    assert.match(headers[3], /Ölimport/);
    assert.match(headers[4], /Ölexport/);
    for (const header of headers.slice(1)) {
      assert.match(header, /Tonnen pro Jahr/);
    }
    assert.ok(!headers.some((header) => /Rang/i.test(header)));
    const rows = await tableRows(page);
    assert.ok(rows.length > 0);
    for (const row of rows) {
      assert.equal(row.length, 5);
    }
    const dom = await page.evaluate(() => ({
      top10Heading: document.getElementById("top10-heading"),
      top10Caption: document.getElementById("top10-caption"),
      top10List: document.getElementById("top10-list"),
    }));
    assert.equal(dom.top10Heading, null);
    assert.equal(dom.top10Caption, null);
    assert.equal(dom.top10List, null);
  });
});

test("TD-T5-02 Initialsortierung, Klick-Toggle, inaktive Spalte startet absteigend", async () => {
  await withPage(async ({ page }) => {
    const worldButton = page.locator('#country-results .result-item[data-name="World"]');
    if ((await worldButton.getAttribute("aria-pressed")) !== "true") {
      await worldButton.click();
    }
    let rows = await tableRows(page);
    assert.deepEqual(
      rows.map((row) => row[0]),
      ["World Region", "Germany", "France", "Kosovo"],
    );
    assert.equal(await page.getAttribute("#header-production", "aria-sort"), "descending");
    assert.equal(await page.textContent("#sort-production .sort-indicator"), "▼");
    for (const metric of ["consumption", "import", "export"]) {
      assert.equal(await page.getAttribute(`#header-${metric}`, "aria-sort"), "none");
    }

    await page.locator("#sort-production").focus();
    await page.keyboard.press("Enter");
    rows = await tableRows(page);
    assert.equal(await page.getAttribute("#header-production", "aria-sort"), "ascending");
    assert.equal(await page.textContent("#sort-production .sort-indicator"), "▲");
    assert.deepEqual(
      rows.map((row) => row[0]),
      ["Kosovo", "France", "Germany", "World Region"],
    );

    await page.locator("#sort-consumption").click();
    rows = await tableRows(page);
    assert.equal(await page.getAttribute("#header-consumption", "aria-sort"), "descending");
    assert.equal(await page.getAttribute("#header-production", "aria-sort"), "none");
    assert.equal(await page.textContent("#sort-consumption .sort-indicator"), "▼");
    assert.equal(rows[0][0], "World Region");
    assert.equal(rows[rows.length - 1][0], "Kosovo");
  });
});

test("TD-T5-03 Zeilen = gewählte Länder/Regionen; alphabetischer Tie-Break", async () => {
  const belgium = [2015, 2016, 2017, 2018, 2019, 2020]
    .map((year) => `Belgium,${year},BEL,11500000,4.0,1.0,5.0`)
    .join("\n");
  const csv = `${baseCsv().trimEnd()}\n${belgium}\n`;
  await withCustomPublish(csv, async ({ page }) => {
    await ensureSelection(page, ["World", "Belgium", "Germany", "France"]);
    let rows = await tableRows(page);
    assert.deepEqual(
      rows.map((row) => row[0]),
      ["World Region", "Belgium", "Germany", "France"],
    );
    assert.deepEqual(
      rows.map((row) => row[1]),
      ["860.000", "344.000", "344.000", "86.000"],
    );
    for (const row of rows) {
      assert.equal(row.length, 5);
    }
    assert.match(rows[0][0], /Region/, "Welt ist Region und nimmt an der Tabelle teil");

    await page.locator("#sort-production").focus();
    await page.keyboard.press("Enter");
    rows = await tableRows(page);
    assert.deepEqual(
      rows.map((row) => row[0]),
      ["France", "Belgium", "Germany", "World Region"],
    );
    await page.keyboard.press("Enter");
    rows = await tableRows(page);
    assert.deepEqual(
      rows.map((row) => row[0]),
      ["World Region", "Belgium", "Germany", "France"],
    );
  });
});

test("TD-T5-05 Einheit folgt Umschalter in allen vier Spalten", async () => {
  await withPage(async ({ page }) => {
    await selectYear(page, 2020);
    let rows = await tableRows(page);
    let germany = rows.find((row) => row[0].startsWith("Germany"));
    assert.ok(germany);
    assert.deepEqual(germany.slice(1), ["344.000", "258.000", "12.345,7", "30.554,4"]);
    let headers = await page.$$eval("#comparison-table thead th .sort-label", (items) =>
      items.map((item) => item.textContent.trim()),
    );
    assert.equal(headers.length, 4);
    for (const header of headers) {
      assert.match(header, /Tonnen pro Jahr/);
    }

    await page.check('input[name="unit"][value="barrels"]');
    rows = await tableRows(page);
    germany = rows.find((row) => row[0].startsWith("Germany"));
    assert.deepEqual(germany.slice(1), ["46.930,4", "35.197,8", "1.684,3", "4.168,4"]);
    headers = await page.$$eval("#comparison-table thead th .sort-label", (items) =>
      items.map((item) => item.textContent.trim()),
    );
    for (const header of headers) {
      assert.match(header, /Barrel pro Jahr/);
    }
    for (const metric of METRICS) {
      const info = await chartInfo(page, metric);
      assert.ok(info.yTitle.includes("Barrel pro Jahr"), `${metric}: ${info.yTitle}`);
    }
  });
});

test("TD-T5-06 Tabellensemantik und aria-sort", async () => {
  await withPage(async ({ page }) => {
    assert.equal(await page.locator("#comparison-table").count(), 1);
    const caption = await page.textContent("#comparison-table caption");
    assert.ok(caption.trim().length > 0);
    const headers = page.locator("#comparison-table thead th");
    assert.equal(await headers.count(), 5);
    for (let index = 0; index < 5; index += 1) {
      assert.equal(await headers.nth(index).getAttribute("scope"), "col");
    }
    const buttons = page.locator("#comparison-table thead th button");
    assert.equal(await buttons.count(), 4);
    for (let index = 0; index < 4; index += 1) {
      assert.equal(await buttons.nth(index).evaluate((element) => element.tagName), "BUTTON");
    }
    assert.equal(await page.getAttribute("#header-production", "aria-sort"), "descending");
    assert.equal(await page.getAttribute("#header-consumption", "aria-sort"), "none");
    assert.equal(await page.getAttribute("#header-import", "aria-sort"), "none");
    assert.equal(await page.getAttribute("#header-export", "aria-sort"), "none");

    await page.locator("#sort-import").click();
    assert.equal(await page.getAttribute("#header-import", "aria-sort"), "descending");
    assert.equal(await page.getAttribute("#header-production", "aria-sort"), "none");
    await page.locator("#sort-import").click();
    assert.equal(await page.getAttribute("#header-import", "aria-sort"), "ascending");
  });
});

test("TD-T5-07 Leerzellen: «–»/«keine Daten», sortieren ans Ende", async () => {
  await withPage(async ({ page }) => {
    await selectYear(page, 2020);
    const rowsBefore = await tableRows(page);
    const kosovoBefore = rowsBefore.find((row) => row[0].startsWith("Kosovo"));
    assert.ok(kosovoBefore, "Kosovo fehlt in der Tabelle");
    assert.equal(kosovoBefore[1], "17.200");
    assert.equal(kosovoBefore[2], "8.600");
    assert.equal(kosovoBefore[3], "– keine Daten");
    assert.equal(kosovoBefore[4], "– keine Daten");

    const kosovoCell = await page.evaluate(() => {
      const row = Array.from(document.querySelectorAll("#comparison-body tr")).find(
        (item) => item.cells[0].textContent.trim().startsWith("Kosovo"),
      );
      return Array.from(row.cells).map((cell) => ({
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
        ariaHiddenDash: cell.querySelector("span[aria-hidden='true']")?.textContent.trim() || "",
      }));
    });
    assert.equal(kosovoCell[3].visible, "–");
    assert.equal(kosovoCell[3].hidden, "keine Daten");
    assert.equal(kosovoCell[3].ariaHiddenDash, "–");
    assert.equal(kosovoCell[4].visible, "–");
    assert.equal(kosovoCell[4].hidden, "keine Daten");

    for (const column of ["import", "export"]) {
      await page.locator(`#sort-${column}`).click();
      let rows = await tableRows(page);
      const cellIndex = column === "import" ? 3 : 4;
      const emptyNamesDesc = rows
        .filter((row) => row[cellIndex].includes("keine Daten"))
        .map((row) => row[0].replace(/\s*Region$/, ""));
      assert.ok(emptyNamesDesc.includes("Kosovo"), `${column} absteigend`);
      assert.deepEqual(emptyNamesDesc, [...emptyNamesDesc].sort());
      const firstEmpty = rows.findIndex((row) => row[cellIndex].includes("keine Daten"));
      assert.ok(rows.slice(firstEmpty).every((row) => row[cellIndex].includes("keine Daten")));

      await page.locator(`#sort-${column}`).click();
      rows = await tableRows(page);
      const emptyNamesAsc = rows
        .filter((row) => row[cellIndex].includes("keine Daten"))
        .map((row) => row[0].replace(/\s*Region$/, ""));
      assert.ok(emptyNamesAsc.includes("Kosovo"), `${column} aufsteigend`);
      assert.deepEqual(emptyNamesAsc, [...emptyNamesAsc].sort());
      const firstEmptyAsc = rows.findIndex((row) => row[cellIndex].includes("keine Daten"));
      assert.ok(rows.slice(firstEmptyAsc).every((row) => row[cellIndex].includes("keine Daten")));
      const kosovoRow = rows.find((row) => row[0].startsWith("Kosovo"));
      assert.equal(kosovoRow[cellIndex], "– keine Daten");
    }
  });
});

test("TD-T5-08 Referenzjahr wechseln", async () => {
  await withPage(async ({ page, requests }) => {
    const options = await page.$$eval("#year-select option", (items) =>
      items.map((item) => item.value),
    );
    assert.equal(options[0], "1965");
    assert.equal(options[options.length - 1], "2020");
    assert.equal(options.length, 2020 - 1965 + 1);
    const requestCount = requests.length;

    await selectYear(page, 2015);
    await page.waitForFunction(() =>
      document.getElementById("table-caption").textContent.includes("2015"),
    );
    const rows = await tableRows(page);
    const germany = rows.find((row) => row[0].startsWith("Germany"));
    assert.ok(germany);
    assert.deepEqual(germany.slice(1), [
      "172.000",
      "86.000",
      "– keine Daten",
      "– keine Daten",
    ]);
    const france = rows.find((row) => row[0].startsWith("France"));
    assert.ok(france);
    assert.equal(france[1], "43.000");
    assert.equal(france[2], "43.000");
    assert.equal(france[3], "– keine Daten");
    assert.equal(france[4], "– keine Daten");
    assert.equal(requests.length, requestCount);
  });
});

test("TD-T9-11 Kosovo: Lücke in allen vier Diagrammen gleichzeitig", async () => {
  await withPage(async ({ page }) => {
    await selectOnly(page, "Kosovo");
    const status = await page.textContent("#app-status");
    assert.doesNotMatch(status || "", /Fehler/);

    for (const metric of ["production", "consumption"]) {
      const info = await chartInfo(page, metric);
      const kosovo = dataset(info, "Kosovo");
      assert.ok(kosovo, `Kosovo fehlt in ${metric}`);
      assert.ok(
        kosovo.data.some((value) => value !== null),
        `Kosovo muss in ${metric} Daten zeigen`,
      );
      assert.ok(!(await page.locator(`#chart-empty-${metric}`).isVisible()));
    }
    for (const metric of ["import", "export"]) {
      const info = await chartInfo(page, metric);
      const kosovo = dataset(info, "Kosovo");
      assert.ok(kosovo, `Kosovo-Datensatz fehlt in ${metric}`);
      assert.ok(
        kosovo.data.every((value) => value === null),
        `Kosovo-Handelsserie muss in ${metric} als Lücke null bleiben`,
      );
      assert.ok(
        await page.locator(`#chart-empty-${metric}`).isVisible(),
        `Leerzustand-Hinweis fehlt in ${metric}`,
      );
    }
    const rows = await tableRows(page);
    assert.equal(rows.length, 1);
    assert.equal(rows[0][1], "17.200");
    assert.equal(rows[0][2], "8.600");
    assert.equal(rows[0][3], "– keine Daten");
    assert.equal(rows[0][4], "– keine Daten");
  });
});

test("TD-T9-15 Handels-Slices in der Erstanfrage", async () => {
  await withPage(async ({ page, requests }) => {
    const count = (name) =>
      requests.filter((url) => url.endsWith(`/data/${name}.json`)).length;
    for (const name of ["production", "consumption", "import", "export"]) {
      assert.equal(count(name), 1, `${name}.json nicht in der Erstanfrage`);
    }
    let germany = (await tableRows(page)).find((row) => row[0].startsWith("Germany"));
    assert.equal(germany[3], "12.345,7");
    assert.equal(germany[4], "30.554,4");
    let importInfo = await chartInfo(page, "import");
    assert.equal(dataset(importInfo, "Germany").data[importInfo.labels.indexOf(2020)], 12345.679);
    let exportInfo = await chartInfo(page, "export");
    assert.equal(
      dataset(exportInfo, "Germany").data[exportInfo.labels.indexOf(2020)],
      30554.441,
    );

    const requestCount = requests.length;
    await selectPeriod(page, "50 Jahre");
    await page.check('input[name="unit"][value="barrels"]');
    await selectYear(page, 2015);
    await page.locator("#sort-export").click();
    await page.locator('#country-results .result-item[data-name="World"]').click();
    await page.locator('#selected-countries .chip-remove[aria-label="France entfernen"]').click();
    assert.equal(requests.length, requestCount, "spätere Interaktion darf keinen Slice-Fetch auslösen");
    for (const name of ["production", "consumption", "import", "export"]) {
      assert.equal(count(name), 1, `Slice ${name} erneut geladen`);
    }
    await page.check('input[name="unit"][value="tonnes"]');
    await selectYear(page, 2020);
    germany = (await tableRows(page)).find((row) => row[0].startsWith("Germany"));
    assert.equal(germany[3], "12.345,7");
    assert.equal(germany[4], "30.554,4");
  });
});

test("TD-T9-16 Anzeige t → Barrel in den Handels-Tabellenspalten", async () => {
  await withPage(async ({ page }) => {
    await selectYear(page, 2020);
    let rows = await tableRows(page);
    let germany = rows.find((row) => row[0].startsWith("Germany"));
    assert.ok(germany, "Germany fehlt in der Tabelle 2020");
    assert.equal(germany[3], "12.345,7");
    assert.equal(germany[4], "30.554,4");
    let headers = await page.$$eval("#comparison-table thead th .sort-label", (items) =>
      items.map((item) => item.textContent.trim()),
    );
    assert.match(headers[2], /Ölimport/);
    assert.match(headers[2], /Tonnen pro Jahr/);
    assert.match(headers[3], /Ölexport/);
    assert.match(headers[3], /Tonnen pro Jahr/);

    await page.check('input[name="unit"][value="barrels"]');
    rows = await tableRows(page);
    germany = rows.find((row) => row[0].startsWith("Germany"));
    assert.equal(germany[3], "1.684,3");
    assert.equal(germany[4], "4.168,4");
    headers = await page.$$eval("#comparison-table thead th .sort-label", (items) =>
      items.map((item) => item.textContent.trim()),
    );
    assert.match(headers[2], /Ölimport/);
    assert.match(headers[2], /Barrel pro Jahr/);
    assert.match(headers[3], /Ölexport/);
    assert.match(headers[3], /Barrel pro Jahr/);
  });
});

test("TD-T9-17 Quellenausweis und Rohöl-Hinweis", async () => {
  await withPage(async ({ page }) => {
    const footerText = (await page.textContent("#sources")).replace(/\s+/g, " ").trim();
    assert.match(footerText, /Our World in Data, CC BY 4\.0/);
    assert.match(footerText, /UN Comtrade/);
    assert.match(footerText, /HS-Code 2709|HS 2709/);
    assert.match(footerText, /Rohöl/);
    assert.match(footerText, /enger/);
    assert.match(footerText, /Kondensate/);
    assert.match(footerText, /NGLs/);
    assert.match(footerText, /Öl-Import und Öl-Export|Ölimport/);
    const metadata = await (await fetch(`${baseUrl}/data/metadata.json`)).json();
    const comtrade = metadata.sources.comtrade;
    assert.ok(footerText.includes(comtrade.retrieved));
    assert.equal(await page.getAttribute("#link-comtrade", "href"), comtrade.url);
    assert.equal(
      await page.getAttribute("#link-comtrade-license", "href"),
      comtrade.license_url,
    );
    assert.equal(
      await page.getAttribute("#link-license", "href"),
      metadata.sources.owid.license_url,
    );
  });
});

test("TD-T10-01 Erstanfrage lädt alle vier Slices; kein obsoletes Bedienelement", async () => {
  await withPage(async ({ page, requests, blocked }) => {
    assert.deepEqual(blocked, []);
    const paths = requestPaths(requests, baseUrl);
    for (const pathName of [
      "/data/countries.json",
      "/data/metadata.json",
      "/data/production.json",
      "/data/consumption.json",
      "/data/import.json",
      "/data/export.json",
    ]) {
      assert.ok(paths.includes(pathName), `fehlende Anfrage ${pathName}`);
    }
    for (const name of ["production", "consumption", "import", "export"]) {
      const count = requests.filter((url) => url.endsWith(`/data/${name}.json`)).length;
      assert.equal(count, 1, `${name}.json Anzahl`);
    }

    let volume = 0;
    for (const relative of [
      "index.html",
      "styles/main.css",
      "data/countries.json",
      "data/metadata.json",
      "data/production.json",
      "data/consumption.json",
      "data/import.json",
      "data/export.json",
    ]) {
      volume += fs.statSync(path.join(BASE_PUBLISH, relative)).size;
    }
    assert.ok(volume <= 1.5 * 1024 * 1024, `Erstvolumen zu groß: ${volume} Bytes`);

    const obsolete = await page.evaluate(() => ({
      metricTabs: document.querySelectorAll(".metric-tab, .metric-tabs").length,
      metricHeading: document.getElementById("metric-heading"),
      startYear: document.getElementById("start-year"),
      endYear: document.getElementById("end-year"),
      periodError: document.getElementById("period-error"),
      top10Heading: document.getElementById("top10-heading"),
      top10Caption: document.getElementById("top10-caption"),
      top10List: document.getElementById("top10-list"),
    }));
    for (const [key, value] of Object.entries(obsolete)) {
      assert.ok(
        value === null || value === 0,
        `obsoletes DOM-Element vorhanden: ${key}`,
      );
    }
  });
});

test("TD-T10-02 Vier Diagramme, je Canvas, je Achsenbeschriftung", async () => {
  await withPage(async ({ page }) => {
    const order = await page.$$eval("main canvas", (canvases) =>
      canvases.map((canvas) => canvas.id),
    );
    assert.deepEqual(order, [
      "chart-production",
      "chart-consumption",
      "chart-import",
      "chart-export",
    ]);
    const headings = await page.$$eval(".chart-panel h2", (items) =>
      items.map((item) => item.textContent.trim()),
    );
    assert.deepEqual(headings, ["Ölproduktion", "Ölverbrauch", "Ölimport", "Ölexport"]);

    const instances = await page.evaluate(() =>
      ["production", "consumption", "import", "export"].map((metric) => {
        const canvas = document.getElementById(`chart-${metric}`);
        return Boolean(canvas && Chart.getChart(canvas));
      }),
    );
    assert.deepEqual(instances, [true, true, true, true]);

    let labels = null;
    for (const metric of METRICS) {
      const info = await chartInfo(page, metric);
      assert.ok(info.yTitle.includes(METRIC_LABELS[metric]), `${metric}: ${info.yTitle}`);
      assert.ok(info.yTitle.includes("Tonnen pro Jahr"), `${metric}: ${info.yTitle}`);
      if (labels === null) {
        labels = info.labels;
      } else {
        assert.deepEqual(info.labels, labels, `${metric} x-Achse`);
      }
    }
  });
});

test("TD-T10-03 Gemeinsame Länderauswahl, konsistente Farben", async () => {
  await withPage(async ({ page, requests }) => {
    const removeFrance = page.locator(
      '#selected-countries .chip-remove[aria-label="France entfernen"]',
    );
    if ((await removeFrance.count()) > 0) {
      await removeFrance.click();
    }
    const requestCount = requests.length;
    await page.locator('#country-results .result-item[data-name="France"]').click();
    const franceColors = [];
    const germanyColors = [];
    for (const metric of METRICS) {
      const info = await chartInfo(page, metric);
      const france = dataset(info, "France");
      const germany = dataset(info, "Germany");
      assert.ok(france, `France fehlt in ${metric}`);
      assert.ok(germany, `Germany fehlt in ${metric}`);
      franceColors.push(france.borderColor);
      germanyColors.push(germany.borderColor);
    }
    assert.equal(new Set(franceColors).size, 1, "France-Farbe nicht einheitlich");
    assert.equal(new Set(germanyColors).size, 1, "Germany-Farbe nicht einheitlich");
    assert.notEqual(franceColors[0], germanyColors[0]);

    await page.locator('#selected-countries .chip-remove[aria-label="Germany entfernen"]').click();
    for (const metric of METRICS) {
      const info = await chartInfo(page, metric);
      assert.ok(!info.datasets.some((item) => item.label === "Germany"), metric);
      assert.ok(info.datasets.some((item) => item.label === "France"), metric);
    }
    assert.equal(requests.length, requestCount);
  });
});

test("TD-T10-04 Tooltip je Diagramm", async () => {
  await withPage(async ({ page }) => {
    const expected = {
      production: "344.000",
      consumption: "258.000",
      import: "12.345,7",
      export: "30.554,4",
    };
    for (const metric of METRICS) {
      const tooltip = await tooltipAt(page, metric, "Germany", 2020);
      assert.ok(tooltip && tooltip.opacity > 0, `Tooltip fehlt in ${metric}`);
      assert.equal(tooltip.title, "2020");
      assert.match(tooltip.lines, /Germany/);
      assert.ok(
        tooltip.lines.includes(`Germany: ${expected[metric]} Tonnen pro Jahr`),
        `${metric}: ${tooltip.lines}`,
      );
    }
  });
});

test("TD-T10-05 Lücken in allen vier Diagrammen", async () => {
  await withPage(async ({ page }) => {
    for (const metric of METRICS) {
      const info = await chartInfo(page, metric);
      for (const item of info.datasets) {
        assert.equal(item.spanGaps, false, `${metric}/${item.label}`);
      }
      const germany = dataset(info, "Germany");
      assert.ok(germany, `Germany fehlt in ${metric}`);
      if (metric === "production" || metric === "consumption") {
        for (const year of [1990, 1995, 1999]) {
          assert.equal(
            germany.data[info.labels.indexOf(year)],
            null,
            `${metric}/${year}`,
          );
        }
      } else {
        for (const year of [1990, 1995, 2015]) {
          assert.equal(
            germany.data[info.labels.indexOf(year)],
            null,
            `${metric}/${year}`,
          );
        }
        assert.equal(
          germany.data[info.labels.indexOf(2020)],
          metric === "import" ? 12345.679 : 30554.441,
        );
      }
    }
  });
});

test("TD-T10-06 Jahre vor Serienbeginn = Lücke (Fenster nicht geklemmt)", async () => {
  await withPage(async ({ page }) => {
    for (const metric of METRICS) {
      const info = await chartInfo(page, metric);
      assert.equal(info.labels[0], 1921, metric);
      assert.equal(info.labels[info.labels.length - 1], 2020, metric);
    }
    for (const metric of ["production", "consumption"]) {
      const info = await chartInfo(page, metric);
      const france = dataset(info, "France");
      assert.ok(france, `France fehlt in ${metric}`);
      const firstIndex = info.labels.indexOf(2015);
      for (let index = 0; index < firstIndex; index += 1) {
        assert.equal(france.data[index], null, `${metric}/${info.labels[index]}`);
      }
      assert.notEqual(france.data[firstIndex], null, `${metric}/2015`);
    }
  });
});

test("TD-T8-04 Keine Drittanfragen nach dem Laden", async () => {
  await withPage(async ({ page, requests, blocked }) => {
    assert.deepEqual(blocked, []);
    const countAfterLoad = requests.length;
    await page.waitForTimeout(400);
    assert.equal(requests.length, countAfterLoad);
    assert.deepEqual(blocked, []);
    for (const url of requests) {
      assert.ok(url.startsWith(`${baseUrl}/`));
    }
  });
});

test("TD-T8-05 Seitenquellen same-origin, Chart.js lokal mit Version", async () => {
  await withPage(async ({ page, requests, blocked }) => {
    assert.deepEqual(blocked, []);
    const paths = requestPaths(requests, baseUrl);
    assert.ok(paths.includes("/lib/chart.umd.min.js"));
    const html = fs.readFileSync(path.join(BASE_PUBLISH, "index.html"), "utf8");
    assert.ok(!/cdn\./i.test(html));
    assert.ok(!/https?:\/\/[^"']*\.js/.test(html));
    const chartSource = fs.readFileSync(
      path.join(BASE_PUBLISH, "lib", "chart.umd.min.js"),
      "utf8",
    );
    assert.match(chartSource.slice(0, 300), /Chart\.js v4/);
    const scriptSrcs = await page.$$eval("script[src]", (scripts) =>
      scripts.map((script) => script.getAttribute("src")),
    );
    for (const src of scriptSrcs) {
      assert.ok(!/^https?:\/\//.test(src), `externes Script: ${src}`);
    }
  });
});
