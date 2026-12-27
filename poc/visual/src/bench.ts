/** `?bench=N`: N generated bars without engine layers, only to measure drawing speed (scripts/bench.mjs). */
import { SCHEMA_VERSION, type Request, type Snapshot } from "./api";

export function benchSnapshot(count: number, request: Request): Snapshot {
  const day = 86_400, start = 0, close: number[] = [], open: number[] = [];
  let price = 100;
  for (let i = 0; i < count; i++) { open.push(price); price = Math.max(10, price + Math.sin(i * 1.73) * 1.2 + Math.cos(i * 0.19) * 0.45 + 0.012); close.push(price); }
  const times = close.map((_, i) => start + i * day);
  let sum = 0;
  const mean = close.map((value, i) => { sum += value - (i >= 20 ? close[i - 20] : 0); return i >= 19 ? sum / 20 : null; });
  const line = (label: string, values: Snapshot["series"][string]["values"]) => ({ label, unit: "price", status: "descriptive" as const, pane: "price", producer: "bench", values });
  return {
    schema_version: SCHEMA_VERSION, snapshot_id: "bench", content_hash: "bench",
    context: { ...request, session: "regular", adjustment: "none", as_of: times[count - 1] + day, source: "fixture", currency: "USD", is_synthetic: true, calendar: "none", availability_basis: "reconstructed", data_version: "bench", adjustment_as_of: null, benchmark: null }, price_adjustments: [],
    data_status: { state: "synthetic", last_available_at: times[count - 1] + day, complete_bars: count, partial_bars_excluded: 0, unexplained_jumps: [] },
    bars: { open_time: times, close_time: times.map(time => time + day / 2), available_at: times.map(time => time + day), open, close, high: close.map((value, i) => Math.max(value, open[i]) + 0.4), low: close.map((value, i) => Math.min(value, open[i]) - 0.4), volume: close.map((_, i) => Math.round(1e5 + 9e4 * Math.abs(Math.sin(i * 2.7)))) },
    series: { mean_20: line("Media 20", mean), kalman_level: line("Nivel Kalman", mean), support: line("Soporte", mean.map(v => v && v - 5)), resistance: line("Resistencia", mean.map(v => v && v + 5)), hmm_p_high: line("HMM2", close.map((_, i) => (Math.sin(i / 50) + 1) / 2)), markov_p_high: line("Markov2", close.map((_, i) => (Math.cos(i / 50) + 1) / 2)) },
    swings: [], patterns: [], models: {}, warnings: [],
  };
}
export const benchClient = (count: number) => ({ request: async (request: Request) => benchSnapshot(count, request) });
