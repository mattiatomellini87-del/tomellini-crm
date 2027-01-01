// Chiamate a /api/anagrafiche (vedi backend/app/modules/anagrafiche/schemas.py).
import { chiamaApi, inviaFile, inviaModulo, type Parametri } from "../../core/api";
import type { Ruolo, Utente } from "../../core/tipi";

export type TipoSoggetto = "azienda" | "privato";
export type RuoloSoggetto = "cliente" | "potenziale" | "fornitore" | "progettista" | "altro";
export type StatoSoggetto = "attivo" | "archiviato";
export type StatoValidazione = "da_verificare" | "verificato" | "duplicato_rilevato" | "richiede_revisione";
export type TipoIndirizzo = "sede legale" | "sede operativa" | "residenza" | "altro";
export type TipoRecapito = "telefono" | "cellulare" | "email";
export type Canale = "telefono" | "whatsapp" | "email" | "nota" | "cantiere";
export type Direzione = "entrata" | "uscita";

export interface DatiSoggetto {
  tipo: TipoSoggetto;
  ruoli: RuoloSoggetto[];
  ragione_sociale: string | null;
  nome: string | null;
  cognome: string | null;
  partita_iva: string | null;
  codice_fiscale: string | null;
  codice_sdi: string | null;
  pec: string | null;
  note: string | null;
}

export interface Soggetto extends DatiSoggetto {
  id: string;
  denominazione: string;
  stato: StatoSoggetto;
  stato_validazione: StatoValidazione;
  validazione_nota: string | null;
  validato_il: string | null;
  duplicato_di_id: string | null;
  messaggi_consenso_il: string | null;
  messaggi_stop_il: string | null;
  creato_il: string;
  modificato_il: string;
}

export interface DatiReferente {
  nome: string | null;
  cognome: string | null;
  ruolo: string | null;
  note: string | null;
}
export interface Referente extends DatiReferente {
  id: string;
  soggetto_id: string;
}

export interface DatiIndirizzo {
  tipo: TipoIndirizzo;
  via: string | null;
  cap: string | null;
  comune: string | null;
  provincia: string | null;
  nazione: string | null;
}
export interface Indirizzo extends DatiIndirizzo {
  id: string;
  soggetto_id: string;
  lat?: string | null;
  lng?: string | null;
  posizione_origine?: "automatica" | "manuale" | null; // spec 01 §5.7
  posizione_cercata_il?: string | null;
}

export interface DatiRecapito {
  tipo: TipoRecapito;
  valore: string;
  referente_id: string | null;
  whatsapp: boolean;
  principale: boolean;
}
export interface Recapito extends DatiRecapito {
  id: string;
  soggetto_id: string;
}

export interface SoggettoDettaglio extends Soggetto {
  referenti: Referente[];
  indirizzi: Indirizzo[];
  recapiti: Recapito[];
}

export interface PossibileDuplicato {
  soggetto: Soggetto;
  motivi: string[];
  punteggio: number;
}

export interface Allegato {
  documento_id: string;
  nome_originale: string;
  estensione: string;
  dimensione: number;
  stato_conversione: string;
  pdf_id: string | null;
  provenienza: string | null;
}

export interface Contatto {
  id: string;
  soggetto_id: string | null;
  referente_id: string | null;
  operatore_id: string | null;
  canale: Canale;
  direzione: Direzione | null;
  data_ora: string;
  oggetto: string | null;
  testo: string | null;
  durata_sec: number | null;
  esito: string | null;
  mittente: string | null;
  /** Nome del profilo WhatsApp di chi ha scritto. */
  nome_mittente: string | null;
  /** Scheda che sembra la stessa persona, da confermare. */
  suggerito_id: string | null;
  suggerito_nome: string | null;
  appuntamento_id: string | null;
  allegati: Allegato[];
  collegamento: string | null; // pagina da aprire, es. /cantieri/<id> per le voci di cantiere
}

export interface NuovoContatto {
  canale: Canale;
  direzione: Direzione | null;
  data_ora: string;
  soggetto_id: string;
  referente_id: string | null;
  mittente: string | null;
  oggetto: string | null;
  testo: string | null;
  durata_sec: number | null;
  esito: string | null;
}

export interface DatiAppuntamento {
  titolo: string;
  inizio: string;
  fine: string;
  luogo: string | null;
  partecipanti: string[];
}

export interface Documento {
  id: string;
  nome_originale: string;
  estensione: string;
  mime: string;
  dimensione: number;
  origine_id: string | null;
  stato_conversione: string;
  creato_il: string;
}

export interface RigaDaControllare {
  riga: number;
  motivo: string;
  importata: boolean;
  soggetto_id: string | null;
}

export interface RisultatoImport {
  documento_id: string;
  creati: number;
  da_controllare: RigaDaControllare[];
}

export interface FiltriSoggetti extends Parametri {
  testo?: string;
  tipo?: TipoSoggetto | null;
  ruolo?: RuoloSoggetto | null;
  stato?: StatoSoggetto | null;
  stato_validazione?: StatoValidazione | null;
  limite?: number;
  salta?: number;
}

export interface UltimoContatto {
  canale: Canale;
  direzione: Direzione | null;
  data_ora: string;
  oggetto: string | null;
  testo: string | null;
  durata_sec: number | null;
  esito: string | null;
}

export interface Conversazione {
  soggetto: Soggetto;
  ultimo: UltimoContatto | null;
  da_rispondere: boolean;
  telefono: string | null;
  email: string | null;
  comune: string | null;
}

export interface ConteggiViste {
  conversazioni: number;
  da_rispondere: number;
  da_abbinare: number;
  canali: Record<Exclude<Canale, "cantiere">, number>;
  contatti: number;
  ruoli: Record<RuoloSoggetto, number>;
  archiviati: number;
}

export interface FiltriConversazioni extends FiltriSoggetti {
  canale?: Canale | null;
  da_rispondere?: boolean;
  tutti?: boolean;
}

export interface FiltriTimeline extends Parametri {
  canale?: Canale | null;
  direzione?: Direzione | null;
  dal?: string | null;
  al?: string | null;
  piu_recenti_prima: boolean;
  operatore_id?: string | null;
  limite?: number;
}

/** Un numero a cui si può rispondere su WhatsApp, e fino a quando (24 ore dal suo ultimo messaggio). */
export interface FinestraWhatsApp {
  numero: string;
  referente_id: string | null;
  scade_il: string;
  aperta: boolean;
  ultimo_contatto_id: string;
  da_rispondere: boolean;
}

// Permessi (specifica 01 §10 e backend): Amministratore, Ufficio e Agente leggono tutto, Cantiere solo la scheda ridotta; scrivono Amministratore, Ufficio e Agente;
// l'import da Excel è solo per Amministratore e Ufficio.
export const puoModificare = (r: Ruolo) => r === "amministratore" || r === "ufficio" || r === "agente";
export const puoImportare = (r: Ruolo) => r === "amministratore" || r === "ufficio";

const B = "/api/anagrafiche";

export const cercaSoggetti = (filtri: FiltriSoggetti) => chiamaApi<Soggetto[]>(`${B}/soggetti`, { parametri: filtri });
export const conversazioni = (filtri: FiltriConversazioni) => chiamaApi<Conversazione[]>(`${B}/conversazioni`, { parametri: filtri });
export const conteggiViste = () => chiamaApi<ConteggiViste>(`${B}/viste`);
export const creaSoggetto = (d: DatiSoggetto) => chiamaApi<SoggettoDettaglio>(`${B}/soggetti`, { corpo: d });
export const leggiSoggetto = (id: string) => chiamaApi<SoggettoDettaglio>(`${B}/soggetti/${id}`);
export const modificaSoggetto = (id: string, d: Partial<DatiSoggetto>) =>
  chiamaApi<SoggettoDettaglio>(`${B}/soggetti/${id}`, { metodo: "PATCH", corpo: d });
export const archiviaSoggetto = (id: string) => chiamaApi<Soggetto>(`${B}/soggetti/${id}/archivia`, { metodo: "POST" });
export const ripristinaSoggetto = (id: string) => chiamaApi<Soggetto>(`${B}/soggetti/${id}/ripristina`, { metodo: "POST" });
export const impostaValidazione = (id: string, d: { stato: StatoValidazione; nota: string | null; duplicato_di_id: string | null }) =>
  chiamaApi<Soggetto>(`${B}/soggetti/${id}/validazione`, { corpo: d });
export const impostaMessaggi = (id: string, d: { consenso?: boolean; stop?: boolean }) =>
  chiamaApi<Soggetto>(`${B}/soggetti/${id}/messaggi`, { corpo: d });
export const possibiliDuplicati = (id: string) => chiamaApi<PossibileDuplicato[]>(`${B}/soggetti/${id}/possibili-duplicati`);

export const creaReferente = (soggettoId: string, d: DatiReferente) =>
  chiamaApi<Referente>(`${B}/soggetti/${soggettoId}/referenti`, { corpo: d });
export const modificaReferente = (id: string, d: DatiReferente) => chiamaApi<Referente>(`${B}/referenti/${id}`, { metodo: "PUT", corpo: d });
export const creaIndirizzo = (soggettoId: string, d: DatiIndirizzo) =>
  chiamaApi<Indirizzo>(`${B}/soggetti/${soggettoId}/indirizzi`, { corpo: d });
export const modificaIndirizzo = (id: string, d: DatiIndirizzo) => chiamaApi<Indirizzo>(`${B}/indirizzi/${id}`, { metodo: "PUT", corpo: d });
export const creaRecapito = (soggettoId: string, d: DatiRecapito) =>
  chiamaApi<Recapito>(`${B}/soggetti/${soggettoId}/recapiti`, { corpo: d });
export const modificaRecapito = (id: string, d: DatiRecapito) => chiamaApi<Recapito>(`${B}/recapiti/${id}`, { metodo: "PUT", corpo: d });

export const timeline = (soggettoId: string, filtri: FiltriTimeline) =>
  chiamaApi<Contatto[]>(`${B}/soggetti/${soggettoId}/timeline`, { parametri: filtri });
export const registraContatto = (d: NuovoContatto) => chiamaApi<Contatto>(`${B}/contatti`, { corpo: d });
export const fissaAppuntamento = (contattoId: string, d: DatiAppuntamento) =>
  chiamaApi<Contatto>(`${B}/contatti/${contattoId}/appuntamento`, { corpo: d });
export const allegaAlContatto = (contattoId: string, file: File) => inviaFile<Contatto>(`${B}/contatti/${contattoId}/allegati`, file);
export const contattiDaAbbinare = () => chiamaApi<Contatto[]>(`${B}/contatti/da-abbinare`, { parametri: { limite: 1000 } });
export const abbinaContatto = (contattoId: string, d: { soggetto_id: string; referente_id: string | null; salva_recapito: boolean }) =>
  chiamaApi<Contatto>(`${B}/contatti/${contattoId}/abbina`, { corpo: d });

export const finestreWhatsApp = (di: { soggetto_id?: string; numero?: string | null }) =>
  chiamaApi<FinestraWhatsApp[]>(`${B}/whatsapp/finestre`, { parametri: di });
export const rispondiWhatsApp = (d: { numero: string; soggetto_id: string | null; testo: string; chiave: string }, file: File | null) =>
  inviaModulo<{ invio_id: string }>(`${B}/whatsapp/risposte`, d, file);

export const scriviEmail = (d: { soggetto_id: string; destinatario: string; oggetto: string; testo: string; chiave: string }, file: File | null) =>
  inviaModulo<{ invio_id: string }>(`${B}/email`, d, file);
export const whatsappDaApp = (soggettoId: string, d: { numero: string; testo: string; chiave: string }) =>
  chiamaApi<Contatto>(`${B}/soggetti/${soggettoId}/whatsapp-da-app`, { corpo: d });

export const documentiSoggetto = (soggettoId: string) => chiamaApi<Documento[]>(`${B}/soggetti/${soggettoId}/documenti`);
export const caricaDocumento = (soggettoId: string, file: File) =>
  inviaFile<Documento>(`${B}/soggetti/${soggettoId}/documenti`, file);
export const importaExcel = (file: File) => inviaFile<RisultatoImport>(`${B}/importa-excel`, file);

// Scheda ridotta del ruolo Cantiere (spec 01 §10): nome, indirizzi, telefoni, referenti e foto.
export interface SoggettoCantiere {
  id: string;
  tipo: TipoSoggetto;
  denominazione: string;
  ragione_sociale: string | null;
  nome: string | null;
  cognome: string | null;
}
export interface TelefonoCantiere {
  id: string;
  tipo: TipoRecapito;
  valore: string;
  referente_id: string | null;
  principale: boolean;
}
export interface ReferenteCantiere {
  id: string;
  nome: string | null;
  cognome: string | null;
  ruolo: string | null;
}
// Niente indirizzi del cliente per il ruolo Cantiere (26/12/2026): solo quello del cantiere, in Cantieri.
export interface SoggettoCantiereDettaglio extends SoggettoCantiere {
  telefoni: TelefonoCantiere[];
  referenti: ReferenteCantiere[];
}
export const vedeSoloSchedaRidotta = (r: Ruolo) => r === "cantiere";
export const cercaSoggettiCantiere = (filtri: { testo?: string; limite: number; salta: number }) =>
  chiamaApi<SoggettoCantiere[]>(`${B}/cantiere/soggetti`, { parametri: filtri });
export const leggiSoggettoCantiere = (id: string) => chiamaApi<SoggettoCantiereDettaglio>(`${B}/cantiere/soggetti/${id}`);
// Foto e video del soggetto con la provenienza (spec 01 §5.6). Uso interno: il cliente non le vede mai.
export interface FotoSoggetto {
  documento: Documento;
  tipo: "foto" | "video";
  provenienza: string;
}
export const fotoEVideo = (id: string) => chiamaApi<FotoSoggetto[]>(`${B}/soggetti/${id}/foto`);

export const fotoSoggetto = (id: string) => chiamaApi<Documento[]>(`${B}/cantiere/soggetti/${id}/foto`);

// Dal Core: utenti per operatori e partecipanti agli appuntamenti.
export const elencoUtenti = () => chiamaApi<Utente[]>("/api/core/utenti");
