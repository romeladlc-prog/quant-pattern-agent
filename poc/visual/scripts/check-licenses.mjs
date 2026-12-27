// Every installed package must carry an accepted licence. The notices of what reaches the browser are kept in
// public/THIRD_PARTY_NOTICES.txt; `--write` regenerates that file.
import { existsSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("..", import.meta.url));
const ACCEPTED = new Set(["MIT", "ISC", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "0BSD", "BlueOak-1.0.0", "CC0-1.0"]);
/** Packages that declare a licence and ship no text of it. Reviewed by hand; the notice says so. */
const WITHOUT_TEXT = { "fancy-canvas@2.1.0": "El paquete declara la licencia MIT en su package.json y no incluye el texto. Autor: TradingView, Inc." };
const lock = JSON.parse(readFileSync(`${root}package-lock.json`, "utf8")).packages;
const problems = [], notices = [], counts = {};
const text = folder => readdirSync(folder).filter(name => /^(licen[cs]e|notice|copying)/i.test(name)).sort()
  .map(name => readFileSync(`${folder}/${name}`, "utf8").replaceAll("\r\n", "\n").trim()).join("\n\n");

for (const [path, entry] of Object.entries(lock)) {
  if (!path) continue;
  const name = path.split("node_modules/").at(-1), folder = `${root}${path}`;
  if (!entry.resolved?.startsWith("https://registry.npmjs.org/") || !entry.integrity) problems.push(`${name}: sin origen npm o sin integridad en el lockfile`);
  const installed = existsSync(`${folder}/package.json`) ? JSON.parse(readFileSync(`${folder}/package.json`, "utf8")) : null;
  if (!installed && !entry.optional) { problems.push(`${name}: no está instalado; ejecuta npm ci`); continue; }
  const licence = installed?.license ?? entry.license ?? "desconocida";
  counts[licence] = (counts[licence] ?? 0) + 1;
  if (!ACCEPTED.has(licence)) problems.push(`${name}@${entry.version}: licencia ${licence} no aceptada`);
  if (entry.dev || !installed) continue;
  const body = text(folder) || WITHOUT_TEXT[`${name}@${entry.version}`];
  if (!body) problems.push(`${name}: no incluye el texto de su licencia`);
  notices.push(`${name} ${entry.version} (${licence})\nhttps://www.npmjs.com/package/${name}\n\n${body}`);
}
for (const source of JSON.parse(readFileSync(`${root}vendor-manifest.json`, "utf8")).sources)
  notices.push(`${source.name} (${source.license}), código copiado o adaptado\n${source.repository}/tree/${source.commit}\n\n${text(`${root}src/vendor/${source.name}`)}`);

const file = `${root}public/THIRD_PARTY_NOTICES.txt`;
const expected = `Avisos de terceros del visor de Quant\n\n${notices.join(`\n\n${"=".repeat(80)}\n\n`)}\n`;
if (process.argv.includes("--write")) writeFileSync(file, expected);
else if (!existsSync(file) || readFileSync(file, "utf8").replaceAll("\r\n", "\n") !== expected) problems.push("THIRD_PARTY_NOTICES.txt no está al día; ejecuta npm run licenses -- --write");
console.log(Object.entries(counts).map(([licence, count]) => `${licence}: ${count}`).join(", "));
if (problems.length) { console.error(problems.join("\n")); process.exit(1); }
