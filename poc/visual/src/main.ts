import "./style.css";
import { ApiError, fetchContexts, SnapshotClient, type Contexts, type Snapshot } from "./api";
import { LAYERS, PriceChart } from "./chart";
import { byId, h } from "./dom";
import { DrawingStore, SHORT, TOOLS } from "./drawings";
import { formatBar, formatDay, formatMoment, formatNumber, formatSigned, isoDate, word } from "./format";
import { knownAt, type Known } from "./known";
import { findReplayIndexForDate, nextReplayIndex, previousReplayIndex, REPLAY_SPEEDS, replaySpeedToMs, type ReplaySpeed } from "./vendor/openterminalui/shared/chart/replay";
import { overlayTool, type OverlayType } from "./vendor/talyx/drawings/registry";
import { laboratory, PAGES, patterns, pending, summary, type PatternFilter } from "./views";

interface Route { ticker: string; timeframe: string; page: string; feed: string }

const client = new SnapshotClient();
const store = new DrawingStore(localStorage);
let contexts: Contexts;
let route: Route;
let snapshot: Snapshot | null = null;
let known: Known | null = null;
/** Index of the last visible bar while replaying, null when everything published is shown. */
let replay: number | null = null;
let timer: number | undefined;
let filter: PatternFilter = { family: "", state: "" };
let selected: string | null = null;

const chart = new PriceChart(byId("chart"), store, { hover: showLegend, drawingsChanged: refreshDrawingButtons, toolDone: refreshTools });
/** Read by the browser tests and the benchmark, so they check what is drawn and not only the text around it. */
declare global { interface Window { quantChart: PriceChart } }
window.quantChart = chart;

// ── route: #/NVDA/1Day/resumen/sip ────────────────────────────────────────────

function readRoute(): Route {
  const [, ticker, timeframe, page, feed] = decodeURIComponent(location.hash).split("/");
  const available = contexts.feeds.filter(item => item.available);
  // Market data when there are keys for it, the simulator otherwise.
  const source = available.find(item => item.id === feed) ?? available.find(item => item.id === "sip") ?? available[0];
  return { feed: source.id, ticker: source.tickers.includes(ticker) ? ticker : source.tickers[0], timeframe: contexts.timeframes.includes(timeframe) ? timeframe : "1Day",
    page: PAGES.some(item => item.id === page) ? page : PAGES[0].id };
}
function go(change: Partial<Route>): void {
  const next = { ...route, ...change };
  location.hash = `#/${next.ticker}/${next.timeframe}/${next.page}/${next.feed}`;
}
function routeChanged(): void {
  const next = readRoute(), reload = !route || next.ticker !== route.ticker || next.timeframe !== route.timeframe || next.feed !== route.feed;
  if (!route || next.feed !== route.feed) byId("ticker").replaceChildren(...contexts.feeds.find(item => item.id === next.feed)!.tickers.map(ticker => h("option", { value: ticker }, ticker)));
  route = next;
  byId<HTMLSelectElement>("feed").value = route.feed;
  byId("synthetic").hidden = route.feed !== "synthetic";
  byId<HTMLSelectElement>("ticker").value = route.ticker;
  for (const button of document.querySelectorAll<HTMLButtonElement>("[data-timeframe]")) button.setAttribute("aria-pressed", String(button.dataset.timeframe === route.timeframe));
  for (const link of document.querySelectorAll<HTMLAnchorElement>("#nav a")) {
    link.href = `#/${route.ticker}/${route.timeframe}/${link.dataset.page}/${route.feed}`;
    if (link.dataset.page === route.page) link.setAttribute("aria-current", "page"); else link.removeAttribute("aria-current");
  }
  const page = PAGES.find(item => item.id === route.page)!;
  document.title = `${route.ticker} ${word(route.timeframe)} · ${page.title} · Quant`;
  if (reload) void load(); else render();
}

// ── data ──────────────────────────────────────────────────────────────────

/** The old asset is cleared before the new one is asked for, so nothing of it stays under the new name. */
async function load(): Promise<void> {
  stopReplay();
  snapshot = known = null; selected = null; replay = null;
  setState("loading", `${route.feed === "synthetic" ? "Calculando" : "Descargando y calculando"} ${route.ticker} ${word(route.timeframe)}…${route.feed === "synthetic" ? "" : " La primera vez puede tardar cerca de un minuto."}`);
  render();
  const asked = { ticker: route.ticker, timeframe: route.timeframe, feed: route.feed };
  try {
    const answer = await client.request(asked);
    if (!answer) return;
    snapshot = answer;
    store.open(`${asked.ticker}:${asked.feed}:${answer.context.adjustment}`);
    setState(answer.bars.open_time.length ? "ready" : "empty", "No hay barras para este activo y marco.");
    show(true);
  } catch (error) {
    setState("error", error instanceof ApiError ? error.message : "Error inesperado al cargar los datos.");
    if (!(error instanceof ApiError)) throw error;
  }
}
function setState(state: "loading" | "ready" | "empty" | "error", text: string): void {
  document.body.dataset.state = state;
  byId("message-text").textContent = state === "ready" ? "" : text;
  byId("message").hidden = state === "ready";
  byId("retry").hidden = state !== "error";
}
function show(fit = false): void {
  if (!snapshot?.bars.open_time.length) return;
  known = knownAt(snapshot, replay === null ? snapshot.context.as_of : snapshot.bars.available_at[replay]);
  if (selected && !known.patterns.some(item => item.id === selected)) selected = null;
  chart.select(null, false);
  chart.show(known, fit);
  render();
}

// ── render ────────────────────────────────────────────────────────────────

function render(): void {
  const page = PAGES.find(item => item.id === route.page)!, withChart = page.id === "resumen" || page.id === "patrones";
  byId("workspace").hidden = !withChart || !known;
  byId("page").hidden = withChart;
  byId("replay-bar").hidden = !known || Boolean(page.needs);
  refreshStatus();
  if (page.needs) byId("page").replaceChildren(...pending(page));
  else if (!known) { byId("page").replaceChildren(); byId("side").replaceChildren(); }
  else if (page.id === "laboratorio") byId("page").replaceChildren(...laboratory(known));
  else renderSide();
  refreshReplay();
  refreshDrawingButtons();
  showLegend(null);
}
function renderSide(): void {
  if (!known) return;
  const side = byId("side"), focused = document.activeElement instanceof HTMLElement && side.contains(document.activeElement) ? document.activeElement : null;
  const mark = focused?.dataset.pattern ? `[data-pattern="${CSS.escape(focused.dataset.pattern)}"]` : focused?.id ? `#${focused.id}` : null;
  const top = side.querySelector(".scroll")?.scrollTop ?? 0;
  if (route.page === "resumen") side.replaceChildren(...summary(known, id => { selected = id; go({ page: "patrones" }); }));
  else side.replaceChildren(...patterns(known, filter, selected, next => { filter = next; renderSide(); }, id => { selected = id; renderSide(); }));
  const scroll = side.querySelector(".scroll");
  if (scroll) scroll.scrollTop = top;
  if (mark) side.querySelector<HTMLElement>(mark)?.focus({ preventScroll: true });
  const pattern = known.patterns.find(item => item.id === selected) ?? null;
  chart.select(route.page === "patrones" ? pattern : null, route.page === "patrones" && replay === null);
}
function refreshStatus(): void {
  const status = byId("status");
  const traded = known?.tradedPrice;
  byId("adjusted").hidden = traded === undefined;
  byId("adjusted").textContent = traded === undefined ? "" : `Precios reajustados por una operación societaria posterior a esta fecha. ${traded === null ? "En ese momento se veían otros precios." : `El cierre que se veía entonces era ${formatNumber(traded)}.`}`;
  const jumps = known ? known.snapshot.data_status.unexplained_jumps.filter(time => time <= known!.decisionAt) : [];
  byId("jumps").hidden = !jumps.length;
  byId("jumps").textContent = jumps.length ? `Salto de precio sin operación societaria registrada: ${jumps.map(formatDay).join(", ")}. Puede faltar un split y falsear los indicadores.` : "";
  // The engine only takes full-length bars, and the regular session is six and a half hours.
  const short = { "4Hour": "En 4H solo se ve la barra de la mañana, de 9:30 a 13:30 de Nueva York. La de la tarde dura menos de 4 horas y el motor la excluye.",
    "1Hour": "En 1H falta la última media hora de cada sesión, porque el motor solo usa barras de una hora completa." }[route.timeframe];
  byId("short-bars").hidden = !known || !short || !snapshot?.data_status.partial_bars_excluded;
  byId("short-bars").textContent = short ?? "";
  if (!snapshot || !known) { status.replaceChildren(); return; }
  const { context, data_status: data } = snapshot, partial = data.partial_bars_excluded;
  const state = { synthetic: "Datos sintéticos", current: "Actualizado", stale: "Desactualizado", empty: "Sin datos" }[data.state];
  const items: [string, string][] = [["Estado", state], ["Fuente", word(context.source)], ["Feed", word(context.feed)],
    ["Sesión", context.session === "regular" ? "Regular" : context.session], ["Ajuste", word(context.adjustment)],
    ["Conocido hasta", formatMoment(known.decisionAt)], ["Barras", `${known.count}${replay === null ? "" : ` de ${data.complete_bars}`}${partial ? ` (${partial} excluidas por cortas o incompletas)` : ""}`]];
  status.dataset.kind = data.state;
  status.replaceChildren(...items.map(([name, value]) => h("span", {}, h("b", {}, name), ` ${value}`)));
}
function showLegend(index: number | null): void {
  const legend = byId("legend");
  if (!known?.count) { legend.replaceChildren(); return; }
  const i = index ?? known.count - 1, { bars } = known, previous = bars.close[i - 1];
  const value = (name: string) => known!.snapshot.series[name]?.values[i];
  legend.replaceChildren(h("b", {}, `${route.ticker} ${word(route.timeframe)}`), ` ${formatBar(bars.open_time[i], route.timeframe)}  A ${formatNumber(bars.open[i])}  Mx ${formatNumber(bars.high[i])}  Mn ${formatNumber(bars.low[i])}  C ${formatNumber(bars.close[i])} `,
    h("span", { class: previous && bars.close[i] < previous ? "down" : "up" }, previous ? formatSigned(bars.close[i] / previous - 1) : ""), `  Vol ${formatNumber(bars.volume[i], 0)}`,
    ...([["mean_20", "Media 20", "s1"], ["kalman_level", "Kalman", "s2"], ["support", "Soporte", "s3"], ["resistance", "Resistencia", "s5"]] as const)
      .filter(([name]) => chart.isOn(name === "support" || name === "resistance" ? "levels" : name)).map(([name, label, color]) => h("span", { class: "key" }, h("i", { class: `swatch ${color}` }), `${label} ${formatNumber(value(name))}`)));
}

// ── replay ────────────────────────────────────────────────────────────────

function startReplay(index: number): void { replay = index; show(true); }
function moveReplay(index: number): void { if (snapshot && replay !== null && index !== replay) { replay = index; show(); } }
function stopReplay(): void { clearInterval(timer); timer = undefined; }
function refreshReplay(): void {
  const on = replay !== null, last = (snapshot?.bars.open_time.length ?? 1) - 1;
  document.body.dataset.replay = String(on);
  byId("replay-toggle").textContent = on ? "Salir del replay" : "Iniciar replay";
  byId("replay-controls").hidden = !on;
  byId("replay-play").textContent = timer === undefined ? "Reproducir" : "Pausar";
  byId<HTMLButtonElement>("replay-back").disabled = !replay;
  byId<HTMLButtonElement>("replay-next").disabled = byId<HTMLButtonElement>("replay-play").disabled = replay === last;
  const slider = byId<HTMLInputElement>("replay-slider"), date = byId<HTMLInputElement>("replay-date");
  slider.max = String(last);
  if (replay === null || !snapshot) return;
  slider.value = String(replay);
  slider.setAttribute("aria-valuetext", formatBar(snapshot.bars.open_time[replay], route.timeframe));
  date.min = isoDate(snapshot.bars.open_time[0]); date.max = isoDate(snapshot.bars.open_time[last]);
  if (document.activeElement !== date) date.value = isoDate(snapshot.bars.open_time[replay]);
}
function togglePlay(): void {
  if (timer !== undefined) stopReplay();
  else timer = window.setInterval(() => {
    const last = snapshot!.bars.open_time.length - 1;
    if (nextReplayIndex(replay!, last + 1) === last) stopReplay();
    moveReplay(nextReplayIndex(replay!, last + 1));
  }, replaySpeedToMs(byId<HTMLSelectElement>("replay-speed").value as ReplaySpeed));
  refreshReplay();
}

// ── toolbar ───────────────────────────────────────────────────────────────

function refreshTools(): void {
  for (const button of document.querySelectorAll<HTMLButtonElement>("[data-tool]")) button.setAttribute("aria-pressed", String(button.dataset.tool === chart.tool));
}
function refreshDrawingButtons(): void {
  refreshTools();
  byId<HTMLButtonElement>("undo").disabled = !known || !store.canUndo(known.decisionAt);
  const count = known ? store.visibleAt(known.decisionAt).length : 0;
  byId<HTMLButtonElement>("clear").disabled = count === 0;
  byId("drawing-count").textContent = `${count} ${count === 1 ? "dibujo" : "dibujos"}${store.persisted ? "" : " · el navegador no permite guardarlos"}`;
}
function setTheme(theme: string): void {
  document.documentElement.dataset.theme = theme;
  byId("theme").textContent = theme === "dark" ? "Tema claro" : "Tema oscuro";
  chart.applyTheme();
}

function build(): void {
  byId("feed").replaceChildren(...contexts.feeds.map(feed => h("option", { value: feed.id, disabled: !feed.available, title: feed.reason }, `${word(feed.id)}${feed.available ? "" : " (sin claves)"}`)));
  byId("timeframes").replaceChildren(...contexts.timeframes.map(timeframe => h("button", { type: "button", "data-timeframe": timeframe, click: () => go({ timeframe }) }, word(timeframe))));
  byId("nav").replaceChildren(...PAGES.map(page => h("a", { href: "#", "data-page": page.id }, page.title, page.needs ? h("small", {}, "pendiente") : null)));
  byId("tools").replaceChildren(...TOOLS.map(tool => h("button", { type: "button", "data-tool": tool, title: overlayTool(tool).label, click: () => { chart.arm(chart.tool === tool ? null : tool as OverlayType); refreshTools(); } }, SHORT[tool as OverlayType] ?? overlayTool(tool).label)));
  byId("layers").replaceChildren(...LAYERS.map(layer => h("label", {}, h("input", { type: "checkbox", "data-layer": layer.id, checked: layer.on, change: event => { chart.setLayer(layer.id, (event.target as HTMLInputElement).checked); showLegend(null); } }), layer.label)));
  byId("replay-speed").replaceChildren(...REPLAY_SPEEDS.map(speed => h("option", { value: speed, selected: speed === "1x" }, speed)));

  const click = (id: string, action: () => void) => byId(id).addEventListener("click", action);
  byId("ticker").addEventListener("change", event => go({ ticker: (event.target as HTMLSelectElement).value }));
  byId("feed").addEventListener("change", event => go({ feed: (event.target as HTMLSelectElement).value }));
  click("retry", () => void load());
  click("theme", () => { const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark"; setTheme(next); try { localStorage.setItem("quant-viewer:theme", next); } catch { /* the theme just is not remembered */ } });
  click("fit", () => chart.fit()); click("fit-all", () => chart.fitAll());
  click("undo", () => { store.undo(); chart.showDrawings(); refreshDrawingButtons(); });
  click("clear", () => { store.clear(known!.decisionAt); chart.showDrawings(); refreshDrawingButtons(); });
  byId("magnet").addEventListener("change", event => chart.setMagnet((event.target as HTMLInputElement).checked));
  click("replay-toggle", () => { stopReplay(); if (replay === null) startReplay(Math.floor(snapshot!.bars.open_time.length * 0.6)); else { replay = null; show(true); } });
  click("replay-back", () => { stopReplay(); moveReplay(previousReplayIndex(replay!, snapshot!.bars.open_time.length)); });
  click("replay-next", () => { stopReplay(); moveReplay(nextReplayIndex(replay!, snapshot!.bars.open_time.length)); });
  click("replay-play", togglePlay);
  byId("replay-speed").addEventListener("change", () => { if (timer !== undefined) { stopReplay(); togglePlay(); } });
  byId("replay-slider").addEventListener("input", event => { stopReplay(); moveReplay(Number((event.target as HTMLInputElement).value)); });
  byId("replay-date").addEventListener("change", event => {
    // The vendored search compares UTC dates; New York noon falls on the same date in both.
    const rows = snapshot!.bars.open_time.map(time => ({ time: Date.parse(`${isoDate(time)}T17:00:00Z`) / 1000 }));
    const index = findReplayIndexForDate(rows, (event.target as HTMLInputElement).value);
    if (index >= 0) { stopReplay(); moveReplay(index); }
  });
  let theme: string | null = null;
  try { theme = localStorage.getItem("quant-viewer:theme"); } catch { /* default below */ }
  setTheme(theme === "light" ? "light" : "dark");
}

async function start(): Promise<void> {
  const benchmark = Number(new URLSearchParams(location.search).get("bench"));
  if (benchmark) { const { benchClient } = await import("./bench"); Object.assign(client, benchClient(benchmark)); }
  setState("loading", "Conectando con la API local…");
  try { contexts = await fetchContexts(); }
  catch (error) { setState("error", error instanceof ApiError ? error.message : String(error)); byId("retry").onclick = () => location.reload(); return; }
  build();
  window.addEventListener("hashchange", routeChanged);
  routeChanged();
}
void start();
