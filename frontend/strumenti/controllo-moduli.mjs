// Confini tra moduli nel gestionale (specifica 09, §4.7).
// - src/modules/<A>/ non importa da src/modules/<B>/
// - src/core/ non importa da nessun modulo
// - src/modules/<A>/ chiama solo /api/<A>, /api/core e le API dei moduli da cui <A> dipende
import { readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

const radice = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const src = join(radice, "src");
const moduli = join(src, "modules");

// Cartella del frontend -> prefisso delle sue API nel backend.
const prefissoApi = { agenti_ia: "agenti-ia" };
const api = (m) => prefissoApi[m] ?? m;

// API di altri moduli che una cartella può leggere: le dipendenze del backend (CLAUDE.md §4.5, spec 09 §4.7).
const TUTTI = ["anagrafiche", "agenti", "configuratore", "preventivi", "commesse", "cantieri", "integrazioni"];
const dipendenze = {
  anagrafiche: [],
  agenti: ["anagrafiche"],
  configuratore: ["anagrafiche"],
  preventivi: ["anagrafiche", "configuratore", "agenti"],
  commesse: ["anagrafiche", "preventivi"],
  cantieri: ["anagrafiche", "commesse"],
  integrazioni: TUTTI.filter((m) => m !== "integrazioni"),
  agenti_ia: TUTTI,
};

function file(dir) {
  return readdirSync(dir).flatMap((n) => {
    const p = join(dir, n);
    return statSync(p).isDirectory() ? file(p) : /\.(ts|tsx)$/.test(n) ? [p] : [];
  });
}

function moduloDi(percorso) {
  const r = relative(moduli, percorso);
  return r.startsWith("..") ? null : r.split(sep)[0];
}

const errori = [];
for (const f of file(src)) {
  const testo = readFileSync(f, "utf8");
  const mio = moduloDi(f);
  const inCore = !relative(join(src, "core"), f).startsWith("..");
  for (const m of testo.matchAll(/(?:from|import)\s*\(?\s*["']([^"']+)["']/g)) {
    if (!m[1].startsWith(".")) continue;
    const arrivo = moduloDi(resolve(dirname(f), m[1]));
    if (arrivo === null) continue;
    if (inCore) errori.push(`${relative(radice, f)}: il core non può importare il modulo "${arrivo}"`);
    else if (mio !== null && arrivo !== mio)
      errori.push(`${relative(radice, f)}: il modulo "${mio}" non può importare dal modulo "${arrivo}"`);
  }
  if (mio !== null) {
    const ammessi = ["core", api(mio), ...(dipendenze[mio] ?? []).map(api)];
    for (const m of testo.matchAll(/["'`]\/api\/([a-z_-]+)/g)) {
      if (!ammessi.includes(m[1]))
        errori.push(`${relative(radice, f)}: il modulo "${mio}" non può chiamare /api/${m[1]}`);
    }
  }
}

if (errori.length) {
  console.error("Confini tra moduli violati:\n" + errori.map((e) => "  - " + e).join("\n"));
  process.exit(1);
}
console.log("Confini tra moduli: ok");
