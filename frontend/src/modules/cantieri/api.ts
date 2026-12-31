// Chiamate a /api/cantieri (vedi backend/app/modules/cantieri/schemas.py) e letture ammesse:
// /api/anagrafiche (cliente e indirizzi) e /api/core (utenti), spec 09 §4.7.
import { useQuery } from "@tanstack/react-query";
import { chiamaApi, inviaModulo } from "../../core/api";
import type { Utente } from "../../core/tipi";

const C = "/api/cantieri";

export type StatoCantiere = "pianificato" | "aperto" | "sospeso" | "chiuso" | "archiviato";
export type StatoPresenza = "da_confermare" | "confermata" | "corretta";
export type StatoScontrino = "da_leggere" | "da_controllare" | "confermato" | "scartato";
export type StatoLavoro = "da_collegare" | "collegato" | "a_se" | "scartato";
export type MotivoNonLavorato = "ferie" | "malattia" | "programma_cambiato" | "altro";
export type TipoNota = "presenza" | "lavoro";
export type Numero = string | number;

export interface Cantiere {
  id: string;
  codice: string;
  nome: string;
  com_com_id: string;
  ana_sog_id: string | null;
  ana_ind_id: string | null;
  via: string | null;
  cap: string | null;
  comune: string | null;
  provincia: string | null;
  lat: Numero | null;
  lng: Numero | null;
  raggio_m: number;
  stato: StatoCantiere;
  data_inizio_prevista: string | null;
  data_fine_prevista: string | null;
  istruzioni_accesso: string | null;
  note: string | null;
  aperto_il: string | null;
  chiuso_il: string | null;
  creato_il: string;
  cliente: string | null;
  commessa_numero: string | null;
}

export interface Squadra {
  id: string;
  nome: string;
  caposquadra_id: string | null;
  note: string | null;
  stato: string;
  membri: string[];
}

export interface Uscita {
  id: string;
  can_can_id: string;
  can_squ_id: string | null;
  cor_ute_id: string | null;
  tecnici: string[];
  dal: string;
  al: string;
  ora_inizio: string;
  ora_fine: string;
  nota_evidenza: string | null;
  persone: string[];
  cantiere_codice: string | null;
  cantiere_nome: string | null;
  indirizzo: string | null;
  lat: Numero | null;
  lng: Numero | null;
  cor_cal_id: string | null;
  caposquadra_id: string | null;
}

export interface DatiUscita {
  can_can_id: string;
  can_squ_id: string | null;
  tecnici: string[];
  dal: string;
  al: string;
  ora_inizio: string;
  ora_fine: string;
  nota_evidenza: string | null;
}

export interface Presenza {
  id: string;
  can_can_id: string;
  cor_ute_id: string;
  registrata_da_cor_ute_id: string | null;
  data: string;
  ore: Numero | null;
  modo: string;
  stato: StatoPresenza;
  note: string | null;
  non_lavorato: boolean;
  motivo_non_lavorato: MotivoNonLavorato | null;
  nota_fatta_il: string | null;
}

export interface Scontrino {
  id: string;
  can_can_id: string;
  com_com_id: string;
  cor_ute_id: string;
  cor_doc_id: string;
  caricato_il: string;
  stato: StatoScontrino;
  data: string | null;
  fornitore: string | null;
  fornitore_partita_iva: string | null;
  numero: string | null;
  totale: Numero | null;
  imponibile: Numero | null;
  iva: Numero | null;
  descrizione: string | null;
  categoria: string | null;
  motivi_controllo: string[] | null;
}

export interface LavoroManuale {
  id: string;
  cor_ute_id: string;
  data: string;
  ore: Numero;
  cliente: string | null;
  luogo: string | null;
  descrizione: string | null;
  note: string | null;
  stato: StatoLavoro;
  motivo_scarto: string | null;
}

export interface GiornoMancante {
  data: string;
  cor_ute_id: string;
  can_can_id: string;
  cantiere_codice: string;
  cantiere_nome: string;
  pianificazione_id: string;
}

export interface NotaDaFare {
  tipo: TipoNota;
  id: string;
  cor_ute_id: string;
  data: string;
  testo: string;
  can_can_id: string | null;
  cantiere_codice: string | null;
  cantiere_nome: string | null;
  com_com_id: string | null;
  cliente: string | null;
  luogo: string | null;
  cor_cal_id: string | null;
  com_man_id: string | null;
}

export interface Risultato {
  tipo: "cantiere" | "presenza" | "lavoro" | "pianificazione" | "scontrino";
  id: string;
  can_can_id: string | null;
  titolo: string;
  dettaglio: string | null;
  data: string | null;
}

export interface Documento {
  id: string;
  documento_id: string;
  categoria: string;
  nome_originale: string | null;
  visibile_tecnici: boolean;
  creato_il: string | null;
}

export interface VoceDiario {
  id: string;
  can_can_id: string;
  cor_ute_id: string;
  data_ora: string;
  tipo: string;
  fase: string | null;
  testo: string | null;
  documenti: string[];
}

export interface CommessaLibera {
  com_com_id: string;
  dati: { numero?: string; titolo?: string; cliente_id?: string; indirizzo_id?: string | null };
}

export interface IndirizzoCliente {
  id: string;
  tipo: string;
  via: string | null;
  cap: string | null;
  comune: string | null;
  provincia: string | null;
  lat: Numero | null;
  lng: Numero | null;
}

// ---------- Cantieri ----------
export const elencoCantieri = (p: { testo?: string; stato?: string | null; comune?: string }) =>
  chiamaApi<Cantiere[]>(`${C}/cantieri`, { parametri: { ...p, limite: 500 } });
export const leggiCantiere = (id: string) => chiamaApi<Cantiere>(`${C}/cantieri/${id}`);
export const creaCantiere = (dati: Record<string, unknown>) => chiamaApi<Cantiere>(`${C}/cantieri`, { corpo: dati });
export const modificaCantiere = (id: string, dati: Record<string, unknown>) =>
  chiamaApi<Cantiere>(`${C}/cantieri/${id}`, { metodo: "PATCH", corpo: dati });
export const cambiaStato = (id: string, stato: StatoCantiere) => chiamaApi<Cantiere>(`${C}/cantieri/${id}/stato/${stato}`, { metodo: "POST" });
export const commesseLibere = () => chiamaApi<CommessaLibera[]>(`${C}/commesse-senza-cantiere`);
export const diario = (id: string) => chiamaApi<VoceDiario[]>(`${C}/cantieri/${id}/diario`);
export const cerca = (testo: string, can_can_id?: string) => chiamaApi<Risultato[]>(`${C}/cerca`, { parametri: { testo, can_can_id } });

// ---------- Squadre e uscite ----------
export const elencoSquadre = () => chiamaApi<Squadra[]>(`${C}/squadre`);
export const creaSquadra = (nome: string) => chiamaApi<Squadra>(`${C}/squadre`, { corpo: { nome } });
export const modificaSquadra = (id: string, dati: { nome?: string; caposquadra_id?: string | null; sciolta?: boolean }) =>
  chiamaApi<Squadra>(`${C}/squadre/${id}`, { metodo: "PATCH", corpo: dati });
export const aggiungiMembro = (id: string, utente: string) => chiamaApi<Squadra>(`${C}/squadre/${id}/membri`, { corpo: { cor_ute_id: utente } });
export const togliMembro = (id: string, utente: string) => chiamaApi<Squadra>(`${C}/squadre/${id}/membri/${utente}`, { metodo: "DELETE" });
export const elencoUscite = (p: { can_can_id?: string; dal?: string; al?: string }) => chiamaApi<Uscita[]>(`${C}/pianificazioni`, { parametri: p });
export const leggiUscita = (id: string) => chiamaApi<Uscita>(`${C}/pianificazioni/${id}`);
export const creaUscita = (dati: DatiUscita) => chiamaApi<Uscita>(`${C}/pianificazioni`, { corpo: dati });
export const modificaUscita = (id: string, dati: Partial<DatiUscita>) => chiamaApi<Uscita>(`${C}/pianificazioni/${id}`, { metodo: "PATCH", corpo: dati });
export const togliUscita = (id: string) => chiamaApi<Uscita>(`${C}/pianificazioni/${id}/annulla`, { metodo: "POST" });

// ---------- Presenze ----------
export const elencoPresenze = (p: { can_can_id?: string; cor_ute_id?: string; stato?: string | null; dal?: string; al?: string }) =>
  chiamaApi<Presenza[]>(`${C}/presenze`, { parametri: { ...p, limite: 1000 } });
export const aggiungiOre = (dati: { can_can_id: string; cor_ute_id: string; data: string; ore: string; note: string | null }) =>
  chiamaApi<Presenza>(`${C}/presenze`, { corpo: dati });
export const confermaPresenza = (id: string) => chiamaApi<Presenza>(`${C}/presenze/${id}/conferma`, { metodo: "POST" });
export const correggiPresenza = (id: string, ore: string, note: string | null) =>
  chiamaApi<Presenza>(`${C}/presenze/${id}/correggi`, { corpo: { ore, note } });
export const oreMancanti = () => chiamaApi<GiornoMancante[]>(`${C}/ore-mancanti`);

// ---------- Lavori non in elenco e note ----------
export const elencoLavori = (p: { stato?: StatoLavoro; dal?: string; al?: string }) => chiamaApi<LavoroManuale[]>(`${C}/lavori-manuali`, { parametri: p });
export const collegaLavoro = (id: string, can_can_id: string) => chiamaApi<LavoroManuale>(`${C}/lavori-manuali/${id}/collega`, { corpo: { can_can_id } });
export const lavoroASe = (id: string) => chiamaApi<LavoroManuale>(`${C}/lavori-manuali/${id}/a-se`, { metodo: "POST" });
export const scartaLavoro = (id: string, motivo: string | null) => chiamaApi<LavoroManuale>(`${C}/lavori-manuali/${id}/scarta`, { corpo: { motivo } });
export const noteDaFare = () => chiamaApi<NotaDaFare[]>(`${C}/note-da-fare`);
export const notaFatta = (n: NotaDaFare) => chiamaApi<void>(`${C}/note/${n.tipo}/${n.id}/fatta`, { metodo: "POST" });
export const appuntamentoDaNota = (n: NotaDaFare, dati: { titolo: string | null; inizio: string; fine: string; partecipanti: string[] }) =>
  chiamaApi<NotaDaFare>(`${C}/note/${n.tipo}/${n.id}/appuntamento`, { corpo: dati });
export const cosaMancaDaNota = (n: NotaDaFare) => chiamaApi<NotaDaFare>(`${C}/note/${n.tipo}/${n.id}/cosa-manca`, { corpo: {} });

// ---------- Scontrini ----------
export const elencoScontrini = (p: { stato?: string | null; can_can_id?: string }) => chiamaApi<Scontrino[]>(`${C}/scontrini`, { parametri: p });
export const correggiScontrino = (id: string, dati: Record<string, unknown>) => chiamaApi<Scontrino>(`${C}/scontrini/${id}`, { metodo: "PATCH", corpo: dati });
export const confermaScontrino = (id: string) => chiamaApi<Scontrino>(`${C}/scontrini/${id}/conferma`, { metodo: "POST" });
export const scartaScontrino = (id: string, motivo: string | null) => chiamaApi<Scontrino>(`${C}/scontrini/${id}/scarta`, { corpo: { motivo } });
export const rileggiScontrino = (id: string) => chiamaApi<Scontrino>(`${C}/scontrini/${id}/rileggi`, { metodo: "POST" });
export const caricaScontrino = (can_can_id: string, file: File) => inviaModulo<Scontrino>(`${C}/scontrini`, { can_can_id }, file);

// ---------- Documenti (della commessa) e lavoro da fare ----------
export const documentiCantiere = (id: string) => chiamaApi<Documento[]>(`${C}/cantieri/${id}/documenti`);
export const caricaDocumento = (id: string, categoria: string, file: File) => inviaModulo<Documento>(`${C}/cantieri/${id}/documenti`, { categoria }, file);
export const collegaDocumento = (id: string, documento_id: string, categoria: string) =>
  chiamaApi<Documento>(`${C}/cantieri/${id}/documenti/collega`, { corpo: { documento_id, categoria } });
export const visibileTecnici = (id: string, collegamento: string, visibile: boolean) =>
  chiamaApi<Documento>(`${C}/cantieri/${id}/documenti/${collegamento}/visibile-tecnici`, { metodo: "PUT", corpo: { visibile } });
export const schedeLavoro = (id: string) => chiamaApi<Record<string, unknown>[]>(`${C}/cantieri/${id}/lavoro`);
export const percorsoPdfLavoro = (id: string) => `${C}/cantieri/${id}/lavoro.pdf`;

// ---------- Telefono del tecnico ----------
export const usciteDelGiorno = (giorno: string) => chiamaApi<Uscita[]>(`${C}/app/oggi`, { parametri: { giorno } });
export const cantieriAperti = () => chiamaApi<{ id: string; codice: string; nome: string; indirizzo: string; pianificato_oggi: boolean }[]>(`${C}/app/cantieri-aperti`);
export const mieOre = (dal: string, al: string) => chiamaApi<Presenza[]>(`${C}/app/presenze`, { parametri: { dal, al } });
export const inviaOre = (dati: { id: string; can_can_id: string; data: string; ore: string; note: string | null; modo: string; per_cor_ute_id?: string | null }) =>
  chiamaApi<Presenza>(`${C}/app/presenze`, { corpo: dati });
export const mieOreMancanti = () => chiamaApi<GiornoMancante[]>(`${C}/app/ore-mancanti`);
export const nonLavorato = (dati: { id: string; can_can_id: string; data: string; motivo: MotivoNonLavorato; note: string | null }) =>
  chiamaApi<Presenza>(`${C}/app/non-lavorato`, { corpo: dati });
export const inviaLavoroManuale = (dati: { id: string; data: string; ore: string; cliente: string | null; luogo: string | null; descrizione: string | null; note: string | null }) =>
  chiamaApi<LavoroManuale>(`${C}/app/lavori-manuali`, { corpo: dati });
export const documentiPerTecnico = (id: string) => chiamaApi<Documento[]>(`${C}/app/cantieri/${id}/documenti`);
export const percorsoFileTecnico = (cantiere: string, documento: string) => `${C}/app/cantieri/${cantiere}/documenti/${documento}/file`;

// ---------- Foto e video (il cliente non le vede mai) ----------
export interface FotoDaCollegare {
  id: string;
  documento_id: string;
  cor_ute_id: string;
  scattata_il: string;
  lat: Numero | null;
  lng: Numero | null;
  tipo: string;
}
export const fotoDaCollegare = () => chiamaApi<FotoDaCollegare[]>(`${C}/foto-da-collegare`);
export const collegaFoto = (id: string, dati: { can_can_id?: string | null; ana_sog_id?: string | null; fase?: string | null }) =>
  chiamaApi<FotoDaCollegare>(`${C}/foto-da-collegare/${id}/collega`, { corpo: dati });
export const scartaFoto = (id: string) => chiamaApi<FotoDaCollegare>(`${C}/foto-da-collegare/${id}/scarta`, { metodo: "POST" });
export const salvaFoto = (
  file: File,
  campi: { id: string; can_can_id?: string | null; ana_sog_id?: string | null; fase?: string | null; scattata_il?: string | null; piu_tardi?: boolean; lat?: string | null; lng?: string | null },
) =>
  inviaModulo<{ documento_id: string; can_can_id: string | null; ana_sog_id: string | null }>(`${C}/foto`, campi, file);

// ---------- Letture da altri moduli ammessi ----------
export const leggiCliente = (id: string) =>
  chiamaApi<{ id: string; denominazione: string; indirizzi: IndirizzoCliente[] }>(`/api/anagrafiche/soggetti/${id}`);
export const documentiCliente = (id: string) =>
  chiamaApi<{ id: string; nome_originale: string; creato_il: string }[]>(`/api/anagrafiche/soggetti/${id}/documenti`);
export const cercaClienti = (testo: string) =>
  chiamaApi<{ id: string; denominazione: string }[]>("/api/anagrafiche/soggetti", { parametri: { testo, limite: 20 } });
const elencoUtenti = () => chiamaApi<Utente[]>("/api/core/utenti");

/** Utenti del CRM con i nomi, e i tecnici (ruolo Cantiere, attivi). */
export function useUtenti() {
  const { data = [] } = useQuery({ queryKey: ["cantieri", "utenti"], queryFn: elencoUtenti, staleTime: 60_000 });
  const nomi: Record<string, string> = {};
  for (const u of data) nomi[u.id] = `${u.nome} ${u.cognome}`.trim() || u.email;
  const tecnici = data.filter((u) => u.ruolo === "cantiere" && u.attivo);
  return { utenti: data, nomi, tecnici };
}

// ---------- Commesse: lettura ammessa (Cantieri dipende da Commesse), "Commesse" unica del 28/12/2026 ----------

const M = "/api/commesse";

export type StatoCommessa = "aperta" | "da_finire" | "chiusa" | "archiviata";

export interface Commessa {
  id: string;
  numero: string;
  titolo: string;
  pronta_il?: string | null;
  cliente_id: string;
  indirizzo_id: string | null;
  preventivo_id: string;
  versione_id: string | null;
  metodo_accettazione: string | null;
  stato: StatoCommessa;
  data_accettazione: string;
  data_chiusura: string | null;
  importo_contratto: Numero;
  note: string | null;
}

export interface Mancanza {
  id: string;
  descrizione: string;
  stato: "da_fare" | "fatta" | "annullata";
  fatta_il: string | null;
}

export interface Costo {
  id: string;
  categoria: string;
  descrizione: string | null;
  data: string;
  quantita: Numero | null;
  unita: string | null;
  importo: Numero;
  fonte: string;
  stato?: string;
}

export interface Ricavo {
  id: string;
  tipo: string;
  descrizione: string | null;
  data: string;
  importo: Numero;
  stato: string;
}

export interface RiepilogoEconomico {
  ricavi_contratto: Numero;
  ricavi_varianti: Numero;
  ricavi_totali: Numero;
  costi_per_categoria: Record<string, Numero>;
  ore_per_categoria: Record<string, Numero>;
  costi_totali: Numero;
  margine: Numero;
  margine_perc: Numero | null;
}

export interface CommessaDettaglio extends Commessa {
  mancanze: Mancanza[];
  costi: Costo[];
  ricavi: Ricavo[];
  riepilogo: RiepilogoEconomico;
  proponi_chiusura: boolean;
}

export const elencoCommesse = () => chiamaApi<Commessa[]>(`${M}/commesse`);
export const leggiCommessa = (id: string) => chiamaApi<CommessaDettaglio>(`${M}/commesse/${id}`);
export const aggiungiMancanza = (id: string, descrizione: string) =>
  chiamaApi<Mancanza>(`${M}/commesse/${id}/mancanze`, { corpo: { descrizione } });
export const mancanzaFatta = (id: string) => chiamaApi<Mancanza>(`${M}/mancanze/${id}/fatta`, { metodo: "POST" });
export const chiudiCommessa = (id: string) => chiamaApi<Commessa>(`${M}/commesse/${id}/chiudi`, { metodo: "POST" });
export const apriCantiereDiCommessa = (id: string) => chiamaApi<Cantiere>(`${C}/commesse/${id}/apri-cantiere`, { metodo: "POST" });

export const segnaPronta = (id: string) => chiamaApi<Commessa>(`${M}/commesse/${id}/pronta`, { metodo: "POST" });

// Giorno di montaggio dopo "Lavoro pronto" (31/12/2026, spec 06 §4.1-quinquies).
export type StatoPosa =
  | "non_pronta"
  | "azienda"
  | "controlla_tipo"
  | "senza_giorni"
  | "bozza"
  | "inviata"
  | "promemoria"
  | "in_attesa"
  | "da_leggere"
  | "scelto"
  | "altro_giorno"
  | "confermata";

export interface GiornoProposto {
  giorno: string;
  can_squ_id: string | null;
  squadra?: string | null;
}

export interface Posa {
  cantiere_id: string;
  commessa_id: string;
  numero: string;
  cliente: string | null;
  stato: StatoPosa;
  giorni: GiornoProposto[];
  bozza: string | null;
  canale: string | null;
  destinatario: string | null;
  pronta_il: string | null;
  chiesta_il: string | null;
  promemoria_il: string | null;
  risposta: string | null;
  risposta_il: string | null;
  confermata_il: string | null;
  can_pia_id: string | null;
}

export const leggiPosa = (id: string) => chiamaApi<Posa>(`${C}/cantieri/${id}/posa`);
export const posaDaGestire = () => chiamaApi<Posa[]>(`${C}/posa/da-gestire`);
export const giorniLiberi = (dal?: string) => chiamaApi<{ giorno: string; squadre: Squadra[] }[]>(`${C}/posa/giorni-liberi`, { parametri: dal ? { dal } : {} });
export const preparaPosa = (id: string) => chiamaApi<Posa>(`${C}/cantieri/${id}/posa/prepara`, { metodo: "POST" });
export const cambiaGiorniPosa = (id: string, giorni: GiornoProposto[]) => chiamaApi<Posa>(`${C}/cantieri/${id}/posa/giorni`, { metodo: "PUT", corpo: { giorni } });
export const inviaPosa = (id: string, testo: string | null) => chiamaApi<Posa>(`${C}/cantieri/${id}/posa/invia`, { corpo: { testo } });
export const promemoriaPosa = (id: string, testo: string | null) => chiamaApi<Posa>(`${C}/cantieri/${id}/posa/promemoria`, { corpo: { testo } });
export const rispostaPosa = (id: string, risposta: string) => chiamaApi<Posa>(`${C}/cantieri/${id}/posa/risposta`, { corpo: { risposta } });
export const confermaPosa = (id: string, dati: { giorno: string; can_squ_id: string; ora_inizio: string; ora_fine: string; testo: string | null }) =>
  chiamaApi<Posa>(`${C}/cantieri/${id}/posa/conferma`, { corpo: dati });
