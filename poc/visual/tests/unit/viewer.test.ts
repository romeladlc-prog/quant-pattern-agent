import { describe, expect, it } from "vitest";
import { assertMatches, SnapshotClient, type Request, type Snapshot } from "../../src/api";
import { benchSnapshot } from "../../src/bench";
import { DrawingStore, parseStored } from "../../src/drawings";
import { countUntil, knownAt } from "../../src/known";
import { histogram } from "../../src/views";
import type { Drawing } from "../../src/vendor/talyx/drawings/types";

const request: Request = { ticker: "NVDA", timeframe: "1Day", feed: "synthetic" };
const DAY = 86_400;

describe("knownAt", () => {
  const step = (bar: number, state: string) => ({ bar, known_at: (bar + 1) * DAY, state, closed: false, score: 0.5, components: {}, evidence_for: [], evidence_against: [], required_missing: [], not_evaluable: [], subtype: null });
  const snapshot: Snapshot = { ...benchSnapshot(10, request),
    swings: [{ open_time: 2 * DAY, known_at: 5 * DAY, kind: "swing_high", price: 1, label: "HH" }],
    patterns: [{ id: "a", name: "a", family: "breakout", direction: "bullish", score_kind: "convergence_score", status: "descriptive", detected_bar: 3, detected_at: 4 * DAY, timeline: [step(3, "candidate"), step(6, "confirmed")] }] };

  it("counts a bar from the very second it is published", () => {
    expect(knownAt(snapshot, 4 * DAY - 1).count).toBe(3);
    expect(knownAt(snapshot, 4 * DAY).count).toBe(4);
  });
  it("cuts candles, series, swings and pattern history at the same instant", () => {
    const early = knownAt(snapshot, 5 * DAY - 1);
    expect(early.bars.close).toHaveLength(4);
    expect(early.series("mean_20")).toHaveLength(4);
    expect(early.swings).toEqual([]);
    expect(early.patterns[0].last.state).toBe("candidate");
    const late = knownAt(snapshot, 7 * DAY);
    expect(late.swings).toHaveLength(1);
    expect(late.patterns[0].last.state).toBe("confirmed");
    expect(knownAt(snapshot, 4 * DAY - 1).patterns).toEqual([]);
  });
  it("tells the price that traded before a later split", () => {
    const split = { ...snapshot, price_adjustments: [{ type: "forward_split", known_at: 6 * DAY, split_ratio: 10 }] };
    const before = knownAt(split, 5 * DAY);
    expect(before.tradedPrice).toBeCloseTo(before.bars.close[4] * 10);
    expect(knownAt(split, 6 * DAY).tradedPrice).toBeUndefined();
    expect(knownAt({ ...split, price_adjustments: [{ type: "cash_dividend", known_at: 6 * DAY, split_ratio: null }] }, 5 * DAY).tradedPrice).toBeNull();
  });
  it("answers before the first bar", () => {
    const none = knownAt(snapshot, 0);
    expect(none.count).toBe(0);
    expect(none.latest("mean_20")).toBeNull();
    expect(countUntil([], 5)).toBe(0);
  });
});

describe("snapshot client", () => {
  it("drops the answer of an asset the user already left", async () => {
    const answers = new Map<string, (snapshot: Snapshot) => void>();
    const client = new SnapshotClient(path => new Promise(resolve => answers.set(new URLSearchParams(path.split("?")[1]).get("ticker")!, resolve)));
    const amd = { ...request, ticker: "AMD" }, first = client.request(request), second = client.request(amd);
    answers.get("AMD")!(benchSnapshot(5, amd));
    answers.get("NVDA")!(benchSnapshot(5, request));
    expect(await first).toBeNull();
    expect((await second)!.context.ticker).toBe("AMD");
  });
  it("hides the error of an abandoned request", async () => {
    const client = new SnapshotClient((path, signal) => path.includes("NVDA") ? new Promise((_, reject) => signal.addEventListener("abort", () => reject(new Error("aborted")))) : Promise.resolve(benchSnapshot(5, { ...request, ticker: "AMD" })));
    const first = client.request(request);
    await client.request({ ...request, ticker: "AMD" });
    expect(await first).toBeNull();
  });
  it("rejects data of another context, contract or origin", () => {
    const snapshot = benchSnapshot(5, request);
    expect(() => assertMatches(snapshot, { ...request, ticker: "AMD" })).toThrow("Se pidió AMD");
    expect(() => assertMatches({ ...snapshot, schema_version: "x" }, request)).toThrow("Contrato");
    const market = { ...request, feed: "sip" };
    expect(() => assertMatches({ ...snapshot, context: { ...snapshot.context, feed: "sip" } }, market)).toThrow("origen");
  });
});

describe("drawings", () => {
  const drawing = (id: string): Drawing => ({ id, tool: "trendline", points: [{ time: 1, price: 1 }, { time: 2, price: 2 }], paneId: "price", style: {}, settings: {}, visibility: {}, locked: false, visible: true } as unknown as Drawing);
  const memory = () => { const items = new Map<string, string>(); return { getItem: (key: string) => items.get(key) ?? null, setItem: (key: string, value: string) => void items.set(key, value) }; };
  const open = (storage = memory()) => { const store = new DrawingStore(storage); store.open("NVDA"); return store; };

  it("hides in an earlier replay what was drawn, or moved, later", () => {
    const store = open();
    store.apply([{ type: "drawing.add", value: drawing("a") }], 100);
    expect(store.visibleAt(99)).toEqual([]);
    expect(store.visibleAt(100)).toHaveLength(1);
    store.apply([{ type: "drawing.update", id: "a", patch: { locked: true } }] as never, 200);
    expect(store.visibleAt(199)).toEqual([]);
  });
  it("clears only what is on screen and does not undo out of sight", () => {
    const store = open();
    store.apply([{ type: "drawing.add", value: drawing("old") }], 100);
    store.apply([{ type: "drawing.add", value: drawing("new") }], 300);
    expect(store.canUndo(200)).toBe(false);
    store.clear(200);
    expect(store.visibleAt(300).map(item => item.id)).toEqual(["new"]);
    expect(store.canUndo(200)).toBe(true);
    store.undo();
    expect(store.visibleAt(300)).toHaveLength(2);
  });
  it("keeps drawings per asset and ignores damaged storage", () => {
    const storage = memory(), store = open(storage);
    store.apply([{ type: "drawing.add", value: drawing("a") }], 100);
    store.open("AMD"); expect(store.visibleAt(1e12)).toEqual([]);
    store.open("NVDA"); expect(store.visibleAt(1e12)).toHaveLength(1);
    const keep = (items: unknown) => parseStored(JSON.stringify({ version: 1, items }));
    expect(parseStored("{")).toEqual([]);
    expect(keep([{ knownAt: 1, drawing: { ...drawing("a"), tool: "nope" } }])).toEqual([]);
    expect(keep([{ knownAt: 1, drawing: { ...drawing("a"), points: [{ time: 1, price: null }] } }])).toEqual([]);
    expect(keep([{ knownAt: 1, drawing: drawing("a") }])).toHaveLength(1);
  });
  it("says when the browser refuses to save", () => {
    const store = open({ getItem: () => null, setItem: () => { throw new Error("quota"); } });
    store.apply([{ type: "drawing.add", value: drawing("a") }], 100);
    expect(store.persisted).toBe(false);
    expect(store.visibleAt(100)).toHaveLength(1);
  });
});

it("histogram keeps every value, the maximum included", () => {
  const bins = histogram([0, 1, 2, 3, 4], 4);
  expect(bins.map(bin => bin.count)).toEqual([1, 1, 1, 2]);
  expect(histogram([2, 2], 3).reduce((sum, bin) => sum + bin.count, 0)).toBe(2);
});
