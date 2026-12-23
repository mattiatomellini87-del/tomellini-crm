// Sezione Articoli del Configuratore (spec 03, Allegato R): chiamate a /api/configuratore/articoli.
// L'Ufficio vede, solo l'Amministratore modifica. Gli importi arrivano come testo decimale.
import { chiamaApi, type Parametri } from "../../core/api";
import type { ComposizioneConsigliato, Opzione, Prodotto, TipoFonte } from "./api";

export interface Articolo extends Prodotto {
  stato: "attivo" | "archiviato";
  categoria_nome: string | null;
  descrizione_interna: string | null;
  nascondi_pdf: boolean;
  importo_compreso: boolean;
}

export interface PrezzoArticolo extends ComposizioneConsigliato {
  id: string;
  listino_id: string;
  listino_codice: string;
  valore_id: string | null;
  opzione_nome: string | null;
  valore_nome: string | null;
  tipo: string;
  importo: string;
  importo_consigliato: string | null;
  fonte_consigliato: string | null;
  minimo_mq: string | null;
  minimo_ml: string | null;
  minimo_quantita: string | null;
  larghezza_fino_mm: number | null;
  altezza_fino_mm: number | null;
  larghezza_da_mm: number | null;
  formula_quantita: string | null;
  valido_dal: string | null;
}

export interface ArticoloDettaglio extends Articolo {
  listino_id: string | null;
  listino_codice: string | null;
  prezzi: PrezzoArticolo[];
  opzioni: Opzione[];
}

export interface DatiArticolo {
  categoria_id: string;
  nome: string;
  descrizione: string | null;
  descrizione_interna: string | null;
  unita_misura: string;
  larghezza_min_mm: number | null;
  larghezza_max_mm: number | null;
  altezza_min_mm: number | null;
  altezza_max_mm: number | null;
  nascondi_pdf: boolean;
  importo_compreso: boolean;
}

export interface NuovoArticolo extends DatiArticolo {
  codice: string;
  tipo_calcolo: string;
  importo: string;
  minimo: string | null;
}

/** Provenienza e ore di un prezzo consigliato nuovo (Allegato P.13); null = come nel prezzo di oggi. */
export interface FonteNuovoPrezzo {
  tipo_fonte: TipoFonte | null;
  fonte_breve: string | null;
  ore_officina: string | null;
  ore_montaggio: string | null;
}

export interface NuovoPrezzo extends FonteNuovoPrezzo {
  valore_id: string | null;
  tipo: string;
  importo: string;
  minimo: string | null;
  importo_consigliato: string | null;
  fonte_consigliato: string | null;
  valido_dal: string | null;
  larghezza_fino_mm: number | null;
  altezza_fino_mm: number | null;
  larghezza_da_mm: number | null;
}

export interface FiltriArticoli extends Parametri {
  categoria_id?: string | null;
  testo?: string;
  stato?: "attivo" | "archiviato" | null;
}

/** Unità di misura di vendita. "mm" è solo l'unità mostrata, non un tipo di calcolo (Mattia, 16/12/2026). */
export const UNITA: { value: string; label: string }[] = [
  { value: "pz", label: "Pezzi" },
  { value: "mq", label: "Metri quadri" },
  { value: "ml", label: "Metri lineari" },
  { value: "mm", label: "Millimetri" },
  { value: "corpo", label: "A corpo" },
  { value: "ore", label: "Ore" },
];

/** Tipi di calcolo che si scelgono nella scheda. */
export const TIPI_CALCOLO: { value: string; label: string }[] = [
  { value: "pezzo", label: "A pezzo" },
  { value: "mq", label: "Metro quadro (larghezza × altezza)" },
  { value: "ml_larghezza", label: "Metro lineare (larghezza)" },
  { value: "corpo", label: "A corpo" },
  { value: "ore", label: "Ore" },
];

/** Tipi che vengono dai listini caricati: si cambia solo l'importo. */
const ALTRI_TIPI: Record<string, string> = {
  tabella: "Tabella larghezza × altezza",
  formula: "Quantità da formula",
  ml: "Metro lineare (perimetro)",
  maggiorazione_importo: "€ ad anta",
  maggiorazione_percentuale: "Percentuale",
};

export const nomeTipo = (tipo: string) => TIPI_CALCOLO.find((t) => t.value === tipo)?.label ?? ALTRI_TIPI[tipo] ?? tipo;
export const tipoSemplice = (tipo: string) => TIPI_CALCOLO.some((t) => t.value === tipo);
export const nomeUnita = (u: string) => UNITA.find((x) => x.value === u)?.label ?? u;

const BASE = "/api/configuratore/articoli";

export const elencoArticoli = (filtri: FiltriArticoli) => chiamaApi<Articolo[]>(BASE, { parametri: filtri });
export const leggiArticolo = (id: string) => chiamaApi<ArticoloDettaglio>(`${BASE}/${id}`);
export const creaArticolo = (dati: NuovoArticolo) => chiamaApi<ArticoloDettaglio>(BASE, { metodo: "POST", corpo: dati });
export const modificaArticolo = (id: string, dati: DatiArticolo) =>
  chiamaApi<ArticoloDettaglio>(`${BASE}/${id}`, { metodo: "PUT", corpo: dati });
export const duplicaArticolo = (id: string, codice: string, nome: string | null) =>
  chiamaApi<ArticoloDettaglio>(`${BASE}/${id}/duplica`, { metodo: "POST", corpo: { codice, nome } });
export const archiviaArticolo = (id: string) => chiamaApi<ArticoloDettaglio>(`${BASE}/${id}/archivia`, { metodo: "POST" });
export const ripristinaArticolo = (id: string) => chiamaApi<ArticoloDettaglio>(`${BASE}/${id}/ripristina`, { metodo: "POST" });
export const nuovoPrezzo = (id: string, dati: NuovoPrezzo) =>
  chiamaApi<ArticoloDettaglio>(`${BASE}/${id}/prezzi`, { metodo: "POST", corpo: dati });

// ---------- Varianti dei serramenti nell'elenco Articoli (Allegato AC) ----------

/** Gruppo che nel listino esiste solo come variante dei serramenti (profili, tinte). */
export interface GruppoVarianti {
  codice: string;
  nome: string;
  varianti: number;
}

/** Variante con il prezzo in vigore negli articoli che la usano: min e max diversi se i prezzi non sono uguali. */
export interface VarianteListino {
  gruppo_codice: string;
  gruppo_nome: string;
  codice: string;
  nome: string;
  descrizione: string | null;
  articoli: number;
  tipo: string | null;
  importo_min: string | null;
  importo_max: string | null;
  stato: "attivo" | "archiviato";
}

export interface UsoVariante extends ComposizioneConsigliato {
  articolo_id: string;
  articolo_codice: string;
  articolo_nome: string;
  stato: "attivo" | "archiviato";
  tipo: string | null;
  importo: string | null;
  minimo: string | null;
  importo_consigliato: string | null;
  fonte_consigliato: string | null;
  valido_dal: string | null;
}

/** Nodo del profilo per la Uw: Uf in W/m²K e larghezza in mm (Allegato AA). */
export interface NodoProfilo {
  uf: number;
  mm: number;
}

export interface TrasmittanzaProfilo {
  telaio: NodoProfilo;
  centrale?: NodoProfilo;
  fisso?: NodoProfilo;
  traverso?: NodoProfilo;
  psi_doppio?: number;
  psi_triplo?: number;
  fonte?: string;
}

export interface VarianteDettaglio extends VarianteListino {
  usi: UsoVariante[];
  trasmittanza: TrasmittanzaProfilo | null;
  colore_hex: string | null;
}

/** Campi che l'Amministratore cambia in tutti gli articoli (AC.5); il codice non cambia. */
export interface DatiVariante {
  nome: string;
  descrizione: string | null;
  trasmittanza: TrasmittanzaProfilo | null;
  colore_hex: string | null;
}

export interface NuovaVariante extends DatiVariante {
  codice: string;
  tipo: string;
  importo: string;
  minimo: string | null;
  articoli: string[] | null;
}

export interface ArticoloDelGruppo {
  id: string;
  codice: string;
  nome: string;
}

const VARIANTI = "/api/configuratore/varianti";
const percorsoVariante = (gruppo: string, codice: string) => `${VARIANTI}/${encodeURIComponent(gruppo)}/${encodeURIComponent(codice)}`;

export const elencoGruppiVarianti = () => chiamaApi<GruppoVarianti[]>(`${VARIANTI}/gruppi`);
export const elencoVarianti = (gruppo?: string, testo?: string, stato?: "attivo" | "archiviato") =>
  chiamaApi<VarianteListino[]>(VARIANTI, { parametri: { gruppo, testo, stato } });
export const articoliDelGruppo = (gruppo: string) =>
  chiamaApi<ArticoloDelGruppo[]>(`${VARIANTI}/gruppi/${encodeURIComponent(gruppo)}/articoli`);
export const creaVariante = (gruppo: string, dati: NuovaVariante) =>
  chiamaApi<VarianteDettaglio>(`${VARIANTI}/${encodeURIComponent(gruppo)}`, { metodo: "POST", corpo: dati });
export const modificaVariante = (gruppo: string, codice: string, dati: DatiVariante) =>
  chiamaApi<VarianteDettaglio>(percorsoVariante(gruppo, codice), { metodo: "PUT", corpo: dati });
export const archiviaVariante = (gruppo: string, codice: string) =>
  chiamaApi<VarianteDettaglio>(`${percorsoVariante(gruppo, codice)}/archivia`, { metodo: "POST" });
export const ripristinaVariante = (gruppo: string, codice: string) =>
  chiamaApi<VarianteDettaglio>(`${percorsoVariante(gruppo, codice)}/ripristina`, { metodo: "POST" });
export const leggiVariante = (gruppo: string, codice: string) => chiamaApi<VarianteDettaglio>(percorsoVariante(gruppo, codice));
/** Prezzo nuovo in tutti gli articoli che usano la variante; tipo null = ognuno tiene il suo. */
export const nuovoPrezzoVariante = (
  gruppo: string,
  codice: string,
  dati: {
    tipo: string | null;
    importo: string;
    valido_dal: string | null;
    minimo: string | null;
    importo_consigliato: string | null;
    fonte_consigliato: string | null;
  } & FonteNuovoPrezzo,
) =>
  chiamaApi<VarianteDettaglio>(`${percorsoVariante(gruppo, codice)}/prezzi`, { metodo: "POST", corpo: dati });
