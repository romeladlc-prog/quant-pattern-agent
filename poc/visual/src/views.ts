/** Side panels and pages. Everything shown comes from `Known`, i.e. from what was published by decision_at. */
import type { Pattern, Status, Value } from "./api";
import { h, svg } from "./dom";
import { formatMoment, formatNumber, formatPercent, formatSigned, word } from "./format";
import type { Known, KnownPattern } from "./known";

const ISSUE = "https://github.com/romeladlc-prog/quant-pattern-agent/issues/";

export const PAGES = [
  { id: "resumen", title: "Resumen" }, { id: "patrones", title: "Estructuras y patrones" }, { id: "laboratorio", title: "Laboratorio estadístico" },
  { id: "similares", title: "Históricos similares", needs: "El estudio de eventos: casos comparables, tamaño efectivo, retornos a 5, 10, 20 y 30 sesiones e intervalos.", issues: [16, 17] },
  { id: "probabilidades", title: "Probabilidades y riesgo", needs: "Distribuciones calibradas fuera de muestra, escenarios, VaR y pérdida esperada.", issues: [18, 21] },
  { id: "intermercado", title: "Intermercado", needs: "Series alineadas por disponibilidad de sectores, índices y factores.", issues: [19] },
  { id: "macro", title: "Macro y fundamentales", needs: "Datos macro con fecha de publicación y versión, y estados financieros de la SEC.", issues: [19] },
  { id: "ia", title: "Inteligencia artificial", needs: "Resultados validados que los agentes puedan citar y una bitácora de consultas.", issues: [24, 25] },
] as { id: string; title: string; needs?: string; issues?: number[] }[];

const badge = (status: Status) => h("span", { class: `badge ${status}` }, word(status));
const row = (label: string, value: string | Node, note?: string) => h("div", { class: "row" }, h("dt", {}, label), h("dd", {}, value, note ? h("small", {}, note) : null));
const card = (title: string, ...body: (Node | null)[]) => h("section", { class: "card" }, h("h2", {}, title), ...body);
const missing = (value: Value, text: string) => (value === null ? "No evaluable" : text);

export const patternName = (pattern: Pattern) => `${word(pattern.family)} ${word(pattern.direction)}`;

// ── U0 ──────────────────────────────────────────────────────────────────

export function summary(known: Known, openPattern: (id: string) => void): Node[] {
  const { bars, count, snapshot } = known, close = bars.close[count - 1], previous = bars.close[count - 2];
  const timeframe = snapshot.context.timeframe;
  const structure = ([["structure_1w", "1Week"], ["structure_1d", "1Day"], ["structure_4h", "4Hour"]] as const)
    .map(([name, tf]) => [tf, known.latest(tf === timeframe ? "structural_state" : name)] as const);
  if (timeframe === "1Hour") structure.push(["1Hour" as never, known.latest("structural_state")]);
  const open = known.patterns.filter(pattern => !pattern.last.closed).sort((a, b) => b.last.score - a.last.score);
  const support = known.latest("support"), resistance = known.latest("resistance"), distance = (level: Value) => (typeof level === "number" ? formatSigned(level / close - 1) : "");
  return [
    card("Precio",
      h("p", { class: "hero" }, formatNumber(close), h("span", { class: previous && close < previous ? "down" : "up" }, previous ? ` ${formatSigned(close / previous - 1)}` : "")),
      h("dl", {},
        row("Resistencia", missing(resistance, formatNumber(resistance)), distance(resistance)),
        row("Soporte", missing(support, formatNumber(support)), distance(support)),
        row("ATR 14", formatNumber(known.latest("atr_14"))),
        row("Retorno relativo 20", formatPercent(known.latest("relative_return_20")), snapshot.context.is_synthetic ? "frente a la referencia sintética" : `frente a ${snapshot.context.benchmark ?? "sin referencia"}`))),
    card("Estructura", h("dl", {}, ...structure.map(([tf, state]) => row(word(tf), state === null ? "No evaluable" : word(String(state)))))),
    card("Régimen y volatilidad",
      h("dl", {},
        row("HMM de 2 estados", missing(known.latest("hmm_p_high"), formatPercent(known.latest("hmm_p_high"), 0))),
        row("Markov de 2 estados", missing(known.latest("markov_p_high"), formatPercent(known.latest("markov_p_high"), 0))),
        row("GARCH por barra", missing(known.latest("garch_vol"), formatPercent(known.latest("garch_vol"), 2)))),
      h("p", { class: "note" }, "HMM y Markov estiman la probabilidad de estar en el estado de alta volatilidad. No anticipan el precio.")),
    card(`Patrones abiertos (${open.length})`,
      open.length ? h("ul", { class: "list" }, ...open.map(pattern => h("li", {}, h("button", { type: "button", click: () => openPattern(pattern.id) }, patternName(pattern)),
        h("span", {}, `${word(pattern.last.state)} · convergencia ${formatNumber(pattern.last.score)}`)))) : h("p", {}, "Ninguno en esta barra."),
      h("p", { class: "note" }, "La convergencia mide evidencia presente. No es una probabilidad de acierto.")),
    card("Liquidez y escenarios", h("p", {}, "Pendientes de datos y modelos aprobados.")),
  ];
}

// ── U1 ──────────────────────────────────────────────────────────────────

export interface PatternFilter { family: string; state: string }

export function patterns(known: Known, filter: PatternFilter, selected: string | null, change: (filter: PatternFilter) => void, select: (id: string) => void): Node[] {
  const shown = known.patterns.filter(item => (!filter.family || item.family === filter.family) && (!filter.state || item.last.state === filter.state)).reverse();
  const choice = (label: string, key: keyof PatternFilter, values: string[]) => h("label", {}, label,
    h("select", { id: `filter-${key}`, change: event => change({ ...filter, [key]: (event.target as HTMLSelectElement).value }) },
      h("option", { value: "" }, "Todos"), ...values.map(value => h("option", { value, selected: filter[key] === value }, word(value)))));
  const current = known.patterns.find(item => item.id === selected);
  return [
    current ? evidence(current) : card("Evidencia", h("p", {}, "Elige un patrón de la lista para ver su evidencia y ubicarlo en el gráfico.")),
    card(`Episodios (${shown.length})`,
      h("div", { class: "filters" }, choice("Familia", "family", [...new Set(known.snapshot.patterns.map(item => item.family))].sort()), choice("Estado", "state", ["candidate", "developing", "confirmed", "invalidated", "expired"])),
      shown.length ? h("div", { class: "scroll", tabindex: "0", role: "region", "aria-label": "Episodios de patrones" }, h("table", {},
        h("thead", {}, h("tr", {}, ...["Detectado", "Patrón", "Estado", "Conv."].map(title => h("th", { scope: "col" }, title)))),
        h("tbody", {}, ...shown.map(item => h("tr", { "aria-selected": String(item.id === selected) },
          h("td", {}, formatMoment(item.detected_at)), h("td", {}, h("button", { type: "button", "data-pattern": item.id, click: () => select(item.id) }, patternName(item))),
          h("td", {}, `${word(item.last.state)}${item.last.closed ? "" : " · abierto"}`), h("td", {}, formatNumber(item.last.score))))))) : h("p", {}, "Ningún episodio cumple el filtro.")),
  ];
}

function evidence(pattern: KnownPattern): Node {
  const { last } = pattern, names = (items: string[]) => (items.length ? h("ul", {}, ...items.map(item => h("li", {}, word(item)))) : h("p", {}, "Ninguna."));
  const components = Object.entries(last.components);
  const evaluated = components.filter(([, value]) => value !== null).length;
  const changes = pattern.timeline.filter((step, i, all) => i === 0 || step.state !== all[i - 1].state || step.closed);
  return h("section", { class: "card", id: "evidence" }, h("h2", {}, patternName(pattern), " ", badge(pattern.status)),
    h("dl", {}, row("Estado", `${word(last.state)}${last.closed ? ", cerrado" : ", abierto"}`),
      row("Convergencia", formatNumber(last.score), `${evaluated} de ${components.length} componentes evaluables`),
      ...components.map(([name, value]) => row(word(name), value === null ? "No evaluable" : formatNumber(value)))),
    h("h3", {}, "A favor"), names(last.evidence_for), h("h3", {}, "En contra"), names(last.evidence_against),
    last.required_missing.length ? h("h3", {}, "Condiciones que faltan") : null, last.required_missing.length ? names(last.required_missing) : null,
    last.not_evaluable.length ? h("h3", {}, "Sin datos para evaluar") : null, last.not_evaluable.length ? names(last.not_evaluable) : null,
    h("h3", {}, "Historia"), h("ol", {}, ...changes.map(step => h("li", {}, `${formatMoment(step.known_at)}: ${word(step.state).toLowerCase()}${step.closed ? ", cerrado" : ""}`))));
}

// ── U2 ──────────────────────────────────────────────────────────────────

/** Counts of `values` in equal bins; the last bin includes its upper edge. */
export function histogram(values: number[], bins: number): { from: number; to: number; count: number }[] {
  if (!values.length) return [];
  const low = Math.min(...values), high = Math.max(...values), width = (high - low) / bins || 1;
  const out = Array.from({ length: bins }, (_, i) => ({ from: low + i * width, to: low + (i + 1) * width, count: 0 }));
  for (const value of values) out[Math.min(bins - 1, Math.floor((value - low) / width))].count++;
  return out;
}

function returnsChart(known: Known): Node {
  const values = known.series("log_return").filter((value): value is number => typeof value === "number");
  const mean = known.latest("dist_mean"), std = known.latest("dist_std");
  if (typeof mean !== "number" || typeof std !== "number" || std <= 0) return h("p", {}, "No evaluable: faltan retornos.");
  const bins = histogram(values, 41), width = 640, height = 220, bottom = 1, low = bins[0].from, span = bins[bins.length - 1].to - low;
  const normal = (x: number) => values.length * (span / bins.length) * Math.exp(-((x - mean) ** 2) / (2 * std * std)) / (std * Math.sqrt(2 * Math.PI));
  const top = Math.max(normal(mean), ...bins.map(bin => bin.count)), x = (value: number) => (value - low) / span * width, y = (value: number) => (height - bottom) * (1 - value / top) ;
  const tip = h("p", { class: "note", "aria-live": "polite" }, "Pasa el cursor por una barra para ver su conteo.");
  const line = Array.from({ length: 121 }, (_, i) => low + span * i / 120).map(value => `${x(value).toFixed(1)},${y(normal(value)).toFixed(1)}`).join(" ");
  const plot = svg("svg", { viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": `Histograma de ${values.length} retornos con la curva normal de igual media y desviación` },
    ...bins.map(bin => { const bar = svg("rect", { x: x(bin.from) + 1, y: 0, width: Math.max(1, width / bins.length - 2), height: height - bottom, class: "hit" });
      bar.addEventListener("pointerenter", () => { tip.textContent = `De ${formatPercent(bin.from, 2)} a ${formatPercent(bin.to, 2)}: ${bin.count} retornos; la normal esperaría ${formatNumber(normal((bin.from + bin.to) / 2), 1)}.`; });
      const g = svg("g", {}, svg("rect", { x: x(bin.from) + 1, y: y(bin.count), width: Math.max(1, width / bins.length - 2), height: Math.max(0, height - bottom - y(bin.count)), class: "bin" }), bar); return g; }),
    svg("polyline", { points: line, class: "normal" }),
    svg("line", { x1: 0, x2: width, y1: height - bottom, y2: height - bottom, class: "axis" }));
  return h("div", {}, h("p", { class: "legend" }, h("i", { class: "swatch bin" }), "Retornos observados ", h("i", { class: "swatch normal" }), "Normal de igual media y desviación"), plot, h("p", { class: "ticks" }, ...[0, 0.5, 1].map(share => h("span", {}, formatPercent(low + span * share, 1)))), tip);
}

const METRICS = ["log_return", "zscore_20", "momentum_20", "realized_vol_20", "garch_vol", "skew_20", "kurtosis_20", "autocorr_lag1", "autocorr_lag5", "hurst", "permutation_entropy", "drawdown", "atr_14"];
const UNITS: Record<string, string> = { log_return_per_bar: "log por barra", log_return_20_bars: "log en 20 barras", std: "desviaciones", ratio: "proporción", index: "índice", price: "precio" };
const PERCENT = new Set(["log_return_per_bar", "log_return_20_bars", "ratio"]);

function sparkline(values: Value[]): Node {
  const recent = values.slice(-120), numbers = recent.filter((value): value is number => typeof value === "number");
  if (numbers.length < 2) return h("span", {}, "—");
  const low = Math.min(...numbers), span = Math.max(...numbers) - low || 1;
  let path = "", drawing = false;
  recent.forEach((value, i) => { if (typeof value !== "number") { drawing = false; return; } path += `${drawing ? "L" : "M"}${(i / 119 * 140).toFixed(1)} ${(25 - (value - low) / span * 22).toFixed(1)}`; drawing = true; });
  return svg("svg", { viewBox: "0 0 140 28", class: "spark", "aria-hidden": "true" }, svg("path", { d: path }));
}

export function laboratory(known: Known): Node[] {
  const stat = (name: string) => known.latest(`dist_${name}`), sample = known.series("log_return").filter(value => value !== null).length;
  const { series, models, warnings } = known.snapshot;
  return [
    card("Distribución de retornos", h("p", { class: "note" }, `${sample} retornos logarítmicos por barra conocidos en esta fecha. Describe el pasado, no pronostica.`), returnsChart(known),
      h("dl", { class: "columns" }, row("Media", formatPercent(stat("mean"), 3)), row("Desviación", formatPercent(stat("std"), 2)), row("Asimetría", formatNumber(stat("skew"))), row("Curtosis en exceso", formatNumber(stat("kurtosis"))),
        ...["q05", "q25", "q50", "q75", "q95"].map(q => row(`Cuantil ${Number(q.slice(1))} %`, formatPercent(stat(q), 2))))),
    card("Indicadores", h("div", { class: "scroll", tabindex: "0", role: "region", "aria-label": "Indicadores" }, h("table", {},
      h("thead", {}, h("tr", {}, ...["Indicador", "Valor", "Unidad", "Últimas 120 barras", "Estado"].map(title => h("th", { scope: "col" }, title)))),
      h("tbody", {}, ...METRICS.map(name => { const item = series[name], value = known.latest(name);
        return h("tr", {}, h("td", {}, item.label), h("td", {}, PERCENT.has(item.unit) ? formatPercent(value, 2) : formatNumber(value)), h("td", {}, UNITS[item.unit] ?? item.unit), h("td", {}, sparkline(known.series(name))), h("td", {}, badge(value === null ? "not_evaluable" : item.status))); }))))),
    card("Modelos", h("div", { class: "scroll", tabindex: "0", role: "region", "aria-label": "Modelos" }, h("table", {},
      h("thead", {}, h("tr", {}, ...["Modelo", "Uso previsto", "Estado", "Advertencia"].map(title => h("th", { scope: "col" }, title)))),
      h("tbody", {}, ...Object.values(models).map(model => h("tr", {}, h("td", {}, word(model.name)), h("td", {}, word(model.role)), h("td", {}, model.stable_for_current_use ? "Candidato" : "Solo descriptivo"), h("td", {}, model.warning ? word(model.warning) : "—")))))),
      h("p", { class: "note" }, `Ningún modelo está validado para pronosticar. Avisos numéricos en todo el ajuste: ${warnings.length}.`)),
  ];
}

// ── U3–U7 ───────────────────────────────────────────────────────────────

export function pending(page: (typeof PAGES)[number]): Node[] {
  return [h("section", { class: "card", id: "pending" }, h("h2", {}, `${page.title}: pendiente`), h("p", {}, page.needs ?? ""),
    h("p", {}, "Depende de ", ...(page.issues ?? []).flatMap((issue, i) => [i ? " y " : "", h("a", { href: ISSUE + issue, target: "_blank", rel: "noopener noreferrer" }, `#${issue}`)]), ". Hasta entonces no se muestra ningún resultado."))];
}
