/* ADAPTADO para Quant: el original pide las traducciones a la plataforma Talyx. Los tests de upstream corren en inglés. */
import { translator } from "./sdk";
import { ES } from "../../locale-es";

export const t = translator(import.meta.env.MODE === "test" ? {} : ES);
