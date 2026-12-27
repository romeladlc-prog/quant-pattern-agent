/** The price chart: one Lightweight Charts instance with synchronized panes and the vendored drawing layer. */
import {
  CandlestickSeries, ColorType, createChart, createSeriesMarkers, CrosshairMode, HistogramSeries, LineSeries, LineStyle,
  type IChartApi, type ISeriesApi, type ISeriesMarkersPluginApi, type ISeriesPrimitive, type SeriesMarker, type SeriesType, type Time, type UTCTimestamp,
} from "lightweight-charts";
import type { Known, KnownPattern } from "./known";
import type { DrawingStore } from "./drawings";
import { formatBar, formatNumber, formatTick } from "./format";
import { createRafBatcher } from "./vendor/openterminalui/shared/chart/rafBatcher";
import { DrawingController, type DrawingSurface, type Magnet, type PaneHit } from "./vendor/talyx/drawings/controller";
import type { OverlayType } from "./vendor/talyx/drawings/registry";
import type { GeometryBar } from "./vendor/talyx/drawings/types";
import { DrawingLayer } from "./vendor/talyx/engine/drawingLayer";
import type { ChartColors } from "./vendor/talyx/engine/theme";
import { TimeMap } from "./vendor/talyx/engine/timeMap";
import { PRICE_PANE } from "./vendor/talyx/wire";

export const LAYERS = [
  { id: "volume", label: "Volumen", on: true }, { id: "mean_20", label: "Media 20", on: true },
  { id: "kalman_level", label: "Nivel Kalman", on: true }, { id: "levels", label: "Soporte y resistencia", on: true },
  { id: "swings", label: "Pivotes", on: true }, { id: "confirmed", label: "Patrones confirmados", on: false },
  { id: "regime", label: "Régimen", on: true }, { id: "volatility", label: "Volatilidad", on: false },
] as const;
export type LayerId = (typeof LAYERS)[number]["id"];

/** series name -> layer, colour token, and whether it is drawn as points (levels jump, so joining them would lie). */
const LINES: { name: string; layer: LayerId; color: string; points?: boolean }[] = [
  { name: "mean_20", layer: "mean_20", color: "--series-1" }, { name: "kalman_level", layer: "kalman_level", color: "--series-2" },
  { name: "support", layer: "levels", color: "--series-3", points: true }, { name: "resistance", layer: "levels", color: "--series-5", points: true },
  { name: "hmm_p_high", layer: "regime", color: "--series-1" }, { name: "markov_p_high", layer: "regime", color: "--series-2" },
  { name: "garch_vol", layer: "volatility", color: "--series-1" },
];
const STRETCH: Partial<Record<LayerId, number>> = { volume: 0.7, regime: 0.8, volatility: 0.8 };

/** Beyond this many bars on screen the pivot names overlap, so only their dots are drawn. */
const NAMED_SWINGS = 220;

const css = (name: string) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const at = (seconds: number) => seconds as UTCTimestamp;

export interface ChartEvents {
  /** Bar under the crosshair, or null when it leaves. */
  hover(index: number | null): void;
  drawingsChanged(): void;
  toolDone(): void;
}

export class PriceChart {
  readonly chart: IChartApi;
  private readonly candles: ISeriesApi<"Candlestick">;
  private readonly markers: ISeriesMarkersPluginApi<Time>;
  private readonly series = new Map<string, ISeriesApi<SeriesType>>();
  private readonly layer: DrawingLayer;
  private readonly controller: DrawingController;
  private readonly colors = {} as ChartColors;
  private readonly visible = new Set<LayerId>(LAYERS.filter(layer => layer.on).map(layer => layer.id));
  private known: Known | null = null;
  private selected: KnownPattern | null = null;
  private geometry: GeometryBar[] = [];
  private timeMap = new TimeMap({ time: [], closeTime: [] }, { kind: "calendar", open: [], close: [], coveredUntil: 0 });
  private cursor: { index: number; y: number } | null = null;
  private magnet: Magnet = "weak";
  private named = true;
  /** The range asked for and not yet painted: several replay steps can fall in one frame. */
  private pending: { from: number; to: number } | null = null;

  constructor(private readonly host: HTMLElement, private readonly store: DrawingStore, private readonly events: ChartEvents) {
    this.chart = createChart(host, {
      autoSize: true,
      crosshair: { mode: CrosshairMode.Normal },
      timeScale: { timeVisible: true, rightOffset: 6, tickMarkFormatter: (time: Time, type: number) => formatTick(time as number, type) },
      localization: { locale: "es-PE", timeFormatter: (time: Time) => formatBar(time as number, this.timeframe) },
    });
    this.candles = this.chart.addSeries(CandlestickSeries, { borderVisible: false });
    this.markers = createSeriesMarkers(this.candles, []);
    this.layer = new DrawingLayer({
      timeMap: () => this.timeMap, geometryBars: () => this.geometry, colors: this.colors, pointValue: null,
      formatTime: time => formatBar(time / 1000, this.timeframe), formatPrice: price => formatNumber(price),
    });
    // The layer types its chart by a numeric time; it only reads logical positions, so the time type does not matter.
    this.candles.attachPrimitive(this.layer as unknown as ISeriesPrimitive<Time>);
    this.controller = new DrawingController(this.surface(), {
      commit: async commands => { this.store.apply(commands, this.known!.decisionAt); this.showDrawings(); this.events.drawingsChanged(); return true; },
      select: () => undefined, open: () => undefined, menu: () => undefined, toolDone: () => this.events.toolDone(),
    }, this.options());
    const hover = createRafBatcher<number | null>(index => this.events.hover(index));
    this.chart.subscribeCrosshairMove(event => {
      const index = event.logical === undefined ? null : Math.round(event.logical);
      hover.schedule(index !== null && this.known && index >= 0 && index < this.known.count ? index : null);
    });
    this.chart.timeScale().subscribeVisibleLogicalRangeChange(range => {
      const named = !range || range.to - range.from <= NAMED_SWINGS;
      if (named !== this.named) { this.named = named; this.showMarkers(); }
    });
    host.addEventListener("keydown", this.key);
    this.applyTheme();
  }

  private get timeframe() { return this.known?.snapshot.context.timeframe ?? "1Day"; }
  private options() { return { magnet: this.magnet, keepDrawing: false }; }

  // ── data ──────────────────────────────────────────────────────────────

  show(known: Known, fit: boolean): void {
    const previous = this.known, range = this.pending ?? this.chart.timeScale().getVisibleLogicalRange();
    this.known = known;
    this.cursor = null;
    const { bars, count } = known;
    // A new context or an instant before the drawing in progress would leave a half-made drawing without its bars.
    if (!previous || previous.snapshot !== known.snapshot || known.decisionAt < previous.decisionAt) this.controller.cancel();
    const milliseconds = (values: number[]) => values.map(value => value * 1000);
    const time = milliseconds(bars.open_time), closeTime = milliseconds(bars.close_time);
    this.timeMap = new TimeMap({ time, closeTime }, { kind: "calendar", open: [], close: [], coveredUntil: closeTime[count - 1] ?? 0 });
    this.geometry = time.map((value, i) => ({ time: value, open: bars.open[i], high: bars.high[i], low: bars.low[i], close: bars.close[i], volume: bars.volume[i] }));
    this.candles.setData(bars.open_time.map((value, i) => ({ time: at(value), open: bars.open[i], high: bars.high[i], low: bars.low[i], close: bars.close[i] })));
    this.fillSeries();
    this.showMarkers();
    this.showDrawings();
    if (fit) this.fit();
    // A replay jump keeps the last bar where it was, unless the user had scrolled away from it.
    else if (range && previous?.snapshot === known.snapshot && previous.count - 1 <= range.to && previous.count - 1 >= range.from) {
      const moved = known.count - previous.count;
      this.pending = { from: range.from + moved, to: range.to + moved };
      this.chart.timeScale().setVisibleLogicalRange(this.pending);
      requestAnimationFrame(() => requestAnimationFrame(() => { this.pending = null; }));
    }
  }

  /** The last 160 bars: enough context, and candles stay readable. */
  fit(): void {
    const scale = this.chart.timeScale();
    // On the first load the chart has no width yet, and a range set then would be lost.
    if (scale.width() === 0) { const sized = () => { scale.unsubscribeSizeChange(sized); this.fit(); }; scale.subscribeSizeChange(sized); }
    else if (this.known) scale.setVisibleLogicalRange({ from: this.known.count - 160, to: this.known.count + 6 });
  }
  fitAll(): void { this.chart.timeScale().fitContent(); }

  setLayer(id: LayerId, on: boolean): void {
    if (on) this.visible.add(id); else this.visible.delete(id);
    this.fillSeries();
    this.showMarkers();
  }
  isOn(id: LayerId): boolean { return this.visible.has(id); }

  /** Adds, fills or removes each layer's series; a pane goes away with its last series. */
  private fillSeries(): void {
    if (!this.known) return;
    const { bars } = this.known;
    if (this.want("volume", "volume")) {
      const series = this.series.get("volume") ?? this.add("volume", this.chart.addSeries(HistogramSeries, { priceFormat: { type: "volume" }, priceLineVisible: false, lastValueVisible: false, title: "Volumen" }, this.chart.panes().length));
      const up = css("--up-soft"), down = css("--down-soft");
      series.setData(bars.open_time.map((value, i) => ({ time: at(value), value: bars.volume[i], color: bars.close[i] >= bars.open[i] ? up : down })));
    }
    for (const { name, layer, color, points } of LINES) {
      if (!this.want(name, layer)) continue;
      const pane = STRETCH[layer] === undefined ? 0 : this.paneOf(layer);
      const series = this.series.get(name) ?? this.add(name, this.chart.addSeries(LineSeries, {
        lineWidth: 2, priceLineVisible: false, lastValueVisible: false, title: points || pane === 0 ? "" : this.known.snapshot.series[name]?.label ?? "",
        ...(points ? { lineVisible: false, pointMarkersVisible: true, pointMarkersRadius: 1.5, crosshairMarkerVisible: false } : {}),
        ...(layer === "volatility" ? { priceFormat: { type: "custom", formatter: (v: number) => `${(v * 100).toFixed(2)} %`, minMove: 0.0001 } } : {}),
        ...(layer === "regime" ? { autoscaleInfoProvider: () => ({ priceRange: { minValue: 0, maxValue: 1 } }) } : {}),
      }, pane));
      series.applyOptions({ color: css(color) });
      const values = this.known.series(name);
      series.setData(bars.open_time.map((value, i) => (typeof values[i] === "number" ? { time: at(value), value: values[i] as number } : { time: at(value) })));
    }
    for (const [layer, stretch] of Object.entries(STRETCH)) {
      const owner = [...this.series].find(([name]) => name === layer || LINES.some(line => line.name === name && line.layer === layer));
      owner?.[1].getPane().setStretchFactor(stretch);
    }
    this.chart.panes()[0].setStretchFactor(4);
  }
  private want(name: string, layer: LayerId): boolean {
    if (this.visible.has(layer)) return true;
    const series = this.series.get(name);
    if (series) { this.chart.removeSeries(series); this.series.delete(name); }
    return false;
  }
  private add(name: string, series: ISeriesApi<SeriesType>): ISeriesApi<SeriesType> { this.series.set(name, series); return series; }
  private paneOf(layer: LayerId): number {
    const sibling = LINES.find(line => line.layer === layer && this.series.has(line.name));
    return sibling ? this.series.get(sibling.name)!.getPane().paneIndex() : this.chart.panes().length;
  }

  // ── markers ───────────────────────────────────────────────────────────

  select(pattern: KnownPattern | null, reveal: boolean): void {
    this.selected = pattern;
    this.showMarkers();
    if (pattern && reveal) {
      const middle = pattern.detected_bar, half = 60;
      this.chart.timeScale().setVisibleLogicalRange({ from: middle - half, to: middle + half });
    }
  }
  private showMarkers(): void {
    if (!this.known) return;
    const { bars, swings, patterns } = this.known, muted = css("--text-secondary"), accent = css("--accent");
    const markers: SeriesMarker<Time>[] = [];
    if (this.visible.has("swings")) for (const swing of swings)
      markers.push({ time: at(swing.open_time), position: swing.kind === "swing_high" ? "aboveBar" : "belowBar", shape: "circle", size: 0.4, color: muted, text: this.named ? swing.label ?? "" : "" });
    if (this.visible.has("confirmed")) for (const pattern of patterns) {
      const step = pattern.timeline.find(item => item.state === "confirmed");
      if (step) markers.push({ time: at(bars.open_time[step.bar]), position: "aboveBar", shape: "square", size: 0.6, color: css("--series-7") });
    }
    if (this.selected) {
      markers.push({ time: at(bars.open_time[this.selected.detected_bar]), position: "belowBar", shape: "arrowUp", color: accent, text: "Detectado" });
      for (const step of this.selected.timeline.filter((item, i, all) => i > 0 && item.state !== all[i - 1].state && item.state !== "developing"))
        markers.push({ time: at(bars.open_time[step.bar]), position: "aboveBar", shape: "arrowDown", color: accent, text: { confirmed: "Confirmado", invalidated: "Invalidado", expired: "Vencido" }[step.state] ?? step.state });
    }
    this.markers.setMarkers(markers.sort((a, b) => (a.time as number) - (b.time as number)));
  }

  // ── drawings ──────────────────────────────────────────────────────────

  arm(tool: OverlayType | null): void { this.controller.arm(tool); if (tool) this.host.focus({ preventScroll: true }); }
  get tool(): OverlayType | null { return this.controller.tool; }
  setMagnet(on: boolean): void { this.magnet = on ? "weak" : "off"; this.controller.setOptions(this.options()); }
  showDrawings(): void { if (this.known) this.layer.show(this.store.visibleAt(this.known.decisionAt)); }

  private surface(): DrawingSurface {
    const local = (pane: number, clientX: number, clientY: number): PaneHit => {
      const box = this.chart.panes()[pane].getHTMLElement()?.getBoundingClientRect();
      return { pane, paneId: PRICE_PANE, x: clientX - (box?.left ?? 0), y: clientY - (box?.top ?? 0) };
    };
    return {
      element: this.host, local, layer: pane => (pane === 0 ? this.layer : null), layers: () => [this.layer],
      paneAt: (clientX, clientY) => {
        const hit = local(0, clientX, clientY);
        return hit.x >= 0 && hit.x <= this.layer.width && hit.y >= 0 && hit.y <= this.layer.height ? hit : null;
      },
    };
  }

  // ── keyboard: arrows move a cursor, Enter places a point of the armed tool ─

  private readonly key = (event: KeyboardEvent): void => {
    if (!this.known?.count || event.ctrlKey || event.metaKey || event.altKey) return;
    const { bars, count } = this.known, scale = this.chart.timeScale(), step = event.shiftKey ? 10 : 1;
    const start = () => ({ index: count - 1, y: this.candles.priceToCoordinate(bars.close[count - 1]) ?? 0 });
    if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
      const from = this.cursor ?? start();
      const index = Math.min(count - 1, Math.max(0, from.index + (event.key === "ArrowLeft" ? -step : step)));
      const range = scale.getVisibleLogicalRange();
      if (range && (index < range.from || index > range.to)) scale.setVisibleLogicalRange({ from: range.from + index - from.index, to: range.to + index - from.index });
      this.cursor = { index, y: this.candles.priceToCoordinate(bars.close[index]) ?? from.y };
    } else if (event.key === "ArrowUp" || event.key === "ArrowDown") {
      const from = this.cursor ?? start();
      this.cursor = { index: from.index, y: Math.min(this.layer.height, Math.max(0, from.y + (event.key === "ArrowUp" ? -4 : 4) * step)) };
    } else if (event.key === "+" || event.key === "-") {
      const range = scale.getVisibleLogicalRange();
      if (range) { const change = (range.to - range.from) * (event.key === "+" ? 0.1 : -0.1); scale.setVisibleLogicalRange({ from: range.from + change, to: range.to - change }); }
    } else if (event.key === "Enter" && this.cursor && this.controller.tool) this.press(this.cursor);
    // The vendored controller cancels the drawing on Escape and leaves the tool to its host.
    else if (event.key === "Escape" && this.controller.tool) { this.arm(null); this.events.toolDone(); }
    else return;
    event.preventDefault();
    if (this.cursor) {
      const price = this.candles.coordinateToPrice(this.cursor.y);
      if (price !== null) this.chart.setCrosshairPosition(price, at(bars.open_time[this.cursor.index]), this.candles);
      this.events.hover(this.cursor.index);
    }
  };
  /** The same press a mouse would make, so both ways share the vendored controller. */
  private press({ index, y }: { index: number; y: number }): void {
    const box = this.chart.panes()[0].getHTMLElement()?.getBoundingClientRect(), x = this.chart.timeScale().logicalToCoordinate(index as never);
    if (!box || x === null) return;
    const init = { clientX: box.left + x, clientY: box.top + y, button: 0, bubbles: true, cancelable: true };
    this.host.dispatchEvent(new MouseEvent("mousedown", init));
    document.dispatchEvent(new MouseEvent("mouseup", init));
  }

  // ── theme ─────────────────────────────────────────────────────────────

  applyTheme(): void {
    const surface = css("--surface-1"), text = css("--text-secondary"), grid = css("--grid"), up = css("--up"), down = css("--down");
    Object.assign(this.colors, { background: surface, text, accent: css("--accent"), handleFill: surface, series: [css("--series-1")], font: css("--font"), fontSize: 12 });
    this.chart.applyOptions({
      layout: { background: { type: ColorType.Solid, color: surface }, textColor: text, fontFamily: css("--font"), panes: { separatorColor: css("--line") } },
      grid: { vertLines: { color: grid }, horzLines: { color: grid } },
      crosshair: { vertLine: { color: text, style: LineStyle.Dashed }, horzLine: { color: text, style: LineStyle.Dashed } },
      rightPriceScale: { borderColor: css("--line") }, timeScale: { borderColor: css("--line") },
    });
    this.candles.applyOptions({ upColor: up, downColor: down, wickUpColor: up, wickDownColor: down });
    this.fillSeries();
    this.showMarkers();
    this.layer.redraw();
  }
}
