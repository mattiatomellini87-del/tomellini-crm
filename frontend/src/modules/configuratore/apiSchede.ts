// Schede tecniche dei materiali (spec 03, Allegato AF): API solo dell'Amministratore.
import { chiamaApi, inviaFile, inviaModulo } from "../../core/api";

export interface RifVoce {
  gruppo: string;
  codice: string;
}

export interface VoceSchedabile extends RifVoce {
  nome: string;
  gruppo_nome: string;
  avviso: boolean;
  non_serve: boolean;
  scheda_id: string | null;
  scheda_titolo: string | null;
}

export interface SchedaTecnica {
  id: string;
  titolo: string;
  documento_id: string;
  nome_file: string;
  pagine: number;
  dimensione: number;
  caricata_il: string;
  stato: "attivo" | "archiviato";
  voci: (RifVoce & { nome: string; gruppo_nome: string })[];
  precedenti: { id: string; nome_originale: string; creato_il: string }[];
}

const S = "/api/configuratore/schede-tecniche";

export const elencoSchede = (stato: "attivo" | "archiviato") => chiamaApi<SchedaTecnica[]>(S, { parametri: { stato } });
export const vociSchedabili = () => chiamaApi<VoceSchedabile[]>(`${S}/voci`);
export const caricaScheda = (titolo: string, file: File) => inviaModulo<SchedaTecnica>(S, { titolo }, file);
export const modificaScheda = (id: string, dati: { titolo: string; voci: RifVoce[] }) =>
  chiamaApi<SchedaTecnica>(`${S}/${id}`, { metodo: "PUT", corpo: dati });
export const sostituisciPdf = (id: string, file: File) => inviaFile<SchedaTecnica>(`${S}/${id}/pdf`, file);
export const archiviaScheda = (id: string) => chiamaApi<SchedaTecnica>(`${S}/${id}/archivia`, { metodo: "POST" });
export const ripristinaScheda = (id: string) => chiamaApi<SchedaTecnica>(`${S}/${id}/ripristina`, { metodo: "POST" });
export const segnaNonServe = (voce: RifVoce, non_serve: boolean) =>
  chiamaApi<void>(`${S}/voci/non-serve`, { corpo: { gruppo: voce.gruppo, codice: voce.codice, non_serve } });
