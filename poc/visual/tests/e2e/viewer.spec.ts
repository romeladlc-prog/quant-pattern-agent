import { expect, test, type Page } from "@playwright/test";
import type { Snapshot } from "../../src/api";
import { knownAt } from "../../src/known";

/** The first request of each context waits for the engine. */
const ENGINE = 150_000;
const open = async (page: Page, route = "#/NVDA/1Week/resumen") => {
  await page.goto(`/${route}`);
  await expect(page.locator("body")).toHaveAttribute("data-state", "ready", { timeout: ENGINE });
};
/** What the chart really draws: rows with a value in every series, and the markers' source. */
const drawn = (page: Page) => page.evaluate(() => window.quantChart.chart.panes().flatMap(pane => pane.getSeries()).map(series => series.data().length));
const problems = new WeakMap<Page, string[]>();

test.beforeEach(({ page, baseURL }) => {
  const found: string[] = [];
  problems.set(page, found);
  page.on("pageerror", error => found.push(error.message));
  page.on("request", request => { if (/^(http|ws)/.test(request.url()) && !request.url().startsWith(baseURL!)) found.push(`petición externa: ${request.url()}`); });
});
test.afterEach(({ page }) => expect(problems.get(page)).toEqual([]));

test("the eight routes open, and the pending ones show no result", async ({ page }) => {
  await open(page);
  const links = page.locator("#nav a");
  await expect(links).toHaveCount(8);
  await expect(page.locator("#synthetic")).toBeVisible();
  for (let i = 0; i < 8; i++) {
    await links.nth(i).click();
    await expect(links.nth(i)).toHaveAttribute("aria-current", "page");
    if (i < 3) await expect(page.locator(".card:visible").first()).toBeVisible();
    else {
      await expect(page.locator("#pending")).toContainText("Hasta entonces no se muestra ningún resultado");
      await expect(page.locator("#workspace")).toBeHidden();
      await expect(page.locator("#page .card")).toHaveCount(1);
    }
  }
  await page.reload();
  await expect(links.nth(7)).toHaveAttribute("aria-current", "page");
});

test("an asset left before it answered never appears under the new name", async ({ page }) => {
  await open(page, "#/AMD/1Week/resumen");
  const amd = await page.locator(".hero").textContent();
  await page.route("**/snapshot?ticker=NVDA*", async route => { await new Promise(done => setTimeout(done, 1500)); await route.continue().catch(() => undefined); });
  await page.selectOption("#ticker", "NVDA");
  await expect(page.locator("#workspace")).toBeHidden();
  await page.selectOption("#ticker", "AMD");
  await expect(page.locator("body")).toHaveAttribute("data-state", "ready");
  await page.waitForTimeout(2000);
  await expect(page.locator(".hero")).toHaveText(amd!);
  await expect(page.locator("#legend")).toContainText("AMD");
  await expect(page).toHaveTitle(/^AMD/);
});

test("replay draws nothing published later, in any layer", async ({ page }) => {
  await open(page);
  const total = Math.max(...await drawn(page));
  await page.click("#replay-toggle");
  await page.fill("#replay-date", "2023-10-02");
  await expect(page.locator("#status")).toContainText(` de ${total}`);
  const count = Number(/Barras (\d+) de/.exec((await page.locator("#status").textContent())!)![1]);
  expect(count).toBeLessThan(total);
  for (const rows of await drawn(page)) expect(rows).toBeLessThanOrEqual(count);
  await page.click("#replay-next");
  await expect(page.locator("#status")).toContainText(`Barras ${count + 1} de ${total}`);
  await page.click("#replay-back");
  await expect(page.locator("#status")).toContainText(`Barras ${count} de ${total}`);
  // Dragging the slider sends several positions in one frame; the last bar must stay in view.
  await page.evaluate(last => { const slider = document.getElementById("replay-slider") as HTMLInputElement;
    for (const index of [last - 30, last - 5, last + 20, last]) { slider.value = String(index); slider.dispatchEvent(new Event("input")); } }, count - 1);
  // The last bar's date is the legend's default and no hover can reach past it.
  const box = (await page.locator("#chart").boundingBox())!;
  const legend = await page.locator("#legend").textContent();
  // Two bars after the last one, wherever the chart has it once painted.
  const after = await page.evaluate(count => new Promise<number>(done => requestAnimationFrame(() => requestAnimationFrame(() =>
    done(window.quantChart.chart.timeScale().logicalToCoordinate((count + 1) as never)!)))), count);
  const range = await page.evaluate(() => window.quantChart.chart.timeScale().getVisibleLogicalRange()!);
  expect(range.to).toBeCloseTo(count + 6, 0);
  await page.mouse.move(box.x + after, box.y + 100);
  await expect(page.locator("#legend")).toHaveText(legend!);
  await page.click("#replay-toggle");
  await expect(page.locator("#status")).toContainText(`Barras ${total}`);
});

test("replay plays by itself and pauses", async ({ page }) => {
  await open(page);
  await page.click("#replay-toggle");
  const before = await page.locator("#replay-slider").inputValue();
  await page.click("#replay-play");
  await expect(page.locator("#replay-slider")).not.toHaveValue(before);
  await page.click("#replay-play");
  const paused = await page.locator("#replay-slider").inputValue();
  await page.waitForTimeout(1200);
  await expect(page.locator("#replay-slider")).toHaveValue(paused);
});

test("what the client filters equals what the engine computes as of that instant", async ({ request }) => {
  const ask = async (extra = "") => (await (await request.get(`/api/v1/snapshot?ticker=NVDA&timeframe=1Week${extra}`, { timeout: ENGINE })).json()) as Snapshot;
  const full = await ask(), decision = full.bars.available_at[95];
  const past = await ask(`&as_of=${encodeURIComponent(new Date(decision * 1000).toISOString())}`);
  const visible = (snapshot: Snapshot) => {
    const known = knownAt(snapshot, decision);
    return { bars: known.bars, swings: known.swings, patterns: known.patterns, series: Object.keys(snapshot.series).map(name => [name, known.series(name)]) };
  };
  expect(visible(full).bars.close).toHaveLength(96);
  expect(visible(full)).toEqual(visible(past));
});

test("Fibonacci and lines: draw, keep after reload, hide in the past, undo and clear", async ({ page }) => {
  await open(page);
  const box = (await page.locator("#chart").boundingBox())!, count = page.locator("#drawing-count");
  const draw = async (tool: string, ...points: [number, number][]) => {
    await page.click(`[data-tool=${tool}]`);
    for (const [x, y] of points) { await page.mouse.move(box.x + x, box.y + y); await page.mouse.click(box.x + x, box.y + y); }
  };
  await draw("fib", [300, 250], [500, 100]);
  await expect(count).toHaveText("1 dibujo");
  await expect(page.locator("[data-tool=fib]")).toHaveAttribute("aria-pressed", "false");
  await draw("trendline", [350, 220], [600, 150]);
  await draw("hline", [400, 180]);
  await expect(count).toHaveText("3 dibujos");
  await page.reload();
  await expect(page.locator("body")).toHaveAttribute("data-state", "ready");
  await expect(count).toHaveText("3 dibujos");
  await page.click("#replay-toggle");
  await expect(count).toHaveText("0 dibujos");
  await expect(page.locator("#undo")).toBeDisabled();
  await page.click("#replay-toggle");
  await expect(count).toHaveText("3 dibujos");
  await page.click("#clear");
  await expect(count).toHaveText("0 dibujos");
  await page.click("#undo");
  await expect(count).toHaveText("3 dibujos");
  await page.selectOption("#ticker", "AMD");
  await expect(page.locator("body")).toHaveAttribute("data-state", "ready", { timeout: ENGINE });
  await expect(count).toHaveText("0 dibujos");
});

test("a drawing can be made with the keyboard alone", async ({ page }) => {
  await open(page);
  await page.focus("[data-tool=fib]");
  await page.keyboard.press("Enter");
  await expect(page.locator("#chart")).toBeFocused();
  for (const key of ["Shift+ArrowLeft", "Shift+ArrowLeft", "Enter", "Shift+ArrowRight", "Shift+ArrowUp", "Enter"]) await page.keyboard.press(key);
  await expect(page.locator("#drawing-count")).toHaveText("1 dibujo");
  await page.focus("[data-tool=ray]");
  await page.keyboard.press("Enter");
  await page.keyboard.press("Escape");
  await expect(page.locator("[data-tool=ray]")).toHaveAttribute("aria-pressed", "false");
  await expect(page.locator("#drawing-count")).toHaveText("1 dibujo");
});

test("the replay says when a later split rescaled the prices", async ({ page }) => {
  await page.route("**/api/v1/snapshot*", async route => {
    const response = await route.fetch({ timeout: ENGINE }), snapshot = (await response.json()) as Snapshot;
    snapshot.price_adjustments = [{ type: "forward_split", known_at: snapshot.bars.available_at[120], split_ratio: 10 }];
    snapshot.data_status.unexplained_jumps = [snapshot.bars.available_at[120]];
    await route.fulfill({ response, json: snapshot });
  });
  await open(page);
  await expect(page.locator("#adjusted")).toBeHidden();
  await expect(page.locator("#jumps")).toContainText("sin operación societaria registrada");
  await page.click("#replay-toggle");
  await expect(page.locator("#jumps")).toBeHidden();
  const price = Number((await page.locator(".hero").textContent())!.split(" ")[0]);
  await expect(page.locator("#adjusted")).toBeVisible();
  const traded = /era ([\d.,]+)\.$/.exec((await page.locator("#adjusted").textContent())!)![1].replaceAll(",", "");
  // The panel rounds the rescaled price to cents, so ten times it is within five.
  expect(Math.abs(Number(traded) - price * 10)).toBeLessThanOrEqual(0.06);
});

test("layers are added and removed", async ({ page }) => {
  await open(page);
  const panes = () => page.evaluate(() => window.quantChart.chart.panes().length);
  const before = await panes();
  await page.uncheck("[data-layer=volume]");
  expect(await panes()).toBe(before - 1);
  await page.check("[data-layer=volatility]");
  await page.check("[data-layer=volume]");
  expect(await panes()).toBe(before + 1);
  await page.uncheck("[data-layer=mean_20]");
  await expect(page.locator("#legend")).not.toContainText("Media 20");
});

test("intraday views say which bars the engine leaves out", async ({ page }) => {
  await open(page, "#/NVDA/4Hour/resumen");
  await expect(page.locator("#short-bars")).toContainText("solo se ve la barra de la mañana");
  await page.click("[data-timeframe='1Week']");
  await expect(page.locator("body")).toHaveAttribute("data-state", "ready", { timeout: ENGINE });
  await expect(page.locator("#short-bars")).toBeHidden();
});

test("a pattern shows its evidence and never a probability", async ({ page }) => {
  await open(page, "#/NVDA/1Week/patrones");
  await page.locator("[data-pattern]").first().click();
  await expect(page.locator("#evidence")).toContainText("Convergencia");
  await expect(page.locator("#evidence")).not.toContainText(/probabilidad de (acierto|éxito)|%/i);
  await expect(page.locator("#evidence li").filter({ hasText: "_" })).toHaveCount(0);
});

test("an API failure is explained and can be retried", async ({ page }) => {
  let broken = true;
  await page.route("**/api/v1/snapshot*", route => (broken ? route.fulfill({ status: 500, json: { error: { code: "engine", message: "El motor falló." } } }) : route.continue()));
  await page.goto("/#/NVDA/1Week/resumen");
  await expect(page.locator("#message")).toContainText("El motor falló.");
  await expect(page.locator("#workspace")).toBeHidden();
  broken = false;
  await page.click("#retry");
  await expect(page.locator("body")).toHaveAttribute("data-state", "ready", { timeout: ENGINE });
});

test("a phone screen has no sideways scroll", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  for (const view of ["resumen", "patrones", "laboratorio", "ia"]) {
    await open(page, `#/NVDA/1Week/${view}`);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
  }
});

test("market data opens first when there are keys, and never looks synthetic", async ({ page }) => {
  let failing = true;
  await page.route("**/api/v1/contexts", async route => {
    const response = await route.fetch(), body = await response.json();
    for (const feed of body.feeds) feed.available = true;
    await route.fulfill({ response, json: body });
  });
  // The API of the tests has no keys: its synthetic answer is relabelled as SIP.
  await page.route("**/api/v1/snapshot*", async route => {
    const url = new URL(route.request().url());
    expect(url.searchParams.get("feed")).toBe("sip");
    if (failing) return route.fulfill({ status: 502, json: { error: { code: "provider_unauthorized", message: "Alpaca rechazó las claves del archivo .env." } } });
    url.searchParams.set("feed", "synthetic");
    const response = await route.fetch({ url: url.href, timeout: ENGINE }), snapshot = (await response.json()) as Snapshot;
    Object.assign(snapshot.context, { feed: "sip", source: "alpaca", is_synthetic: false, adjustment: "split_asof", benchmark: "SPY" });
    snapshot.data_status.state = "current";
    return route.fulfill({ response, json: snapshot });
  });
  await page.goto("/#/NVDA/1Week/resumen");
  await expect(page.locator("#message")).toContainText("Alpaca rechazó las claves");
  failing = false;
  await page.click("#retry");
  await expect(page.locator("body")).toHaveAttribute("data-state", "ready", { timeout: ENGINE });
  await expect(page.locator("#synthetic")).toBeHidden();
  await expect(page.locator("#status")).toContainText("Feed SIP");
  await expect(page.locator("#status")).toContainText("Ajuste Por splits");
  await expect(page.locator("#side")).toContainText("frente a SPY");
  await expect(page.locator("#ticker option")).toHaveCount(6);
});
