// Chiamate a /api/core usate dalle schermate del Core.
import { chiamaApi } from "../../core/api";
import type { Ruolo, Utente } from "../../core/tipi";

export interface Appuntamento {
  id: string;
  titolo: string;
  inizio: string;
  fine: string;
  luogo: string | null;
  descrizione: string | null;
  organizzatore_id: string | null;
  partecipanti: string[];
  modulo: string | null;
  riferimento_id: string | null;
  stato: string;
  origine: string;
}

export interface DatiAppuntamento {
  titolo: string;
  inizio: string;
  fine: string;
  luogo: string | null;
  descrizione: string | null;
  partecipanti: string[];
}

export interface NuovoUtente {
  email: string;
  password: string;
  nome: string;
  cognome: string;
  ruolo: Ruolo;
  telefono: string | null;
}

export const elencoUtenti = () => chiamaApi<Utente[]>("/api/core/utenti");
export const creaUtente = (dati: NuovoUtente) => chiamaApi<Utente>("/api/core/utenti", { corpo: dati });
export const disattivaUtente = (id: string) => chiamaApi<Utente>(`/api/core/utenti/${id}/disattiva`, { metodo: "POST" });
export const riattivaUtente = (id: string) => chiamaApi<Utente>(`/api/core/utenti/${id}/riattiva`, { metodo: "POST" });

export const appuntamenti = (dal: string, al: string) =>
  chiamaApi<Appuntamento[]>("/api/core/calendario", { parametri: { dal, al } });
export const creaAppuntamento = (dati: DatiAppuntamento) =>
  chiamaApi<Appuntamento>("/api/core/calendario", { corpo: dati });
export const modificaAppuntamento = (id: string, dati: DatiAppuntamento) =>
  chiamaApi<Appuntamento>(`/api/core/calendario/${id}`, { metodo: "PATCH", corpo: dati });
export const annullaAppuntamento = (id: string) =>
  chiamaApi<void>(`/api/core/calendario/${id}/annulla`, { metodo: "POST" });

export const linkCalendario = () => chiamaApi<{ url: string }>("/api/core/calendario/link");
export const rigeneraLinkCalendario = () =>
  chiamaApi<{ url: string }>("/api/core/calendario/link/rigenera", { metodo: "POST" });
