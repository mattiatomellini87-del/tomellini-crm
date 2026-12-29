// Chiamate a /api/configuratore (vedi backend/app/modules/configuratore/schemas.py).
// Il Configuratore lo usano solo Ufficio e Amministratore (spec 03, §4.5).
// Gli importi arrivano dal backend come testo decimale (es. "1041.00").
import { chiamaApi, type Parametri } from "../../core/api";
import type { Ruolo } from "../../core/tipi";

export type TipoOpzione = "scelta_singola" | "scelta_multipla" | "numero" | "testo";
export type Gravita = "blocca" | "richiede_revisione" | "fuori_standard" | "avviso";
export type EsitoTecnico = "da_controllare" | "ok" | "richiede_revisione" | "fuori_standard" | "validata_ufficio";
export type StatoConfigurazione = "bozza" | "in_uso" | "sostituita" | "archiviata";
export type Passo = "prodotto" | "misure" | "apertura" | "colori" | "vetri_accessori";
export type AperturaAnta =
  | "fissa"
  | "battente"
  | "ribalta"
  | "anta_ribalta"
  // Allegato Q (16/12/2026)
  | "fissa_telaio"
  | "battente_esterna"
  | "ribalta_maniglia_basso"
  | "ribalta_maniglia_destra"
  | "ribalta_maniglia_sinistra"
  | "scorrevole"
  | "alzante_scorrevole"
  | "traslante"
  | "bilico_orizzontale"
  | "bilico_verticale"
  // Allegato T (17/12/2026), porte
  | "libro"
  | "rototraslante";
export type Lato = "sinistra" | "destra";

/** Un'anta, da sinistra a destra vista dall'interno. larghezza_mm null = ante uguali. */
export interface Anta {
  larghezza_mm: number | null;
  apertura: AperturaAnta;
  /** Cerniere per battenti e porte, verso di apertura per le scorrevoli. */
  lato: Lato | null;
  /** Allegato Q: solo disegno, senza prezzo. Altezze dei traversi in mm dal basso dell'anta. */
  traversi_mm?: number[];
  inglesine_righe?: number;
  inglesine_colonne?: number;
  /** Maniglione antipanico (porte). */
  antipanico?: boolean;
  /** Porte a 2 ante (Allegato T): anta semifissa, senza maniglia. */
  semifissa?: boolean;
}

/** Ante senza parti apribili. */
export const isFissa = (a: AperturaAnta) => a === "fissa" || a === "fissa_telaio";

export interface Categoria {
  id: string;
  padre_id: string | null;
  codice: string;
  nome: string;
  ordine: number;
}

export interface Valore {
  id: string;
  codice: string;
  nome: string;
  documento_id: string | null;
  colore_hex: string | null;
  descrizione: string | null;
  /** Maggiorazione del listino in vigore, es. "+35 € a pezzo"; vuota se la scelta non costa di più. */
  maggiorazione: string | null;
}

export interface Opzione {
  id: string;
  codice: string;
  nome: string;
  tipo: TipoOpzione;
  obbligatoria: boolean;
  predefinito_id: string | null;
  valori: Valore[];
  passo: Passo;
  aiuto: string | null;
  visibile: boolean;
  /** Allegato V: valori già scelti nelle configurazioni nuove, che si possono togliere. */
  valori_proposti?: string[];
}

export interface Prodotto {
  id: string;
  categoria_id: string;
  codice: string;
  nome: string;
  descrizione: string | null;
  materiale: string | null;
  sistema: string | null;
  unita_misura: string;
  larghezza_min_mm: number | null;
  larghezza_max_mm: number | null;
  altezza_min_mm: number | null;
  altezza_max_mm: number | null;
  peso_anta_max_kg: string | null;
  documento_id: string | null;
  tipi?: string[];
  /** Codice dell'articolo nel listino Tomellini (Allegato P); vuoto per i prodotti creati nel CRM. */
  codice_esterno?: string | null;
  /** Disegno della finestra, ante e aperture: solo per i gruppi dei serramenti (Allegato S). */
  con_disegno?: boolean;
  /** "finestra", "porta" (Allegato T) o null. */
  tipo_disegno?: "finestra" | "porta" | "inferriata" | "parapetto" | "cancello" | "tapparella" | "zanzariera" | "persiana" | "portone" | null;
  porta?: PortaInfo | null;
  /** Inferriata (Allegato U): fissa o apribile, con o senza doppio snodo. */
  inferriata?: { apribile: boolean; snodo: boolean } | null;
  /** Telo della tapparella (Allegato Z); le voci accessorie del gruppo non hanno disegno. */
  tapparella?: { tipo: string; passo_mm: number } | null;
  /** Parapetti, recinzione e cancelli (Allegato X): com'è fatto, letto dal nome della voce. */
  parapetto?: ParapettoInfo | null;
  /** Zanzariera (Allegato Y): verticale, orizzontale o fissa; solo le orizzontali hanno ante e lato cassonetto. */
  zanzariera?: { tipo: "verticale" | "orizzontale" | "fissa"; motorizzata: boolean } | null;
  /** Persiana venduta da sola (Allegato AB): ante e tipo dal nome; con_lato = si sceglie il lato persiana. */
  persiana?: { principale: number; altro: number; tipo: string; interna: boolean; libro: boolean; con_lato: boolean } | null;
  /** Portone o serranda (Allegato AD): tipo dal nome; scelta = cosa si sceglie (vuoto = niente). */
  portone?: PortoneInfo | null;
}

/** Portone o serranda letto dal nome della voce (Allegato AD). */
export interface PortoneInfo {
  tipo: "sezionale" | "basculante" | "scorrevole" | "rapida" | "serranda" | "battente";
  ante: number;
  porta_pedonale: boolean;
  motorizzato: boolean;
  finitura: string;
  sigla: string | null;
  scelta: "porta_pedonale" | "verso" | "lato_motore" | "battente" | null;
}

/** Parapetto, recinzione o cancello letto dal nome della voce (Allegato X). */
export interface ParapettoInfo {
  tipo: "parapetto" | "recinzione" | "cancello_pedonale" | "cancello_carraio";
  vetro: boolean;
  materiale: string;
  corrimano: string | null;
  led: boolean;
  inclinato: boolean;
  altezza_mm: number;
}

/** Porta letta dal nome della voce (Allegato T): numero di ante e tipo non si scelgono. */
export interface PortaInfo {
  ante: number;
  tipo: "battente" | "scorrevole_scomparsa" | "scorrevole_ridosso" | "libro" | "soffietto" | "rototraslante";
  lavorata: boolean;
  vetro: boolean;
  oblo: boolean;
  blindata: boolean;
  sigla: string | null;
}

export interface ProdottoDettaglio extends Prodotto {
  opzioni: Opzione[];
}

export interface Listino {
  id: string;
  codice: string;
  nome: string;
  valido_dal: string;
  valido_al: string | null;
  stato: string;
}

export interface Scelta {
  opzione: string;
  valori: string[];
  testo?: string | null;
}

export interface DatiConfigurazione {
  prodotto_id: string;
  quantita: number | string;
  larghezza_mm: number;
  altezza_mm: number;
  scelte: Scelta[];
  ante?: Anta[];
  altezza_sopraluce_mm?: number | null;
  /** Allegato U: scelte di disegno delle varianti, per codice dell'opzione (es. TOM_INFERRIATE_NEW). */
  varianti_disegno?: Record<string, VarianteDisegno>;
}

/** Inferriata come variante del serramento: 1 o 2 ante, cerniere viste dall'esterno (Allegato U). */
export interface VarianteDisegno {
  ante?: number | null;
  lato?: Lato | null;
}

export interface Problema {
  regola: string | null;
  gravita: Gravita;
  messaggio: string;
  opzione?: string | null;
  /** Passaggio del percorso dove si corregge. */
  passo?: Passo | null;
}

export interface EsitoValidazione {
  problemi: Problema[];
  esito: EsitoTecnico;
  bloccante: boolean;
}

export type TipoFonte = "listino_fornitore" | "internet" | "stima_ia";

/** Provenienza e composizione di un prezzo consigliato (Allegato P.13); null = non registrate. */
export interface ComposizioneConsigliato {
  tipo_fonte: TipoFonte | null;
  fonte_breve: string | null;
  costo_materiale: string | null;
  ore_officina: string | null;
  ore_montaggio: string | null;
  manodopera: string | null;
  costi_generali: string | null;
  utile: string | null;
  composizione_stimata: boolean;
}

export interface VocePrezzo extends ComposizioneConsigliato {
  descrizione: string;
  calcolo: string;
  importo: string;
  /** Stesso calcolo con il prezzo consigliato (Allegato P). */
  importo_consigliato: string | null;
  /** La riga ha una stima sua. */
  stima: boolean;
  /** Testo completo della fonte, con il calcolo. */
  fonte: string | null;
}

/** Montaggio in cantiere indicativo, per tutta la quantità (Allegato P.17): non è nei totali consigliati. */
export interface MontaggioMedio {
  ore_lavoro: string;
  costo: string;
  prezzo: string;
}

/** Somma delle voci per tutta la quantità. */
export interface ComposizioneTotale {
  costo_materiale: string;
  ore_officina: string;
  ore_montaggio: string;
  costo_officina: string;
  costo_montaggio: string;
  costi_generali: string;
  utile: string;
  senza_composizione: string;
  stimata: boolean;
}

export interface DettaglioPrezzo {
  listino_id: string | null;
  listino_codice: string | null;
  superficie_mq: string;
  superficie_fatturata_mq: string;
  voci: VocePrezzo[];
  prezzo_unitario: string | null;
  prezzo_totale: string | null;
  avviso: string | null;
  prezzo_unitario_consigliato?: string | null;
  prezzo_totale_consigliato?: string | null;
  composizione?: ComposizioneTotale | null;
  montaggio_medio?: MontaggioMedio | null;
}

export interface Anteprima {
  validazione: EsitoValidazione;
  prezzo: DettaglioPrezzo;
  descrizione: string;
  disegno_interno: string;
  disegno_esterno: string;
  uw?: string | null;
  uw_nota?: string | null;
}

export interface OpzioneScelta {
  opzione_id: string;
  valore_id: string | null;
  opzione: string;
  valore: string;
  prezzo: string;
  opzione_codice: string | null;
  valore_codice: string | null;
  passo: Passo | null;
}

export interface Configurazione {
  id: string;
  codice: string;
  versione: number;
  precedente_id: string | null;
  prodotto_id: string;
  prodotto_codice: string;
  prodotto_nome: string;
  listino_id: string | null;
  descrizione: string;
  unita_misura: string;
  quantita: string;
  larghezza_mm: number;
  altezza_mm: number;
  ante: Anta[];
  altezza_sopraluce_mm: number | null;
  varianti_disegno?: Record<string, VarianteDisegno>;
  prezzo_unitario_listino: string | null;
  prezzo_totale_listino: string | null;
  opzioni: OpzioneScelta[];
  esito_tecnico: EsitoTecnico;
  alert: Problema[];
  prezzo_consigliato: string | null;
  validata_da: string | null;
  validata_il: string | null;
  nota_validazione: string | null;
  documento_id: string | null;
  stato: StatoConfigurazione;
  in_uso_dal: string | null;
  creato_il: string;
  modificato_il: string;
  uw?: string | null;
}

export interface FiltriConfigurazioni extends Parametri {
  testo?: string;
  prodotto_id?: string;
  stato?: StatoConfigurazione | null;
  limite?: number;
  salta?: number;
}

const BASE = "/api/configuratore";

export const puoConfigurare = (ruolo: Ruolo) => ruolo === "amministratore" || ruolo === "ufficio";

export const elencoCategorie = () => chiamaApi<Categoria[]>(`${BASE}/categorie`);
export const elencoProdotti = () => chiamaApi<Prodotto[]>(`${BASE}/prodotti`);
export const leggiProdotto = (id: string) => chiamaApi<ProdottoDettaglio>(`${BASE}/prodotti/${id}`);
export const elencoListini = () => chiamaApi<Listino[]>(`${BASE}/listini`);

export const anteprima = (dati: DatiConfigurazione) => chiamaApi<Anteprima>(`${BASE}/anteprima`, { corpo: dati });
export const elencoConfigurazioni = (filtri: FiltriConfigurazioni) =>
  chiamaApi<Configurazione[]>(`${BASE}/configurazioni`, { parametri: filtri });
export const leggiConfigurazione = (id: string) => chiamaApi<Configurazione>(`${BASE}/configurazioni/${id}`);
export const creaConfigurazione = (dati: DatiConfigurazione) =>
  chiamaApi<Configurazione>(`${BASE}/configurazioni`, { corpo: dati });
export const modificaConfigurazione = (id: string, dati: DatiConfigurazione) =>
  chiamaApi<Configurazione>(`${BASE}/configurazioni/${id}`, { metodo: "PUT", corpo: dati });
export const nuovaVersione = (id: string) =>
  chiamaApi<Configurazione>(`${BASE}/configurazioni/${id}/nuova-versione`, { metodo: "POST" });
export const validaFuoriStandard = (id: string, nota: string) =>
  chiamaApi<Configurazione>(`${BASE}/configurazioni/${id}/valida`, { corpo: { nota } });

export const ESITI: Record<EsitoTecnico, { nome: string; colore: string }> = {
  da_controllare: { nome: "Da controllare", colore: "gray" },
  ok: { nome: "OK", colore: "green" },
  richiede_revisione: { nome: "Richiede revisione", colore: "orange" },
  fuori_standard: { nome: "Fuori standard", colore: "red" },
  validata_ufficio: { nome: "Validata dall'ufficio", colore: "teal" },
};

export const STATI: Record<StatoConfigurazione, { nome: string; colore: string }> = {
  bozza: { nome: "Bozza", colore: "gray" },
  in_uso: { nome: "In uso", colore: "blue" },
  sostituita: { nome: "Sostituita", colore: "dark" },
  archiviata: { nome: "Archiviata", colore: "dark" },
};

export const GRAVITA: Record<Gravita, { nome: string; colore: string }> = {
  blocca: { nome: "Non ammesso", colore: "red" },
  richiede_revisione: { nome: "Da rivedere", colore: "orange" },
  fuori_standard: { nome: "Fuori standard", colore: "red" },
  avviso: { nome: "Avviso", colore: "yellow" },
};

/** "1041.00" -> 1041 (null resta null). */
export const numero = (v: string | number | null | undefined): number | null =>
  v === null || v === undefined || v === "" ? null : Number(v);

export const PASSI: { passo: Passo | "riepilogo"; nome: string }[] = [
  { passo: "prodotto", nome: "Prodotto" },
  { passo: "misure", nome: "Forma e misure" },
  { passo: "apertura", nome: "Apertura" },
  { passo: "colori", nome: "Colori" },
  { passo: "vetri_accessori", nome: "Vetri e accessori" },
  { passo: "riepilogo", nome: "Riepilogo" },
];

export const APERTURE: { value: AperturaAnta; label: string }[] = [
  { value: "fissa", label: "Fissa" },
  { value: "battente", label: "Battente" },
  { value: "ribalta", label: "Ribalta" },
  { value: "anta_ribalta", label: "Anta-ribalta" },
  { value: "fissa_telaio", label: "Fissa nel telaio" },
  { value: "battente_esterna", label: "A spingere" },
  { value: "ribalta_maniglia_basso", label: "Ribalta, maniglia in basso" },
  { value: "ribalta_maniglia_destra", label: "Ribalta, maniglia a destra" },
  { value: "ribalta_maniglia_sinistra", label: "Ribalta, maniglia a sinistra" },
  { value: "scorrevole", label: "Scorrevole" },
  { value: "alzante_scorrevole", label: "Alzante scorrevole" },
  { value: "traslante", label: "Traslante" },
  { value: "bilico_orizzontale", label: "Bilico orizzontale" },
  { value: "bilico_verticale", label: "Bilico verticale" },
];
