/* ADAPTADO para Quant. Sustituye a `@talyx/sdk` solo en lo que usan los módulos de dibujo.
   `contrastInk` y las funciones de contraste derivan de sdk/ui/src/ui/theme.ts de TalyxTerminal (Apache-2.0, ver LICENSE y
   NOTICE); `tokenValue` y `translator` son reemplazos mínimos con la misma firma, sin React ni idiomas por propietario. */

const PLACEHOLDER = /\{([A-Za-z_][A-Za-z0-9_]*)\}/g;

export function translator(dictionary: Record<string, string>) {
  const t = (text: string, params: Record<string, string | number> = {}) =>
    (dictionary[text] ?? text).replace(PLACEHOLDER, (whole, name: string) => (name in params ? String(params[name]) : whole));
  /** Upstream separates homonyms by context; Quant has one dictionary, so the context is ignored. */
  return Object.assign(t, { c: (_context: string, text: string, params?: Record<string, string | number>) => t(text, params) });
}

/** A design token's value from the stylesheet; empty without a DOM (tests). */
export function tokenValue(name: string): string {
  return typeof getComputedStyle === "function" ? getComputedStyle(document.documentElement).getPropertyValue(name).trim() : "";
}

type Rgb = [number, number, number];
const linear = (c: number) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const luminance = ([r, g, b]: Rgb) => 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b);
function contrastRatio(a: Rgb, b: Rgb): number {
  const la = luminance(a), lb = luminance(b);
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}

/** Readable ink over `fillColor` (`#rrggbb`). */
export function contrastInk(fillColor: string): string {
  if (!/^#[0-9a-f]{6}$/i.test(fillColor)) return "#FFFFFF";
  const rgb = [1, 3, 5].map(at => parseInt(fillColor.slice(at, at + 2), 16) / 255) as Rgb;
  const dark: Rgb = [22 / 255, 7 / 255, 0];
  return contrastRatio(dark, rgb) > contrastRatio([1, 1, 1], rgb) ? "#160700" : "#FFFFFF";
}
