/** Drawings kept per asset in this browser, over the TalyxTerminal drawing tools.
    Each one remembers when it was drawn (`knownAt`): a line placed knowing the future is hidden in an earlier replay. */
import { overlayTool, OVERLAY_TOOL_REGISTRY, type OverlayType } from "./vendor/talyx/drawings/registry";
import type { DrawingCommand } from "./vendor/talyx/drawings/controller";
import type { Drawing } from "./vendor/talyx/drawings/types";

/** Short names so the toolbar fits one row; the full one is the tooltip. */
export const SHORT: Partial<Record<OverlayType, string>> = { trendline: "Tendencia", extended_line: "Extendida", parallel_channel: "Canal", fib: "Fibonacci",
  fib_extension: "Ext. Fibonacci", anchored_vwap: "VWAP", volume_profile: "Perfil vol." };
export const TOOLS = ["trendline", "ray", "extended_line", "hline", "vline", "parallel_channel", "fib", "fib_extension",
  "rect", "measure", "anchored_vwap", "volume_profile"] as const satisfies readonly OverlayType[];

export interface Stored { knownAt: number; drawing: Drawing }
type Storage = Pick<globalThis.Storage, "getItem" | "setItem">;
const VERSION = 1;
const HISTORY = 50;
const KNOWN_TOOLS = new Set<string>(OVERLAY_TOOL_REGISTRY.map(tool => tool.id));
const record = (value: unknown): value is Record<string, unknown> => typeof value === "object" && value !== null && !Array.isArray(value);

/** Reads what the browser kept; anything malformed is dropped instead of reaching the canvas. */
export function parseStored(text: string | null): Stored[] {
  let body: unknown;
  try { body = JSON.parse(text ?? "null"); } catch { return []; }
  if (!record(body) || body.version !== VERSION || !Array.isArray(body.items)) return [];
  return body.items.filter((item): item is Stored => {
    if (!record(item) || !Number.isFinite(item.knownAt) || !record(item.drawing)) return false;
    const { id, tool, points, style, settings } = item.drawing;
    if (typeof id !== "string" || typeof tool !== "string" || !KNOWN_TOOLS.has(tool) || !record(style) || !record(settings) || !Array.isArray(points)) return false;
    const { kind, count } = overlayTool(tool as OverlayType).points;
    if (kind === "exact" ? points.length !== count : points.length < count) return false;
    return points.every(point => record(point) && Number.isFinite(point.time) && Number.isFinite(point.price));
  });
}

export class DrawingStore {
  private items: Stored[] = [];
  private history: Stored[][] = [];
  private key = "";
  /** False once the browser refused to save; the viewer says so. */
  persisted = true;
  constructor(private readonly storage: Storage) {}

  open(key: string): void {
    this.key = `quant-viewer:drawings:${key}`;
    this.history = [];
    try { this.items = parseStored(this.storage.getItem(this.key)); } catch { this.items = []; }
  }
  visibleAt(decisionAt: number): Drawing[] {
    return this.items.filter(item => item.knownAt <= decisionAt).map(item => item.drawing);
  }
  /** Whether undoing would change something on screen; a step made on a drawing the replay hides waits until it is visible. */
  canUndo(decisionAt: number): boolean {
    const previous = this.history[this.history.length - 1]?.filter(item => item.knownAt <= decisionAt), now = this.items.filter(item => item.knownAt <= decisionAt);
    return previous !== undefined && (previous.length !== now.length || previous.some((item, i) => item !== now[i]));
  }

  apply(commands: readonly DrawingCommand[], decisionAt: number): void {
    let next = this.items;
    for (const command of commands) {
      if (command.type === "drawing.add") next = [...next, { knownAt: decisionAt, drawing: command.value }];
      else if (command.type === "drawing.delete") next = next.filter(item => item.drawing.id !== command.id);
      // Moving a drawing uses what is known now, so it also stops being an earlier drawing.
      else next = next.map(item => item.drawing.id === command.id ? { knownAt: decisionAt, drawing: { ...item.drawing, ...command.patch } } : item);
    }
    this.replace(next);
  }
  /** Removes only what is on screen; drawings hidden by the replay stay. */
  clear(decisionAt: number): void { this.replace(this.items.filter(item => item.knownAt > decisionAt)); }
  undo(): void {
    const previous = this.history.pop();
    if (previous) { this.items = previous; this.save(); }
  }

  private replace(next: Stored[]): void {
    this.history = [...this.history.slice(1 - HISTORY), this.items];
    this.items = next;
    this.save();
  }
  private save(): void {
    try { this.storage.setItem(this.key, JSON.stringify({ version: VERSION, items: this.items })); this.persisted = true; }
    catch { this.persisted = false; }
  }
}
