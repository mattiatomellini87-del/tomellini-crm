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

export interface RispostaInviata {
  id: string;
  testo: string | null;
  allegati: number;
  stato: string; // in_coda, inviato, consegnato, letto, errore
  errore: string | null;
  creato_il: string;
}

export const risposteWhatsApp = (numero: string) =>
  chiamaApi<RispostaInviata[]>("/api/integrazioni/whatsapp/risposte", { parametri: { numero } });
export const riprovaRisposta = (id: string) =>
  chiamaApi<RispostaInviata>(`/api/integrazioni/whatsapp/risposte/${id}/riprova`, { metodo: "POST" });
