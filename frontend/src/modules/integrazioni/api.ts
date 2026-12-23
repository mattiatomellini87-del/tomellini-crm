// Chiamate a /api/integrazioni usate dalle schermate di Integrazioni.
import { chiamaApi } from "../../core/api";

export interface StatoCollegamento {
  app_id: string | null;
  config_id: string | null;
  versione_api: string;
  pronto_per_collegare: boolean;
  attivo: boolean;
  numero_id: string | null;
}

export interface EsitoCollegamento {
  waba_id: string;
  numero_id: string;
  iscrizione: boolean;
  sincronizzazione_contatti: boolean;
  errori: string[];
}

export const statoCollegamento = () => chiamaApi<StatoCollegamento>("/api/integrazioni/whatsapp/collegamento");

export const completaCollegamento = (dati: { codice: string; waba_id: string; numero_id: string }) =>
  chiamaApi<EsitoCollegamento>("/api/integrazioni/whatsapp/collegamento", { corpo: dati });

// ---------- Centralino (specifica 07, §4.2) ----------

export interface ChiamataInArrivo {
  callid: string;
  numero: string | null;
  stato: "squilla" | "in_corso" | "finita";
  interno: string | null;
  inizio: string | null;
  soggetto_id: string | null;
  soggetto_nome: string | null;
  contatto_id: string | null;
}

export interface Interno {
  id: string;
  numero: string;
  descrizione: string | null;
  utente_id: string | null;
  avvisi: boolean;
  attivo: boolean;
}

export interface UtenteBreve {
  id: string;
  nome: string | null;
  cognome: string | null;
  email: string;
  attivo: boolean;
}

export const chiamateInArrivo = () => chiamaApi<ChiamataInArrivo[]>("/api/integrazioni/centralino/in-arrivo");
export const mieiInterni = () => chiamaApi<Interno[]>("/api/integrazioni/centralino/miei-interni");
export const elencoInterni = () => chiamaApi<Interno[]>("/api/integrazioni/centralino/interni");
export const nuovoInterno = (dati: {
  numero: string;
  descrizione: string | null;
  utente_id: string | null;
  avvisi: boolean;
}) => chiamaApi<Interno>("/api/integrazioni/centralino/interni", { corpo: dati });
export const modificaInterno = (id: string, dati: Partial<Omit<Interno, "id" | "numero">>) =>
  chiamaApi<Interno>(`/api/integrazioni/centralino/interni/${id}`, {
    metodo: "PATCH",
    corpo: dati,
  });
export const utentiPerInterni = () => chiamaApi<UtenteBreve[]>("/api/core/utenti");

/** Fa squillare il proprio telefono e poi chiama il numero (lo esegue il ponte dell'ufficio). */
export const chiama = (numero: string) =>
  chiamaApi<{ id: string; numero: string }>("/api/integrazioni/centralino/chiama", { corpo: { numero } });

/** Nuovo soggetto da un numero che chiama: Nome, Cognome, Ditta e il numero tra i recapiti. */
export async function creaSoggettoDaChiamata(numero: string, dati: { nome: string; cognome: string; ditta: string }) {
  const ditta = dati.ditta.trim();
  const soggetto = await chiamaApi<{ id: string }>("/api/anagrafiche/soggetti", {
    corpo: {
      tipo: ditta ? "azienda" : "privato",
      ruoli: ["potenziale"],
      ragione_sociale: ditta || null,
      nome: dati.nome.trim() || null,
      cognome: dati.cognome.trim() || null,
    },
  });
  await chiamaApi(`/api/anagrafiche/soggetti/${soggetto.id}/recapiti`, {
    corpo: {
      tipo: numero.startsWith("+393") ? "cellulare" : "telefono",
      valore: numero,
      principale: true,
    },
  });
  return soggetto.id;
}

/** Nota di esito a fine chiamata, nella timeline del soggetto. */
export const salvaNotaChiamata = (soggettoId: string, testo: string) =>
  chiamaApi("/api/anagrafiche/contatti", {
    corpo: {
      canale: "nota",
      data_ora: new Date().toISOString(),
      soggetto_id: soggettoId,
      testo: `Esito chiamata: ${testo}`,
    },
  });
