import type { MotivoNonLavorato, Numero, StatoCantiere, StatoLavoro, StatoPresenza, StatoScontrino } from "./api";

// Colori con un significato (spec 09 §4.5, PR 149): blu = si lavora, verde = a buon fine, arancione = aspetta te, rosso = elimina.
export const STATI_CANTIERE: Record<StatoCantiere, { etichetta: string; colore: string }> = {
  pianificato: { etichetta: "pianificato", colore: "gray" },
  aperto: { etichetta: "aperto", colore: "blue" },
  sospeso: { etichetta: "sospeso", colore: "orange" },
  chiuso: { etichetta: "chiuso", colore: "green" },
  archiviato: { etichetta: "archiviato", colore: "gray" },
};

export const STATI_PRESENZA: Record<StatoPresenza, { etichetta: string; colore: string }> = {
  da_confermare: { etichetta: "da confermare", colore: "orange" },
  confermata: { etichetta: "confermata", colore: "green" },
  corretta: { etichetta: "corretta", colore: "green" },
};

export const STATI_SCONTRINO: Record<StatoScontrino, { etichetta: string; colore: string }> = {
  da_leggere: { etichetta: "in lettura", colore: "gray" },
  da_controllare: { etichetta: "da controllare", colore: "orange" },
  confermato: { etichetta: "confermato", colore: "green" },
  scartato: { etichetta: "scartato", colore: "gray" },
};

export const STATI_LAVORO: Record<StatoLavoro, { etichetta: string; colore: string }> = {
  da_collegare: { etichetta: "da collegare", colore: "orange" },
  collegato: { etichetta: "collegato", colore: "green" },
  a_se: { etichetta: "lavoro a sé", colore: "blue" },
  scartato: { etichetta: "scartato", colore: "gray" },
};

export const MOTIVI_NON_LAVORATO: Record<MotivoNonLavorato, string> = {
  ferie: "Ferie",
  malattia: "Malattia",
  programma_cambiato: "Programma cambiato",
  altro: "Altro",
};

export const CATEGORIE_DOCUMENTO: Record<string, string> = {
  progetto: "Disegno / progetto",
  foto: "Foto",
  verbale: "Verbale",
  ddt: "DDT",
  ordine_fornitore: "Ordine fornitore",
  fattura: "Fattura",
  accettazione_cliente: "Accettazione cliente",
  altro: "Altro",
};
// I tecnici non vedono mai questi tipi (regola in Commesse): la spunta non si offre.
export const MAI_AI_TECNICI = ["fattura", "ordine_fornitore", "accettazione_cliente"];

/** "7.50" -> "7,5" */
export function ore(n: Numero | null | undefined): string {
  if (n === null || n === undefined || n === "") return "—";
  return Number(n).toLocaleString("it-IT", { maximumFractionDigits: 2 });
}

/** "7.5" -> "7 h 30" */
export function oreLunghe(n: number): string {
  const h = Math.floor(n);
  return n % 1 ? `${h} h 30` : `${h} h`;
}

export function indirizzo(c: { via: string | null; cap: string | null; comune: string | null; provincia: string | null }) {
  return [c.via, [c.cap, c.comune].filter(Boolean).join(" "), c.provincia && `(${c.provincia})`].filter(Boolean).join(", ");
}

/** Link che apre Google Maps con la strada fino al cantiere (Mattia, 26/12/2026). */
export function linkMaps(c: { lat?: Numero | null; lng?: Numero | null; indirizzo?: string | null; via?: string | null; cap?: string | null; comune?: string | null; provincia?: string | null }) {
  const destinazione =
    c.lat !== null && c.lat !== undefined && c.lng !== null && c.lng !== undefined
      ? `${c.lat},${c.lng}`
      : c.indirizzo ?? indirizzo({ via: c.via ?? null, cap: c.cap ?? null, comune: c.comune ?? null, provincia: c.provincia ?? null });
  return `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(destinazione)}`;
}

/** Periodo del riepilogo ore: dal 10 al 9 del mese dopo (Mattia, 26/12/2026). */
export function periodoRiepilogo(spostamento: number, oggi = new Date()): { dal: string; al: string } {
  const base = new Date(oggi.getFullYear(), oggi.getMonth() + (oggi.getDate() >= 10 ? -1 : -2) + spostamento, 10);
  const fine = new Date(base.getFullYear(), base.getMonth() + 1, 9);
  return { dal: giorno(base), al: giorno(fine) };
}

/** Data locale "aaaa-mm-gg". */
export function giorno(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

export const dataBreve = (s: string) => {
  const [a, m, g] = s.split("-");
  return `${g}/${m}/${a}`;
};

export const GIORNI = ["Dom", "Lun", "Mar", "Mer", "Gio", "Ven", "Sab"];

export const nuovoId = () => crypto.randomUUID();

/** Nel gestionale si mostra solo il numero della commessa (Mattia, 28/12/2026). */
export const numero = (c: { codice: string; commessa_numero?: string | null }) => c.commessa_numero ?? c.codice;
