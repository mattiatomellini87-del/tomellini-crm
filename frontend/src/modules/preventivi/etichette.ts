import type { CanaleInvio, MetodoFirma, MotivoRifiuto, RegimeIva, StatoPreventivo, StatoVersione, TipoInvio, TipoRiga, TipoTesto } from "./api";

export const STATI_PREVENTIVO: Record<StatoPreventivo, { etichetta: string; colore: string }> = {
  bozza: { etichetta: "Bozza", colore: "gray" },
  inviato: { etichetta: "Inviato", colore: "blue" },
  firmato: { etichetta: "Firmato", colore: "green" },
  rifiutato: { etichetta: "Rifiutato", colore: "red" },
  scaduto: { etichetta: "Scaduto", colore: "orange" },
  archiviato: { etichetta: "Eliminato", colore: "dark" }, // eliminazione logica: resta nel database
};

export const STATI_VERSIONE: Record<StatoVersione, { etichetta: string; colore: string }> = {
  bozza: { etichetta: "Bozza", colore: "gray" },
  inviata: { etichetta: "Inviata", colore: "blue" },
  firmata: { etichetta: "Firmata", colore: "green" },
  rifiutata: { etichetta: "Rifiutata", colore: "red" },
  scaduta: { etichetta: "Scaduta", colore: "orange" },
  superata: { etichetta: "Superata", colore: "gray" },
};

export const TIPI_RIGA: Record<Exclude<TipoRiga, "prodotto_configurato" | "voce_prodotto" | "sconto">, string> = {
  libera: "Voce",
  sezione: "Titolo di sezione",
  testo: "Solo testo",
};

export const REGIMI_IVA: Record<RegimeIva, string> = {
  ordinaria_22: "22%",
  ridotta_10: "10%",
  mista_10_22: "Mista 10/22 (bene significativo)",
};

export const CANALI_INVIO: Record<CanaleInvio, string> = { email: "Email", whatsapp: "WhatsApp", a_mano: "Consegnato a mano" };

export const TIPI_INVIO: Record<TipoInvio, string> = {
  preventivo: "Preventivo",
  promemoria_scadenza: "Promemoria di scadenza",
  sollecito: "Sollecito",
  feedback: "Richiesta di feedback",
  grazie: "Grazie",
};

export const MOTIVI_RIFIUTO: Record<MotivoRifiuto, string> = {
  prezzo: "Prezzo",
  tempi: "Tempi",
  altro_fornitore: "Ha scelto un altro fornitore",
  lavoro_rimandato: "Lavoro rimandato",
  altro: "Altro",
};

export const METODI_FIRMA: Record<MetodoFirma, string> = {
  codice_whatsapp: "Codice WhatsApp",
  email_cliente: "Email del cliente",
  pdf_firmato_cliente: "PDF firmato dal cliente",
  conferma_ufficio: "Confermato dall'ufficio",
};

export const TIPI_TESTO: Record<TipoTesto, string> = {
  introduzione: "Introduzione",
  condizioni: "Condizioni",
  pagamento: "Pagamento",
  messaggio_invio: "Messaggio di invio",
  messaggio_promemoria: "Messaggio di promemoria",
};

export const STATI_INVIO: Record<string, string> = {
  in_coda: "in coda",
  inviato: "inviato",
  consegnato: "consegnato",
  letto: "letto",
  errore: "errore",
  saltato: "non inviato",
};

/** Testo decimale del backend -> numero (null se vuoto). */
export const numero = (v: string | number | null | undefined): number | null => (v === null || v === undefined || v === "" ? null : Number(v));

export const vuotoANull = (s: string | null | undefined) => (s && s.trim() ? s.trim() : null);

export const opzioni = (m: Record<string, string>) => Object.entries(m).map(([value, label]) => ({ value, label }));
