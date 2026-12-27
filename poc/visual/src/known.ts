/** What was known at `decisionAt`. Every view draws from this, never from the whole snapshot. */
import type { Bars, Pattern, PatternStep, Snapshot, Swing, Value } from "./api";

export interface KnownPattern extends Pattern { last: PatternStep }
export interface Known {
  snapshot: Snapshot; decisionAt: number;
  /** Number of bars published by `decisionAt`. */
  count: number;
  bars: Bars; swings: Swing[]; patterns: KnownPattern[];
  series(name: string): Value[];
  /** The price as it traded then, when a later action rescaled it: null if the snapshot cannot tell, undefined if nothing did. */
  tradedPrice: number | null | undefined;
  /** Latest known value of a series. */
  latest(name: string): Value;
}

/** How many leading values are <= `limit` (ascending input). */
export function countUntil(values: readonly number[], limit: number): number {
  let low = 0, high = values.length;
  while (low < high) { const middle = (low + high) >> 1; if (values[middle] <= limit) low = middle + 1; else high = middle; }
  return low;
}

export function knownAt(snapshot: Snapshot, decisionAt: number): Known {
  const count = countUntil(snapshot.bars.available_at, decisionAt);
  const bars = Object.fromEntries(Object.entries(snapshot.bars).map(([name, values]) => [name, values.slice(0, count)])) as unknown as Bars;
  const patterns = snapshot.patterns.flatMap(pattern => {
    const timeline = pattern.timeline.filter(step => step.known_at <= decisionAt);
    return timeline.length ? [{ ...pattern, timeline, last: timeline[timeline.length - 1] }] : [];
  });
  const series = (name: string) => snapshot.series[name]?.values.slice(0, count) ?? [];
  const later = snapshot.price_adjustments.filter(action => action.known_at > decisionAt);
  const tradedPrice = !later.length || !count ? undefined
    : later.some(action => action.split_ratio === null) ? null : later.reduce((price, action) => price * action.split_ratio!, bars.close[count - 1]);
  return { snapshot, decisionAt, count, bars, patterns, series, tradedPrice,
    swings: snapshot.swings.filter(swing => swing.known_at <= decisionAt),
    latest: name => (count ? snapshot.series[name]?.values[count - 1] ?? null : null) };
}
