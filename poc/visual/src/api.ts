/** Snapshot contract types and client. Field reference: docs/VIEWER_CONTRACT.md. */
export const SCHEMA_VERSION = "quant.viewer.snapshot/0.3.0";

export type Status = "observed" | "descriptive" | "experimental" | "validated" | "not_evaluable";
export type Value = number | string | boolean | null;
export interface Series { label: string; unit: string; status: Status; pane: string; producer: string; values: Value[] }
export interface Swing { open_time: number; known_at: number; kind: "swing_high" | "swing_low"; price: number; label: string | null }
export interface PatternStep {
  bar: number; known_at: number; state: string; closed: boolean; score: number; components: Record<string, number | null>;
  evidence_for: string[]; evidence_against: string[]; required_missing: string[]; not_evaluable: string[]; subtype: string | null;
}
export interface Pattern {
  id: string; name: string; family: string; direction: string; score_kind: string; status: Status;
  detected_bar: number; detected_at: number; timeline: PatternStep[];
}
export interface Bars {
  open_time: number[]; close_time: number[]; available_at: number[];
  open: number[]; high: number[]; low: number[]; close: number[]; volume: number[];
}
export interface ModelStatus { name: string; role: string; warning: string | null; validated_for: string[]; stable_for_current_use: boolean }
export interface PriceAdjustment { type: string; known_at: number; split_ratio: number | null }
export interface Snapshot {
  schema_version: string; snapshot_id: string; content_hash: string;
  context: { ticker: string; timeframe: string; session: string; feed: string; adjustment: string; as_of: number; source: string;
    currency: string; is_synthetic: boolean; calendar: string; availability_basis: string; data_version: string;
    /** Latest instant whose corporate actions rescaled the prices; null when they are as traded. */
    adjustment_as_of: number | null; benchmark: string | null };
  data_status: { state: "synthetic" | "current" | "stale" | "empty"; last_available_at: number; complete_bars: number; partial_bars_excluded: number;
    /** When each split-sized jump without a recorded action became known. */
    unexplained_jumps: number[] };
  /** Actions already folded into every earlier price. */
  price_adjustments: PriceAdjustment[];
  bars: Bars; series: Record<string, Series>; swings: Swing[]; patterns: Pattern[]; models: Record<string, ModelStatus>; warnings: string[];
}
export interface Request { ticker: string; timeframe: string; feed: string; asOf?: string }
export interface Feed { id: string; available: boolean; reason: string | null; tickers: string[] }
export interface Contexts { timeframes: string[]; feeds: Feed[] }

export class ApiError extends Error {
  constructor(readonly code: string, message: string) { super(message); }
}

async function get<T>(path: string, signal?: AbortSignal): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api/v1/${path}`, { signal });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiError("network", "No se pudo conectar con la API local.");
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(body?.error?.code ?? `http_${response.status}`, body?.error?.message ?? `La API respondió ${response.status}.`);
  return body as T;
}

export const fetchContexts = () => get<Contexts>("contexts");

/** Rejects a snapshot that is not the one asked for, so one asset's data is never drawn under another's name. */
export function assertMatches(snapshot: Snapshot, request: Request): Snapshot {
  if (snapshot.schema_version !== SCHEMA_VERSION) throw new ApiError("schema", `Contrato no compatible: ${snapshot.schema_version}.`);
  const { ticker, timeframe, feed, is_synthetic } = snapshot.context;
  if (ticker !== request.ticker || timeframe !== request.timeframe || feed !== request.feed)
    throw new ApiError("context_mismatch", `Se pidió ${request.ticker} ${request.timeframe} y llegó ${ticker} ${timeframe}.`);
  if (is_synthetic !== (feed === "synthetic")) throw new ApiError("context_mismatch", "El origen de los datos no coincide con el feed.");
  return snapshot;
}

/** Only the latest request may answer: an older one is aborted, and dropped if it answers anyway. */
export class SnapshotClient {
  private current: AbortController | null = null;
  constructor(private readonly load: (path: string, signal: AbortSignal) => Promise<Snapshot> = get) {}

  /** The snapshot, or null when a newer request replaced this one. */
  async request(request: Request): Promise<Snapshot | null> {
    this.current?.abort();
    const mine = (this.current = new AbortController());
    const query = new URLSearchParams({ ticker: request.ticker, timeframe: request.timeframe, feed: request.feed });
    if (request.asOf) query.set("as_of", request.asOf);
    try {
      const snapshot = await this.load(`snapshot?${query}`, mine.signal);
      return this.current === mine ? assertMatches(snapshot, request) : null;
    } catch (error) {
      if (this.current !== mine) return null;
      throw error;
    }
  }
}
