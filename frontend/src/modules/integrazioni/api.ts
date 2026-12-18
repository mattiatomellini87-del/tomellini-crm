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
