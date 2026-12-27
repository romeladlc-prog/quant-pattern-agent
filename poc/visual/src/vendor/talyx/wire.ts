/* ADAPTADO para Quant: de modules/chart/frontend/wire.ts de TalyxTerminal solo se necesita el nombre del panel de precio y la
   forma de los comandos de dibujo. */
export type { DrawingCommand as Command } from "./drawings/controller";
export const PRICE_PANE = "price";
