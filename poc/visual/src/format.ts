import type { Value } from "./api";
import { EVIDENCE } from "./evidence-es";

const NY = "America/New_York";
const day = new Intl.DateTimeFormat("es-PE", { timeZone: NY, day: "2-digit", month: "short", year: "numeric" });
const moment = new Intl.DateTimeFormat("es-PE", { timeZone: NY, day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
const clock = new Intl.DateTimeFormat("es-PE", { timeZone: NY, hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
const isoDay = new Intl.DateTimeFormat("en-CA", { timeZone: NY });
const month = new Intl.DateTimeFormat("es-PE", { timeZone: NY, month: "short" });
const year = new Intl.DateTimeFormat("es-PE", { timeZone: NY, year: "numeric" });

/** All dates are shown in New York time, the exchange's own. */
export const formatDay = (seconds: number) => day.format(seconds * 1000);
export const formatMoment = (seconds: number) => `${moment.format(seconds * 1000)} NY`;
export const isoDate = (seconds: number) => isoDay.format(seconds * 1000);
export const isIntraday = (timeframe: string) => timeframe === "1Hour" || timeframe === "4Hour";
export const formatBar = (seconds: number, timeframe: string) => (isIntraday(timeframe) ? formatMoment(seconds) : formatDay(seconds));
/** Axis tick by Lightweight Charts' tick type: 0 year, 1 month, 2 day, 3+ time. */
export const formatTick = (seconds: number, type: number) =>
  type === 0 ? year.format(seconds * 1000) : type === 1 ? month.format(seconds * 1000) : type === 2 ? String(Number(isoDate(seconds).slice(8))) : clock.format(seconds * 1000);

export const formatNumber = (value: Value | undefined, digits = 2) =>
  typeof value === "number" ? value.toLocaleString("es-PE", { minimumFractionDigits: digits, maximumFractionDigits: digits }) : "—";
export const formatPercent = (value: Value | undefined, digits = 1) => (typeof value === "number" ? `${formatNumber(value * 100, digits)} %` : "—");
export const formatSigned = (value: number) => `${value > 0 ? "+" : ""}${formatPercent(value, 2)}`;

const WORDS: Record<string, string> = {
  "1Hour": "1H", "4Hour": "4H", "1Day": "1D", "1Week": "1S",
  uptrend: "Alcista", downtrend: "Bajista", range: "Rango", transition: "Transición", insufficient_swings: "Pivotes insuficientes",
  candidate: "Candidato", developing: "En desarrollo", confirmed: "Confirmado", invalidated: "Invalidado", expired: "Vencido",
  exhaustion: "Agotamiento", breakout: "Ruptura", failed_breakout: "Falsa ruptura", mean_reversion: "Reversión a la media",
  trend_continuation: "Continuación", regime_transition: "Cambio de régimen", divergence: "Divergencia",
  bullish: "alcista", bearish: "bajista", to_high_vol: "a alta volatilidad", to_low_vol: "a baja volatilidad",
  structure: "Estructura", volatility: "Volatilidad", regime: "Régimen", context: "Contexto", momentum: "Impulso",
  none: "Sin ajuste", raw: "Sin ajuste", split_asof: "Por splits", synthetic: "Sintético", sip: "SIP", iex: "IEX", alpaca: "Alpaca", fixture: "Simulador local",
  observed: "Observado", descriptive: "Descriptivo", experimental: "Experimental", validated: "Validado", not_evaluable: "No evaluable",
};
export const word = (key: string) => WORDS[key] ?? EVIDENCE[key] ?? key.replaceAll("_", " ");
