import type { Canale, RuoloSoggetto, StatoValidazione, TipoIndirizzo, TipoRecapito, TipoSoggetto } from "./api";

export const TIPI: Record<TipoSoggetto, string> = { azienda: "Azienda", privato: "Privato" };

export const RUOLI: Record<RuoloSoggetto, string> = {
  cliente: "Cliente",
  potenziale: "Potenziale",
  fornitore: "Fornitore",
  progettista: "Progettista",
  altro: "Altro",
};

export const VALIDAZIONE: Record<StatoValidazione, { etichetta: string; colore: string }> = {
  da_verificare: { etichetta: "Da verificare", colore: "gray" },
  verificato: { etichetta: "Verificato", colore: "green" },
  duplicato_rilevato: { etichetta: "Doppione", colore: "orange" },
  richiede_revisione: { etichetta: "Da rivedere", colore: "yellow" },
};

export const TIPI_INDIRIZZO: Record<TipoIndirizzo, string> = {
  "sede legale": "Sede legale",
  "sede operativa": "Sede operativa",
  residenza: "Residenza",
  altro: "Altro",
};

export const TIPI_RECAPITO: Record<TipoRecapito, string> = { telefono: "Telefono", cellulare: "Cellulare", email: "Email" };

export const CANALI: Record<Canale, { etichetta: string; colore: string; icona: string }> = {
  telefono: { etichetta: "Telefonata", colore: "blue", icona: "☎" },
  whatsapp: { etichetta: "WhatsApp", colore: "green", icona: "✆" },
  email: { etichetta: "Email", colore: "grape", icona: "✉" },
  nota: { etichetta: "Nota", colore: "gray", icona: "✎" },
  cantiere: { etichetta: "Cantiere", colore: "orange", icona: "⚒" },
};

/** Ogni quanto si cercano messaggi nuovi mentre la pagina è aperta. */
export const OGNI = 60_000;

export const ESITO_PERSA = "persa";
export const ESITO_APPUNTAMENTO = "appuntamento fissato";

/** Opzioni per i Select di Mantine da una mappa valore -> etichetta. */
export const opzioni = (m: Record<string, string>) => Object.entries(m).map(([value, label]) => ({ value, label }));

/** "" -> null, per mandare al backend i campi vuoti come assenti. */
export const vuotoANull = (s: string | null | undefined) => (s && s.trim() ? s.trim() : null);

export function dimensioneLeggibile(byte: number): string {
  if (byte < 1024) return `${byte} B`;
  if (byte < 1024 * 1024) return `${Math.round(byte / 1024)} KB`;
  return `${(byte / 1024 / 1024).toFixed(1).replace(".", ",")} MB`;
}
