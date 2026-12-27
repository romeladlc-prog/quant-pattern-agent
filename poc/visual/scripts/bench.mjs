// Drawing speed with 1,000 and 10,000 bars, in headless Chromium over the production build. Run `npm run build` first.
// Usage: npm run bench -- [--json file]
import { writeFileSync } from "node:fs";
import { cpus } from "node:os";
import { fileURLToPath } from "node:url";
import { chromium } from "@playwright/test";
import { preview } from "vite";

const server = await preview({ root: fileURLToPath(new URL("..", import.meta.url)), preview: { port: 4179, strictPort: true, host: "127.0.0.1" }, logLevel: "error" });
const browser = await chromium.launch();
const results = [];
for (const bars of [1_000, 10_000]) {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  await page.route("**/api/v1/contexts", route => route.fulfill({ json: { timeframes: ["1Day"], feeds: [{ id: "synthetic", available: true, reason: null, tickers: ["NVDA"] }] } }));
  await page.goto(`http://127.0.0.1:4179/?bench=${bars}`);
  await page.waitForSelector("body[data-state=ready]");
  const load = await page.evaluate(() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => done(performance.now())))));
  const measured = await page.evaluate(async count => {
    const scale = window.quantChart.chart.timeScale(), frame = () => new Promise(done => requestAnimationFrame(done));
    /** Time from one frame to the next while `move` runs in each. */
    const frames = async (steps, move) => {
      const times = [];
      let last = await frame();
      for (let i = 0; i < steps; i++) { move(i); const now = await frame(); times.push(now - last); last = now; }
      return times;
    };
    const pan = await frames(120, i => scale.setVisibleLogicalRange({ from: count - 400 - i * 3, to: count - 200 - i * 3 }));
    const zoom = await frames(120, i => scale.setVisibleLogicalRange({ from: count - 100 - (count - 100) * i / 119, to: count }));
    const all = await frames(60, i => scale.setVisibleLogicalRange({ from: -i, to: count - i }));
    document.getElementById("replay-toggle").click();
    await frame();
    const next = document.getElementById("replay-next");
    // Script time of a step plus the frame that paints it.
    const replay = [];
    for (let i = 0; i < 60; i++) { const start = performance.now(); next.click(); await frame(); await new Promise(done => setTimeout(done)); replay.push(performance.now() - start); }
    return { pan, zoom, all, replay };
  }, bars);
  const session = await page.context().newCDPSession(page);
  await session.send("HeapProfiler.collectGarbage");
  const { usedSize } = await session.send("Runtime.getHeapUsage");
  const share = (values, q) => Number([...values].sort((a, b) => a - b)[Math.min(values.length - 1, Math.floor(values.length * q))].toFixed(1));
  results.push({ bars, load_ms: Math.round(load), heap_mb: Number((usedSize / 2 ** 20).toFixed(1)),
    ...Object.fromEntries(Object.entries(measured).map(([name, values]) => [`${name}_ms`, { p50: share(values, 0.5), p95: share(values, 0.95), max: share(values, 1) }])) });
  await page.close();
}
const report = { browser: `Chromium ${browser.version()} headless`, cpu: `${cpus()[0].model} x${cpus().length}`, viewport: "1440x1000", results };
await browser.close();
await server.close();
console.log(JSON.stringify(report, null, 1));
const out = process.argv.indexOf("--json");
if (out > 0) writeFileSync(process.argv[out + 1], `${JSON.stringify(report, null, 1)}\n`);
