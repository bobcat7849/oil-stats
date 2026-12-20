// L2 DOM/Integrationstests T1–T5, T8–T9 gegen Fixture-Build in Playwright (Chromium).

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
  selectYear,
  setPeriod,
  startServer,
  tableRows,
  tooltipAt,
  top10Rows,
  waitMetricActive,
} from "./helpers.mjs";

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

async function withCustomPublish(csvContent, fn) {
  const { outDir } = await buildCustomPublish(csvContent);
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

function countryLines(lines) {
  return lines.slice(1).map((line) => line.split(",")[0]);
}

test("TD-T1-06 Diagramm rendert Top-5-Länder aus Fixture", async () => {
  await withPage(async ({ page }) => {
    const info = await chartInfo(page);
    const labels = info.datasets.map((dataset) => dataset.label);
    assert.ok(labels.includes("Germany"));
    assert.ok(labels.includes("France"));
    assert.ok(!labels.includes("World"));
    assert.ok(!labels.some((label) => label.includes("(Region)")));
    const germany = info.datasets.find((dataset) => dataset.label === "Germany");
    const france = info.datasets.find((dataset) => dataset.label === "France");
    const idxGermany = info.labels.indexOf(2020);
    assert.equal(germany.data[idxGermany], 4 * 86000);
    const france2020 = france.data[france.data.length - 1];
    assert.equal(france2020, 1 * 86000);
    assert.ok(germany.data[idxGermany] > france2020);
  });
});

test("TD-T1-07 Achsen, Tooltip, Lücke sichtbar", async () => {
  await withPage(async ({ page }) => {
    const info = await chartInfo(page);
    assert.equal(info.xTitle, "Jahr");
    assert.equal(info.yTitle, "Tonnen pro Jahr");
    const germany = info.datasets.find((dataset) => dataset.label === "Germany");
    for (const year of [1990, 1995, 1999]) {
      assert.equal(germany.data[info.labels.indexOf(year)], null);
    }
    assert.equal(germany.data[info.labels.indexOf(1989)], 2 * 86000);
    assert.equal(germany.data[info.labels.indexOf(2000)], 2 * 86000);
    assert.equal(germany.spanGaps, false);

    const tooltip = await tooltipAt(page, "Germany", 2020);
    assert.ok(tooltip, "Tooltip nicht gefunden");
    assert.ok(tooltip.opacity > 0, "Tooltip nicht aktiv");
    assert.equal(tooltip.title, "2020");
    assert.match(tooltip.lines, /Germany/);
    assert.match(tooltip.lines, /344\.000/);
    assert.match(tooltip.lines, /Tonnen pro Jahr/);
  });
});

test("TD-T1-08 Seite lädt offline, same-origin und lang=de", async () => {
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
      "/data/production.json",
      "/data/metadata.json",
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

test("TD-T2-01 Erstanfrage ohne Lazy-Slices", async () => {
  await withPage(async ({ requests }) => {
    const paths = requestPaths(requests, baseUrl);
    for (const pathName of [
      "/data/countries.json",
      "/data/production.json",
      "/data/metadata.json",
    ]) {
      assert.ok(paths.includes(pathName), `fehlende Anfrage ${pathName}`);
    }
    for (const lazy of [
      "/data/consumption.json",
      "/data/import.json",
      "/data/export.json",
    ]) {
      assert.ok(!paths.includes(lazy), `Lazy-Slice schon geladen: ${lazy}`);
    }
  });
});

test("TD-T2-02 Wechsel lädt Slice genau einmal", async () => {
  await withPage(async ({ page, requests }) => {
    const consumptionCount = () =>
      requests.filter((url) => url.endsWith("/data/consumption.json")).length;
    assert.equal(consumptionCount(), 0);
    await page.click('.metric-tab[data-metric="consumption"]');
    await waitMetricActive(page, "consumption");
    assert.equal(consumptionCount(), 1);
    const info = await chartInfo(page);
    const germany = info.datasets.find((dataset) => dataset.label === "Germany");
    assert.equal(germany.data[info.labels.indexOf(2020)], 3 * 86000);

    await page.click('.metric-tab[data-metric="production"]');
    await waitMetricActive(page, "production");
    await page.click('.metric-tab[data-metric="consumption"]');
    await waitMetricActive(page, "consumption");
    assert.equal(consumptionCount(), 1, "zweiter Wechsel muss aus dem Cache kommen");
  });
});

test("TD-T2-03 Wechsel aktualisiert Diagramm und Achsen", async () => {
  await withPage(async ({ page }) => {
    const before = await chartInfo(page);
    await page.click('.metric-tab[data-metric="consumption"]');
    await waitMetricActive(page, "consumption");
    const after = await chartInfo(page);
    assert.equal(after.xTitle, "Jahr");
    assert.equal(after.yTitle, "Tonnen pro Jahr");
    const germany = after.datasets.find((dataset) => dataset.label === "Germany");
    assert.equal(germany.data[after.labels.indexOf(2020)], 3 * 86000);
    const germanyBefore = before.datasets.find((dataset) => dataset.label === "Germany");
    assert.notEqual(
      germany.data[after.labels.indexOf(2020)],
      germanyBefore.data[before.labels.indexOf(2020)],
    );
  });
});

test("TD-T2-04 Ölproduktion vorgewählt", async () => {
  await withPage(async ({ page }) => {
    assert.equal(
      await page.getAttribute('.metric-tab[data-metric="production"]', "aria-pressed"),
      "true",
    );
    assert.equal(
      await page.getAttribute('.metric-tab[data-metric="consumption"]', "aria-pressed"),
      "false",
    );
    const info = await chartInfo(page);
    const germany = info.datasets.find((dataset) => dataset.label === "Germany");
    assert.equal(germany.data[info.labels.indexOf(2020)], 4 * 86000);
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
    const info = await chartInfo(page);
    assert.ok(info.datasets.some((dataset) => dataset.label === "World (Region)"));
    const rows = await tableRows(page);
    const worldRow = rows.find((row) => row[1].startsWith("World"));
    assert.ok(worldRow, "World fehlt in der Tabelle");
    assert.match(worldRow[1], /Region/);
    assert.match(await page.textContent("#selected-countries"), /World\s*Region/);
  });
});

test("TD-T3-05 Auswahl ändert Diagramm sofort ohne Reload", async () => {
  await withPage(async ({ page, requests }) => {
    const selectedText = await page.textContent("#selected-countries");
    if (selectedText.includes("France")) {
      await page.locator('#selected-countries .chip-remove[aria-label="France entfernen"]').click();
    }
    const before = await chartInfo(page);
    const beforeCount = before.datasets.length;
    assert.ok(!before.datasets.some((dataset) => dataset.label === "France"));
    const requestCountBefore = requests.length;

    await page.locator('#country-results .result-item[data-name="France"]').click();
    const afterAdd = await chartInfo(page);
    assert.ok(afterAdd.datasets.some((dataset) => dataset.label === "France"));
    assert.equal(afterAdd.datasets.length, beforeCount + 1);
    assert.equal(requests.length, requestCountBefore);

    await page.locator('#selected-countries .chip-remove[aria-label="Germany entfernen"]').click();
    const afterRemove = await chartInfo(page);
    assert.ok(!afterRemove.datasets.some((dataset) => dataset.label === "Germany"));
    assert.equal(afterRemove.datasets.length, beforeCount);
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

async function tabUntil(page, predicate, label, max = 120) {
  for (let index = 0; index < max; index += 1) {
    await page.keyboard.press("Tab");
    const info = await activeInfo(page);
    assert.notEqual(info.outlineStyle, "none", `kein sichtbarer Fokus bei ${label}: ${JSON.stringify(info)}`);
    assert.ok(parseFloat(info.outlineWidth) >= 2, `Fokusrahmen zu dünn: ${JSON.stringify(info)}`);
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

    // Der fokussierte Treffer-Knopf bleibt fokussiert; Leertaste wählt wieder ab.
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

test("TD-T4-01 Standardzeitraum vollständiger verfügbarer Zeitraum", async () => {
  await withPage(async ({ page }) => {
    assert.equal(await page.inputValue("#start-year"), "1965");
    assert.equal(await page.inputValue("#end-year"), "2020");
    const info = await chartInfo(page);
    assert.equal(info.labels[0], 1965);
    assert.equal(info.labels[info.labels.length - 1], 2020);
  });
});

test("TD-T4-02 Startjahr nach Endjahr abgelehnt, Darstellung bleibt", async () => {
  await withPage(async ({ page }) => {
    await setPeriod(page, 2020, 1965);
    const error = page.locator("#period-error");
    assert.ok(await error.isVisible());
    assert.match(await error.textContent(), /Startjahr darf nicht nach dem Endjahr liegen/);
    const info = await chartInfo(page);
    assert.ok(info.labels.length > 0);
    const hasData = info.datasets.some((dataset) =>
      dataset.data.some((value) => value !== null),
    );
    assert.ok(hasData, "Diagramm darf nicht leer werden");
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
    const germanyTonnes = rowsTonnes.find((row) => row[1].startsWith("Germany"));
    assert.ok(germanyTonnes);
    assert.equal(germanyTonnes[2], "86.000");
    let info = await chartInfo(page);
    assert.equal(info.yTitle, "Tonnen pro Jahr");

    await page.check('input[name="unit"][value="barrels"]');
    const rowsBarrels = await tableRows(page);
    const germanyBarrels = rowsBarrels.find((row) => row[1].startsWith("Germany"));
    assert.equal(germanyBarrels[2], "11.732,6");
    info = await chartInfo(page);
    assert.equal(info.yTitle, "Barrel pro Jahr");
    const tooltip = await tooltipAt(page, "Germany", 2020);
    assert.ok(tooltip && tooltip.opacity > 0);
    assert.match(tooltip.lines, /11\.732,6/);
    assert.match(tooltip.lines, /Barrel pro Jahr/);
  });
});

test("TD-T4-04 Umrechnung t in Barrel und Tonnen", async () => {
  await withPage(async ({ page }) => {
    await page.click('.metric-tab[data-metric="export"]');
    await waitMetricActive(page, "export");
    await selectYear(page, 2020);
    let rows = await tableRows(page);
    let germany = rows.find((row) => row[1].startsWith("Germany"));
    assert.ok(germany, "Germany fehlt in der Export-Tabelle 2020");
    assert.equal(germany[2], "30.554,4");
    let info = await chartInfo(page);
    assert.equal(info.yTitle, "Tonnen pro Jahr");
    await page.check('input[name="unit"][value="barrels"]');
    rows = await tableRows(page);
    germany = rows.find((row) => row[1].startsWith("Germany"));
    assert.equal(germany[2], "4.168,4");
    info = await chartInfo(page);
    assert.equal(info.yTitle, "Barrel pro Jahr");
    const tooltip = await tooltipAt(page, "Germany", 2020);
    assert.ok(tooltip && tooltip.opacity > 0);
    assert.match(tooltip.lines, /4\.168,4/);
    assert.match(tooltip.lines, /Barrel pro Jahr/);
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

test("TD-T4-06 Zeitraum-Grenzen spiegeln aktive Metrik", async () => {
  await withPage(async ({ page }) => {
    await page.click('.metric-tab[data-metric="import"]');
    await waitMetricActive(page, "import");
    assert.equal(await page.inputValue("#start-year"), "2010");
    assert.equal(await page.inputValue("#end-year"), "2020");
    assert.equal(await page.getAttribute("#start-year", "min"), "2010");
    assert.equal(await page.getAttribute("#end-year", "max"), "2020");
    const info = await chartInfo(page);
    assert.equal(info.labels[0], 2010);
    assert.equal(info.labels[info.labels.length - 1], 2020);
    await page.click('.metric-tab[data-metric="export"]');
    await waitMetricActive(page, "export");
    assert.equal(await page.inputValue("#start-year"), "2010");
    assert.equal(await page.inputValue("#end-year"), "2020");
  });
});

test("TD-T4-07 de-DE-Zahlenformat in Tabelle und Tooltip", async () => {
  await withPage(async ({ page }) => {
    await selectYear(page, 1965);
    let rows = await tableRows(page);
    let germany = rows.find((row) => row[1].startsWith("Germany"));
    assert.equal(germany[2], "10.617.302");
    await page.check('input[name="unit"][value="barrels"]');
    rows = await tableRows(page);
    germany = rows.find((row) => row[1].startsWith("Germany"));
    assert.match(germany[2], /^\d{1,3}(\.\d{3})+,\d+$/);
    assert.equal(germany[2], "1.448.472,3");
    const tooltip = await tooltipAt(page, "Germany", 1965);
    assert.ok(tooltip && tooltip.opacity > 0);
    assert.match(tooltip.lines, /1\.448\.472,3/);
  });
});

test("TD-T5-01 Jahr-Standard ist jüngstes Jahr mit Daten", async () => {
  await withPage(async ({ page }) => {
    assert.equal(await page.inputValue("#year-select"), "2020");
    assert.match(await page.textContent("#table-caption"), /2020/);
    assert.match(await page.textContent("#top10-caption"), /2020/);
    const rows = await tableRows(page);
    assert.ok(rows.length > 0);
    const top = await top10Rows(page);
    assert.ok(top.length > 0);
  });
});

test("TD-T5-02 Initial absteigend, Umschaltung per Tastatur", async () => {
  await withPage(async ({ page }) => {
    let rows = await tableRows(page);
    assert.deepEqual(
      rows.slice(0, 3).map((row) => row[1]),
      ["World Region", "Germany", "France"],
    );
    assert.equal(rows[0][0], "1");
    assert.equal(await page.getAttribute("#value-header", "aria-sort"), "descending");
    assert.equal(await page.textContent("#sort-indicator"), "▼");

    await page.locator("#sort-value").focus();
    await page.keyboard.press("Enter");
    rows = await tableRows(page);
    assert.equal(await page.getAttribute("#value-header", "aria-sort"), "ascending");
    assert.equal(await page.textContent("#sort-indicator"), "▲");
    assert.equal(rows[0][1], "Kosovo");
    assert.equal(rows[rows.length - 1][1], "World Region");
  });
});

test("TD-T5-03 Tabellenzeilen, Rang und alphabetischer Tie-Break", async () => {
  const belgium = [2015, 2016, 2017, 2018, 2019, 2020]
    .map((year) => `Belgium,${year},BEL,11500000,4.0,1.0,5.0`)
    .join("\n");
  const csv = `${baseCsv().trimEnd()}\n${belgium}\n`;
  await withCustomPublish(csv, async ({ page }) => {
    const rows = await tableRows(page);
    assert.deepEqual(
      rows.slice(0, 4).map((row) => row[1]),
      ["World Region", "Belgium", "Germany", "France"],
    );
    assert.deepEqual(
      rows.slice(0, 4).map((row) => row[0]),
      ["1", "2", "3", "4"],
    );
    assert.deepEqual(
      rows.slice(0, 4).map((row) => row[2]),
      ["860.000", "344.000", "344.000", "86.000"],
    );
    for (const row of rows) {
      assert.equal(row.length, 3);
    }
    assert.match(rows[0][1], /Region/, "Welt ist Region und nimmt an der Tabelle teil");
  });
});

test("TD-T5-04 Top-10 enthält keine Regionen in jedem Jahr", async () => {
  await withPage(async ({ page }) => {
    for (const year of [2020, 2015]) {
      await selectYear(page, year);
      const items = await top10Rows(page);
      assert.ok(items.length > 0);
      assert.ok(!items.some((item) => item.startsWith("World")), `World in Top-10 ${year}`);
      assert.ok(!items.some((item) => item.startsWith("Europe")), `Europe in Top-10 ${year}`);
      if (year === 2020) {
        assert.ok(items.some((item) => item.startsWith("Germany")));
      }
      if (year === 2015) {
        assert.ok(items.some((item) => item.startsWith("France")));
      }
    }
  });
});

test("TD-T5-05 Einheit folgt Umschalter in Tabelle und Top-10", async () => {
  await withPage(async ({ page }) => {
    await selectYear(page, 2020);
    let rows = await tableRows(page);
    let germany = rows.find((row) => row[1].startsWith("Germany"));
    assert.equal(germany[2], "344.000");
    let top = await top10Rows(page);
    assert.ok(top.some((item) => item.includes("344.000 Tonnen pro Jahr")));

    await page.check('input[name="unit"][value="barrels"]');
    rows = await tableRows(page);
    germany = rows.find((row) => row[1].startsWith("Germany"));
    assert.equal(germany[2], "46.930,4");
    top = await top10Rows(page);
    assert.ok(top.some((item) => item.includes("46.930,4 Barrel pro Jahr")));
  });
});

test("TD-T5-06 Tabellensemantik", async () => {
  await withPage(async ({ page }) => {
    assert.equal(await page.locator("#comparison-table").count(), 1);
    assert.ok((await page.textContent("#comparison-table caption")).trim().length > 0);
    const headers = page.locator("#comparison-table thead th");
    assert.equal(await headers.count(), 3);
    for (let index = 0; index < 3; index += 1) {
      assert.equal(await headers.nth(index).getAttribute("scope"), "col");
    }
    const sortButton = page.locator("#comparison-table thead th button#sort-value");
    assert.equal(await sortButton.count(), 1);
    assert.equal(await sortButton.evaluate((element) => element.tagName), "BUTTON");
    assert.equal(await sortButton.getAttribute("tabindex"), null);
  });
});

test("TD-T9-11 Kosovo: Handel-Lücke, OWID sichtbar", async () => {
  await withPage(async ({ page }) => {
    let info = await chartInfo(page);
    let kosovo = info.datasets.find((dataset) => dataset.label === "Kosovo");
    assert.ok(kosovo, "Kosovo fehlt in Ölproduktion");
    assert.notEqual(kosovo.data[info.labels.indexOf(2020)], null);

    await page.click('.metric-tab[data-metric="consumption"]');
    await waitMetricActive(page, "consumption");
    info = await chartInfo(page);
    kosovo = info.datasets.find((dataset) => dataset.label === "Kosovo");
    assert.ok(kosovo, "Kosovo fehlt in Ölverbrauch");
    assert.notEqual(kosovo.data[info.labels.indexOf(2020)], null);

    for (const metric of ["import", "export"]) {
      await page.click(`.metric-tab[data-metric="${metric}"]`);
      await waitMetricActive(page, metric);
      const status = await page.textContent("#app-status");
      assert.doesNotMatch(status || "", /Fehler/);
      info = await chartInfo(page);
      kosovo = info.datasets.find((dataset) => dataset.label === "Kosovo");
      assert.ok(kosovo, `Kosovo-Datensatz fehlt in ${metric}`);
      assert.ok(
        kosovo.data.every((value) => value === null),
        `Kosovo-Handelsserie muss in ${metric} als Lücke null bleiben`,
      );
      await selectYear(page, 2020);
      const rows = await tableRows(page);
      assert.ok(
        !rows.some((row) => row[1].startsWith("Kosovo")),
        `Kosovo darf in ${metric} nicht in der Tabelle stehen`,
      );
    }
  });
});

test("TD-T9-15 Vier Metriken, Slices lazy geladen", async () => {
  await withPage(async ({ page, requests }) => {
    const count = (name) =>
      requests.filter((url) => url.endsWith(`/data/${name}.json`)).length;
    assert.equal(await page.locator(".metric-tab").count(), 4);
    assert.equal(count("import"), 0);
    assert.equal(count("export"), 0);

    await page.click('.metric-tab[data-metric="import"]');
    await waitMetricActive(page, "import");
    assert.equal(count("import"), 1);
    let info = await chartInfo(page);
    assert.equal(info.yTitle, "Tonnen pro Jahr");
    assert.equal(info.labels[0], 2010);
    assert.equal(info.labels[info.labels.length - 1], 2020);
    let germany = info.datasets.find((dataset) => dataset.label === "Germany");
    assert.ok(germany, "Germany fehlt im Import-Diagramm");
    assert.equal(germany.data[info.labels.indexOf(2020)], 12345.679);

    await page.click('.metric-tab[data-metric="export"]');
    await waitMetricActive(page, "export");
    assert.equal(count("export"), 1);
    info = await chartInfo(page);
    assert.equal(info.yTitle, "Tonnen pro Jahr");
    germany = info.datasets.find((dataset) => dataset.label === "Germany");
    assert.ok(germany, "Germany fehlt im Export-Diagramm");
    assert.equal(germany.data[info.labels.indexOf(2020)], 30554.441);
    assert.ok(
      info.datasets.some((dataset) => dataset.data.some((value) => value !== null)),
    );

    await page.click('.metric-tab[data-metric="production"]');
    await waitMetricActive(page, "production");
    await page.click('.metric-tab[data-metric="import"]');
    await waitMetricActive(page, "import");
    await page.click('.metric-tab[data-metric="export"]');
    await waitMetricActive(page, "export");
    assert.equal(count("import"), 1, "zweiter Import-Wechsel muss aus dem Cache kommen");
    assert.equal(count("export"), 1, "zweiter Export-Wechsel muss aus dem Cache kommen");
  });
});

test("TD-T9-16 Anzeige t → Barrel für beide Handels-Slices", async () => {
  await withPage(async ({ page }) => {
    await page.click('.metric-tab[data-metric="export"]');
    await waitMetricActive(page, "export");
    await selectYear(page, 2020);
    let rows = await tableRows(page);
    let germany = rows.find((row) => row[1].startsWith("Germany"));
    assert.ok(germany, "Germany fehlt in der Export-Tabelle 2020");
    assert.equal(germany[2], "30.554,4");
    let info = await chartInfo(page);
    assert.equal(info.yTitle, "Tonnen pro Jahr");

    await page.check('input[name="unit"][value="barrels"]');
    rows = await tableRows(page);
    germany = rows.find((row) => row[1].startsWith("Germany"));
    assert.equal(germany[2], "4.168,4");
    info = await chartInfo(page);
    assert.equal(info.yTitle, "Barrel pro Jahr");
    let tooltip = await tooltipAt(page, "Germany", 2020);
    assert.ok(tooltip && tooltip.opacity > 0);
    assert.match(tooltip.lines, /4\.168,4/);
    assert.match(tooltip.lines, /Barrel pro Jahr/);

    await page.check('input[name="unit"][value="tonnes"]');
    await page.click('.metric-tab[data-metric="import"]');
    await waitMetricActive(page, "import");
    await selectYear(page, 2020);
    rows = await tableRows(page);
    germany = rows.find((row) => row[1].startsWith("Germany"));
    assert.ok(germany, "Germany fehlt in der Import-Tabelle 2020");
    assert.equal(germany[2], "12.345,7");
    info = await chartInfo(page);
    assert.equal(info.yTitle, "Tonnen pro Jahr");

    await page.check('input[name="unit"][value="barrels"]');
    rows = await tableRows(page);
    germany = rows.find((row) => row[1].startsWith("Germany"));
    assert.equal(germany[2], "1.684,3");
    info = await chartInfo(page);
    assert.equal(info.yTitle, "Barrel pro Jahr");
    tooltip = await tooltipAt(page, "Germany", 2020);
    assert.ok(tooltip && tooltip.opacity > 0);
    assert.match(tooltip.lines, /1\.684,3/);
    assert.match(tooltip.lines, /Barrel pro Jahr/);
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
    assert.equal(
      await page.getAttribute("#link-comtrade", "href"),
      comtrade.url,
    );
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
