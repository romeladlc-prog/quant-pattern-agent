// Compares every vendored file with vendor-manifest.json. `--update` rewrites the pins of adapted files after a reviewed change.
import { createHash } from "node:crypto";
import { readFileSync, readdirSync, writeFileSync } from "node:fs";
import { relative, sep } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("..", import.meta.url));
const path = `${root}vendor-manifest.json`;
const manifest = JSON.parse(readFileSync(path, "utf8"));
const list = folder => readdirSync(`${root}${folder}`, { withFileTypes: true, recursive: true })
  .filter(entry => entry.isFile()).map(entry => relative(root, `${entry.parentPath}${sep}${entry.name}`).replaceAll(sep, "/"));
/** Git's own file id, so a literal file can be looked up in the upstream repository. */
const blob = file => {
  const body = readFileSync(`${root}${file}`);
  return createHash("sha1").update(`blob ${body.length}\0`).update(body).digest("hex");
};

const problems = [], known = new Map();
for (const source of manifest.sources) {
  if (!/^[0-9a-f]{40}$/.test(source.commit)) problems.push(`${source.name}: el commit no es un SHA completo`);
  if (!Object.keys(source.files).some(file => file.endsWith("/LICENSE"))) problems.push(`${source.name}: falta la licencia`);
  for (const [file, pin] of Object.entries(source.files)) known.set(file, pin);
}
const present = new Set([...list("src/vendor"), ...list("tests/fixtures")]);
for (const file of present) if (!known.has(file)) problems.push(`${file}: no está en el manifiesto`);
for (const [file, pin] of known) {
  if (!present.has(file)) { problems.push(`${file}: está en el manifiesto y no existe`); continue; }
  const now = blob(file);
  if (now === pin.blob) continue;
  if (pin.action === "adapted" && process.argv.includes("--update")) pin.blob = now;
  else problems.push(`${file}: cambió respecto del manifiesto${pin.action === "literal" ? "; una copia literal no se edita" : ""}`);
}
if (process.argv.includes("--update")) writeFileSync(path, `${JSON.stringify(manifest, null, 1)}\n`);
if (problems.length) { console.error(problems.join("\n")); process.exit(1); }
const literal = [...known.values()].filter(pin => pin.action === "literal").length;
console.log(`${known.size} archivos de terceros: ${literal} literales, ${known.size - literal} adaptados.`);
