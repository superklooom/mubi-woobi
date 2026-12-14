// Smart search: computes a "meaning fingerprint" (embedding) for every film.
// Runs in GitHub Actions after collect.py. Only new or changed films are embedded.
// The browser uses the SAME model and quantization, so query and film vectors match.
//
//   npm install --prefix collector && node collector/embed.mjs [--test]
import { pipeline } from "@huggingface/transformers";
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";

export const MODEL = "Xenova/multilingual-e5-small";
export const DTYPE = "q8";
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const FILMS = path.join(ROOT, "data", "films.jsonl");
const OUT = path.join(ROOT, "data", "embeddings.jsonl");
const BATCH = 16;

// what the model "reads" about each film
export function passage(f) {
  const parts = [
    `${f.title}${f.year ? ` (${f.year})` : ""}`,
    f.original_title && f.original_title !== f.title ? f.original_title : "",
    f.title_he || "",
    f.directors?.length ? `Directed by ${f.directors.join(", ")}` : "",
    f.genres?.length ? `Genres: ${f.genres.join(", ")}` : "",
    f.production_countries?.length ? `Countries: ${f.production_countries.join(", ")}` : "",
    f.original_language ? `Language: ${f.original_language}` : "",
    f.cast?.length ? `Cast: ${f.cast.slice(0, 5).join(", ")}` : "",
    f.overview || "",
    f.overview_he || "",
  ];
  return "passage: " + parts.filter(Boolean).join(". ");
}

const toInt8 = (v) => Int8Array.from(v, (x) => Math.max(-127, Math.min(127, Math.round(x * 127))));
const hash = (s) => createHash("sha1").update(MODEL + DTYPE + s).digest("hex").slice(0, 16);

async function main() {
  const films = readFileSync(FILMS, "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));
  const old = new Map();
  if (existsSync(OUT)) {
    for (const l of readFileSync(OUT, "utf8").split("\n").filter(Boolean)) { const r = JSON.parse(l); old.set(r.id, r); }
  }
  const todo = [], keep = new Map();
  for (const f of films) {
    const text = passage(f), h = hash(text);
    const prev = old.get(f.id);
    if (prev && prev.h === h) keep.set(f.id, prev); else todo.push({ id: f.id, text, h });
  }
  console.log(`embeddings: ${keep.size} unchanged, ${todo.length} to compute (${MODEL}, ${DTYPE})`);

  const extract = await pipeline("feature-extraction", MODEL, { dtype: DTYPE });
  const t0 = Date.now();
  for (let i = 0; i < todo.length; i += BATCH) {
    const batch = todo.slice(i, i + BATCH);
    const out = await extract(batch.map((b) => b.text), { pooling: "mean", normalize: true });
    const dim = out.dims[1], data = out.data;
    batch.forEach((b, j) => {
      const vec = toInt8(data.subarray(j * dim, (j + 1) * dim));
      keep.set(b.id, { id: b.id, h: b.h, e: Buffer.from(vec.buffer).toString("base64") });
    });
    if ((i / BATCH) % 20 === 0) console.log(`  ${Math.min(i + BATCH, todo.length)}/${todo.length} (${((Date.now() - t0) / 1000).toFixed(0)}s)`);
  }
  const ids = [...keep.keys()].sort((a, b) => a - b);
  writeFileSync(OUT, ids.map((id) => JSON.stringify(keep.get(id))).join("\n") + "\n");
  console.log(`wrote ${ids.length} embeddings`);

  if (process.argv.includes("--test")) await selfTest(extract, films, keep);
}

// sanity check: a few free-text queries and their top matches
async function selfTest(extract, films, store) {
  const byId = new Map(films.map((f) => [f.id, f]));
  const vecs = [...store.values()].map((r) => ({ id: r.id, v: (() => { const b = Buffer.from(r.e, "base64"); return new Int8Array(b.buffer, b.byteOffset, b.length); })() }));
  const queries = ["דרמה יפנית שקטה על משפחה", "vampire horror", "סרט על התבגרות בצרפת", "documentary about music",
    "something like In the Mood for Love", "מערבון"];
  for (const q of queries) {
    const out = await extract("query: " + q, { pooling: "mean", normalize: true });
    const qv = out.data;
    const top = vecs.map(({ id, v }) => { let s = 0; for (let i = 0; i < v.length; i++) s += qv[i] * v[i]; return [s / 127, id]; })
      .sort((a, b) => b[0] - a[0]).slice(0, 5);
    console.log(`\nQ: ${q}`);
    for (const [s, id] of top) { const f = byId.get(id); console.log(`   ${s.toFixed(3)}  ${f.title} (${f.year}) — ${(f.directors || [])[0] || ""}`); }
  }
}

main().catch((e) => { console.error(e); process.exit(1); });
