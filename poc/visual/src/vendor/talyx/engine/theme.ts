/* ADAPTADO para Quant desde modules/chart/frontend/engine/theme.ts de TalyxTerminal (Apache-2.0): se conservan la interfaz
   `ChartColors` (solo los campos que lee la capa de dibujo son obligatorios) y `withAlpha`; la lectura de sus tokens no se copia. */
export interface ChartColors {
  background: string; text: string; accent: string; handleFill: string; series: string[]; font: string; fontSize: number;
  [other: string]: string | number | string[];
}

/** A hex colour at an opacity between 0 and 1; other CSS colours carry their own opacity and stay as they are. */
export function withAlpha(color: string, alpha: number): string {
  if (!color.startsWith("#")) return color;
  const hex = color.replace("#", "");
  const full = hex.length === 3 ? [...hex].map(channel => channel + channel).join("") : hex.slice(0, 6);
  const [red, green, blue] = [0, 2, 4].map(offset => parseInt(full.slice(offset, offset + 2), 16));
  return `rgba(${red}, ${green}, ${blue}, ${alpha})`;
}
