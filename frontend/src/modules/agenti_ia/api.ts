// Chiamate a /api/agenti-ia (vedi backend/app/modules/agenti_ia/schemas.py).
import { chiamaApi } from "../../core/api";

export interface BozzaRisposta {
  esecuzione_id: string | null;
  esito: "bozza" | "non_sicura" | "non_serve" | "non_disponibile";
  testo: string;
  motivo: string;
  telefonare: boolean;
  riusata: boolean;
}

export const chiediBozza = (d: {
  soggetto_id: string | null;
  numero: string;
  rifai?: boolean;
  istruzioni?: string | null;
  bozza_attuale?: string | null;
}) => chiamaApi<BozzaRisposta>("/api/agenti-ia/bozze-risposta", { corpo: d });

export interface RispostaPronta {
  passo: Percorso["passo"];
  canale: "whatsapp" | "email";
  testo: string;
  preparata_il: string;
}

export interface Percorso {
  id: string;
  numero: string;
  soggetto_id: string | null;
  cliente: string | null;
  passo: "attesa" | "saluto" | "domande" | "misure" | "concluso" | "ufficio";
  motivo: string | null;
  lavoro: "finestre_porte" | "ringhiere" | "inferriate" | "scuri" | "altro" | null;
  riassunto: string | null;
  bozza_stato: "attesa_scheda" | "richiesta" | "creata" | "errore" | null;
  bozza_errore: string | null;
  preventivo_id: string | null;
  risposta: RispostaPronta | null;
  creato_il: string;
}

export interface Impostazioni {
  prima_risposta_attiva: boolean;
}

export const impostazioni = () => chiamaApi<Impostazioni>("/api/agenti-ia/impostazioni");
export const salvaImpostazioni = (d: Impostazioni) => chiamaApi<Impostazioni>("/api/agenti-ia/impostazioni", { metodo: "PUT", corpo: d });
export const percorsi = (numero?: string) => chiamaApi<Percorso[]>("/api/agenti-ia/percorsi", { parametri: { numero } });
export const fermaPercorso = (id: string) => chiamaApi<Percorso>(`/api/agenti-ia/percorsi/${id}/ferma`, { metodo: "POST" });
export const preparaBozza = (id: string) => chiamaApi<Percorso>(`/api/agenti-ia/percorsi/${id}/bozza`, { metodo: "POST" });
export const risposteProntePercorsi = () => chiamaApi<Percorso[]>("/api/agenti-ia/risposte-pronte");
export const rispostaInviata = (id: string, d: { passo: Percorso["passo"]; testo: string }) =>
  chiamaApi<Percorso>(`/api/agenti-ia/percorsi/${id}/inviata`, { corpo: d });
export const saltaRisposta = (id: string) => chiamaApi<Percorso>(`/api/agenti-ia/percorsi/${id}/salta`, { metodo: "POST" });

export interface DatiScheda {
  nome: string | null;
  cognome: string | null;
  ditta: string | null;
  email: string | null;
  telefono: string | null;
  ruolo: string | null;
}

export interface SchedaProposta {
  esecuzione_id: string;
  dati: DatiScheda;
  da_controllare: string[];
}

export const schedaProposta = (mittente: string) =>
  chiamaApi<SchedaProposta | null>("/api/agenti-ia/schede-proposte", { parametri: { mittente } });
export const confermaScheda = (id: string, d: DatiScheda & { persona_nuova: boolean }) =>
  chiamaApi<{ soggetto_id: string | null; simile: string | null }>(`/api/agenti-ia/schede-proposte/${id}/conferma`, { corpo: d });
export const rifiutaScheda = (id: string) => chiamaApi<void>(`/api/agenti-ia/schede-proposte/${id}/rifiuta`, { metodo: "POST" });
