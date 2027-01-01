// Chiamate a /api/preventivi (vedi backend/app/modules/preventivi/schemas.py)
// e lettura dei clienti da /api/anagrafiche (dipendenza ammessa, spec 09 §4.7).
// Gli importi arrivano dal backend come testo decimale (es. "1234.50").
import { chiamaApi, inviaFile, inviaModulo, type Parametri } from "../../core/api";
import type { Ruolo, Utente } from "../../core/tipi";

export type StatoPreventivo = "bozza" | "inviato" | "firmato" | "rifiutato" | "scaduto" | "archiviato";
export type StatoVersione = "bozza" | "inviata" | "firmata" | "rifiutata" | "scaduta" | "superata";
export type TipoRiga = "prodotto_configurato" | "voce_prodotto" | "libera" | "sezione" | "testo" | "sconto";
export type RegimeIva = "ordinaria_22" | "ridotta_10" | "mista_10_22";
export type CanaleInvio = "email" | "whatsapp" | "a_mano";
export type Layout = "privato" | "casa" | "azienda"; // PDF e messaggi (spec 04 §4.4 e §4.12)
export type MetodoFirma = "codice_whatsapp" | "email_cliente" | "pdf_firmato_cliente" | "conferma_ufficio";
export type TipoTesto = "introduzione" | "condizioni" | "pagamento" | "messaggio_invio" | "messaggio_promemoria";

export type TipoInvio = "preventivo" | "promemoria_scadenza" | "sollecito" | "feedback" | "grazie";
export type MotivoRifiuto = "prezzo" | "tempi" | "altro_fornitore" | "lavoro_rimandato" | "altro";

export type Importo = string | number;
export type BasePrezzo = "listino" | "consigliato";

export interface DatiRiga {
  tipo: TipoRiga;
  codice: string | null;
  descrizione: string | null;
  unita_misura: string | null;
  quantita: Importo | null;
  prezzo_listino: Importo | null;
  prezzo_unitario: Importo | null;
  sconto_percentuale: Importo | null;
  regime_iva: RegimeIva | null;
  bene_significativo: boolean;
  valore_bene_significativo: Importo | null;
  configurazione_id: string | null; // prodotto_configurato e sue voci (voce_prodotto)
  // Voci separate e costi (spec 04 §4.2-quater). voce: "SERRAMENTO" o codice dell'opzione. Costi e ore per unità:
  // li ricevono solo Amministratore e Ufficio.
  voce?: string | null;
  costo_materiale?: Importo | null;
  ore_officina?: Importo | null;
  ore_montaggio?: Importo | null;
  costi_stimati?: boolean;
  locale?: string | null; // locale della posizione (Riepilogo, 16/12/2026)
  // Articoli (17/12/2026): riga non stampata nel PDF; importo compreso in un'altra riga. Nel gestionale la riga
  // principale si indica con la sua chiave; salvaRighe la trasforma nella posizione (compresa_in) per il backend.
  nascondi_pdf?: boolean;
  detraibile?: boolean | null; // detrazione fiscale (§4.12), sulla prima riga della posizione; vuota = proposta
  disegno_documento_id?: string | null; // disegno ritagliato dall'allegato (spec 04 §4.8)
  // Listino o consigliato (§4.2-terdecies): li ricevono solo Amministratore e Ufficio. prezzo_consigliato è per unità,
  // con la quota di montaggio; vuoto se la voce è a listino.
  base_prezzo?: BasePrezzo | null;
  prezzo_consigliato?: Importo | null;
  chiave?: string;
  compresa_chiave?: string | null;
}

export interface Riga extends DatiRiga {
  id: string;
  ordine: number;
  configurazione_snapshot: Configurazione | null;
  descrizione_essenziale: string | null; // prodotti del Configuratore: solo le informazioni essenziali
  aliquota_iva: string | null;
  imponibile: string | null;
  compresa_in_id: string | null;
  fatturata_per_pezzo?: string | null; // mq o ml fatturati per un pezzo; vuota se la riga si conta a pezzi
}

// Configurazione del Configuratore, letta tramite /api/preventivi (anche gli Agenti la vedono).
export interface Configurazione {
  id: string;
  codice: string;
  versione: number;
  precedente_id: string | null;
  prodotto_id: string;
  prodotto_nome: string;
  descrizione: string;
  unita_misura: string;
  quantita: string;
  larghezza_mm: number;
  altezza_mm: number;
  altezza_sopraluce_mm: number | null;
  prezzo_unitario_listino: string | null;
  prezzo_totale_listino: string | null;
  esito_tecnico: "da_controllare" | "ok" | "richiede_revisione" | "fuori_standard" | "validata_ufficio";
  stato: "bozza" | "in_uso" | "sostituita" | "archiviata";
  modificato_il: string;
  nascondi_pdf?: boolean; // articolo (spec 03 R.5)
  importo_compreso?: boolean;
}

export interface Invio {
  id: string;
  tipo: TipoInvio;
  canale: CanaleInvio;
  destinatario: string | null;
  stato: "in_coda" | "inviato" | "consegnato" | "letto" | "errore";
  data_ora: string;
  errore: string | null;
}

export interface Firma {
  id: string;
  metodo: MetodoFirma;
  stato: "richiesta" | "firmata" | "rifiutata" | "annullata" | "scaduta";
  richiesta_il: string | null;
  esito_il: string | null;
  firmatario_nome: string | null;
  firmatario_cognome: string | null;
  firmatario_recapito: string | null;
  motivo_rifiuto: string | null;
  documento_id: string | null;
  prova_documento_id: string | null;
}

/** Referente com'era all'invio (spec 04 §4.2-duodecies). */
export interface ReferenteStampato {
  nome: string;
  ruolo: string | null;
  telefono: string | null;
  email: string | null;
}

export interface DatiReferente {
  nome: string | null;
  cognome: string | null;
  ruolo: string | null;
  telefono: string | null;
  email: string | null;
}
export interface ReferentePreventivo extends DatiReferente {
  id: string;
}

export interface Versione {
  id: string;
  preventivo_id: string;
  numero: number;
  stato: StatoVersione;
  data_emissione: string | null;
  valida_fino: string | null;
  cliente_snapshot: { referente?: string | null; referenti?: ReferenteStampato[] } | null; // dati del cliente all'invio
  testo_introduttivo: string | null;
  condizioni: string | null;
  pagamento: string | null;
  sconto_percentuale: string | null;
  mostra_iva: boolean;
  layout: Layout;
  detrazione_percentuale: string | null; // solo layout "casa" (§4.12)
  mostra_uw: boolean; // trasmittanza Uw nel PDF (spec 04 §4.4, 18/12/2026)
  schema_iva_agevolata: boolean;
  quota_manodopera: string;
  totale_imponibile: string;
  totale_iva: string;
  riepilogo_iva: { aliquota: string; imponibile: string; imposta: string }[];
  totale: string;
  documento_id: string | null;
  documento_nome: string | null;
  bloccata_il: string | null;
  da_allineare: boolean; // posizioni cambiate nel Configuratore o in comune con un altro preventivo (§4.2-undecies)
  righe: Riga[];
  invii: Invio[];
  firme: Firma[];
}

export interface Preventivo {
  id: string;
  numero: string;
  soggetto_id: string;
  referente_id: string | null;
  referenti_id: string[]; // in ordine, il primo è referente_id
  indirizzo_id: string | null;
  responsabile_id: string | null;
  oggetto: string | null;
  stato: StatoPreventivo;
  versione_corrente_id: string | null;
  revisione: number | null;
  totale: string | null;
  note_interne: string | null;
  variante_di_id: string | null;
  archiviato_il: string | null; // in archivio (diverso da Eliminato), spec 04 §4.1
  rifiuto_motivo: MotivoRifiuto | null;
  rifiuto_nota: string | null;
  da_richiesta_il: string | null; // bozza creata dal CRM dalle indicazioni del cliente (§4.11)
  creato_il: string;
}

export interface PreventivoDettaglio extends Preventivo {
  versioni: { id: string; numero: number; stato: StatoVersione; totale: string; bloccata_il: string | null }[];
  varianti: string[];
  versione_corrente: Versione | null;
}

export interface TestoModello {
  id: string;
  nome: string;
  tipo: TipoTesto;
  testo: string;
  predefinito: boolean;
  stato?: string;
}

export interface Destinatario {
  canale: CanaleInvio;
  destinatario: string | null;
  recapito_id: string | null;
}

export interface FiltriPreventivi extends Parametri {
  testo?: string;
  stato?: StatoPreventivo | null;
  archiviati?: boolean; // true: solo quelli in archivio
  soggetto_id?: string | null;
  limite?: number;
  salta?: number;
}

// Dalle Anagrafiche: solo lettura.
export interface Cliente {
  id: string;
  denominazione: string;
  referenti: { id: string; nome: string | null; cognome: string | null }[];
  indirizzi: { id: string; tipo: string; via: string | null; cap: string | null; comune: string | null; provincia: string | null }[];
  recapiti: { id: string; tipo: "telefono" | "cellulare" | "email"; valore: string; referente_id: string | null; whatsapp: boolean; principale: boolean }[];
}
export interface ClienteBreve {
  id: string;
  denominazione: string;
}

// Permessi (spec 04 §4.7): Amministratore, Ufficio e Agente lavorano sui preventivi; i testi modello solo Amministratore e Ufficio.
export const puoLavorare = (r: Ruolo) => r === "amministratore" || r === "ufficio" || r === "agente";
export const puoGestireTesti = (r: Ruolo) => r === "amministratore" || r === "ufficio";

const B = "/api/preventivi";

/** Bozza creata dal CRM dalle indicazioni del cliente e non ancora inviata (spec 04 §4.11). */
export const daControllare = (p: Preventivo) => !!p.da_richiesta_il && p.stato === "bozza" && p.revisione === 1;

export const elencoPreventivi = (f: FiltriPreventivi) => chiamaApi<Preventivo[]>(B, { parametri: f });
export const leggiPreventivo = (id: string) => chiamaApi<PreventivoDettaglio>(`${B}/${id}`);
export const creaPreventivo = (d: { numero?: string | null; soggetto_id: string; referenti_id: string[]; indirizzo_id: string | null; oggetto: string | null; note_interne: string | null }) =>
  chiamaApi<PreventivoDettaglio>(B, { corpo: d });
export const modificaPreventivo = (id: string, d: { numero?: string | null; soggetto_id?: string; referenti_id?: string[]; indirizzo_id?: string | null; oggetto?: string | null; note_interne?: string | null }) =>
  chiamaApi<PreventivoDettaglio>(`${B}/${id}`, { metodo: "PATCH", corpo: d });
export const referentiCliente = (id: string) => chiamaApi<ReferentePreventivo[]>(`${B}/${id}/referenti`);
export const salvaReferente = (id: string, d: DatiReferente, referenteId: string | null) =>
  referenteId
    ? chiamaApi<ReferentePreventivo>(`${B}/${id}/referenti/${referenteId}`, { metodo: "PUT", corpo: d })
    : chiamaApi<ReferentePreventivo>(`${B}/${id}/referenti`, { corpo: d });
export const archiviaPreventivo = (id: string) => chiamaApi<PreventivoDettaglio>(`${B}/${id}/archivia`, { metodo: "POST" });
export const mettiInArchivio = (id: string) => chiamaApi<PreventivoDettaglio>(`${B}/${id}/metti-in-archivio`, { metodo: "POST" });
export const ripristinaPreventivo = (id: string) => chiamaApi<PreventivoDettaglio>(`${B}/${id}/ripristina`, { metodo: "POST" });
export const nuovaVersione = (id: string) => chiamaApi<PreventivoDettaglio>(`${B}/${id}/nuova-versione`, { metodo: "POST" });
export const nuovaVariante = (id: string) => chiamaApi<PreventivoDettaglio>(`${B}/${id}/variante`, { metodo: "POST" });

export const leggiVersione = (id: string) => chiamaApi<Versione>(`${B}/versioni/${id}`);
export const modificaVersione = (
  id: string,
  d: { testo_introduttivo?: string | null; condizioni?: string | null; pagamento?: string | null; sconto_percentuale?: Importo | null; valida_fino?: string | null; mostra_iva?: boolean; mostra_uw?: boolean; layout?: Layout; detrazione_percentuale?: number | null; schema_iva_agevolata?: boolean; quota_manodopera?: Importo },
) => chiamaApi<Versione>(`${B}/versioni/${id}`, { metodo: "PATCH", corpo: d });
// Avvisi sul PDF per il cliente, schede tecniche allegate e prime righe delle posizioni detraibili (§4.12).
export interface ControlloPdf {
  avvisi: string[];
  schede: string[];
  detraibili: string[];
}
export const controlloPdf = (id: string) => chiamaApi<ControlloPdf>(`${B}/versioni/${id}/controllo-pdf`);
export const salvaRighe = (id: string, righe: DatiRiga[]) => {
  const posizioni = new Map<string, number>();
  righe.forEach((r, i) => r.chiave && posizioni.set(r.chiave, i + 1));
  const corpo = righe.map(({ chiave: _c, compresa_chiave, ...r }) => ({
    ...r,
    nascondi_pdf: r.nascondi_pdf ?? false,
    compresa_in: compresa_chiave ? (posizioni.get(compresa_chiave) ?? null) : null,
  }));
  return chiamaApi<Versione>(`${B}/versioni/${id}/righe`, { metodo: "PUT", corpo });
};
// ---------- Ore di cantiere (spec 04 §4.2-decies): solo Amministratore e Ufficio ----------

export interface GruppoOreCantiere {
  gruppo: string;
  nome: string;
  pezzi: string | null; // vuoto per "Altro lavoro"
  operatori: number;
  ore: string; // per ciascun operatore
  ore_lavoro: string;
  operatori_stima: number;
  ore_stima: string;
  stimata: boolean; // tempi non scritti nel foglio di Mattia
  corretto: boolean;
}
export interface OreCantiere {
  gruppi: GruppoOreCantiere[];
  ore_totali: string;
  importo_consigliato: string;
}
export const leggiOreCantiere = (id: string) => chiamaApi<OreCantiere>(`${B}/versioni/${id}/ore-cantiere`);
// operatori e ore vuoti: si torna alla stima.
export const correggiOreCantiere = (id: string, d: { gruppo: string; operatori: number | null; ore: number | null }) =>
  chiamaApi<OreCantiere>(`${B}/versioni/${id}/ore-cantiere`, { metodo: "PUT", corpo: d });

// Aprendo una bozza (§4.2-undecies): posizioni aggiornate dal Configuratore, configurazioni proprie, avvisi.
export interface EsitoAllineamento {
  versione: Versione;
  aggiornate: number[];
  copiate: number[];
  avvisi: string[];
}
export const allineaVersione = (id: string) => chiamaApi<EsitoAllineamento>(`${B}/versioni/${id}/allinea`, { metodo: "POST" });

// Voce Trasporto tolta dai preventivi (29/12/2026): nelle bozze di prima si toglie all'apertura.
export const haTrasporto = (v: Versione) => v.righe.some((r) => (r.voce ?? "").split(":")[0] === "TOM_TRASPORTO");
export const togliTrasporto = (id: string) => chiamaApi<Versione>(`${B}/versioni/${id}/togli-trasporto`, { metodo: "POST" });

export const anteprimaPdf = (id: string) => `${B}/versioni/${id}/anteprima-pdf`;
// Listino o consigliato come prezzo per il cliente (§4.2-terdecies): solo Amministratore e Ufficio.
export interface PrezziVersione {
  base: BasePrezzo | null; // vuota = posizioni miste
  imponibile_listino: string | null;
  imponibile_consigliato: string | null;
  imponibile_aggiornato: string | null; // con i consigliati di oggi, se è diverso da quello salvato
  posizioni: {
    configurazione_id: string;
    base: BasePrezzo;
    ha_consigliato: boolean;
    senza_consigliato: number;
    a_mano: number;
    montaggio: string;
  }[];
  sconto_sotto_i_costi: boolean;
}

export const leggiPrezzi = (id: string) => chiamaApi<PrezziVersione>(`${B}/versioni/${id}/prezzi`);

export const scegliPrezzi = (id: string, d: { base: BasePrezzo; configurazione_id?: string }) =>
  chiamaApi<Versione>(`${B}/versioni/${id}/prezzi`, { metodo: "PUT", corpo: d });

/** Prezzo diverso dal listino, o dal consigliato se la posizione lo usa: lo ha scritto l'ufficio. */
export const prezzoAMano = (r: DatiRiga) => {
  const base = r.prezzo_consigliato ?? r.prezzo_listino;
  return base !== null && r.prezzo_unitario !== null && Number(r.prezzo_unitario) !== Number(base);
};

// Listino e consigliati con composizione e fonte: solo Amministratore e Ufficio (come vedeCosti).
export const stampaInterna = (id: string) => `${B}/versioni/${id}/stampa-interna`;
export const inviaVersione = (id: string, d: { destinatari: Destinatario[]; messaggio: string | null; data_emissione: string | null }) =>
  chiamaApi<Versione>(`${B}/versioni/${id}/invia`, { corpo: d });
export const registraAccettazione = (
  id: string,
  campi: { metodo: MetodoFirma; firmatario_nome: string | null; firmatario_cognome: string | null; firmatario_recapito: string | null; contatto_id: string | null; conferma_fuori_validita: boolean },
  file: File | null,
) => inviaModulo<Versione>(`${B}/versioni/${id}/accettazione`, campi, file);

// "Trasforma in commessa" (28/12/2026): conferma dell'ufficio senza firma né file. Solo Amministratore e Ufficio.
export const trasformaInCommessa = (id: string, conferma_fuori_validita: boolean) =>
  chiamaApi<Versione>(`${B}/versioni/${id}/trasforma-in-commessa`, { corpo: { conferma_fuori_validita } });

// ---------- Messaggi da inviare e rifiuto (spec 04 §4.10) ----------

export interface MessaggioPronto {
  versione_id: string;
  preventivo_id: string;
  numero: string;
  soggetto_id: string;
  cliente: string;
  tipo: TipoInvio;
  canale: CanaleInvio | null;
  destinatario: string | null;
  oggetto: string;
  testo: string;
}
export const messaggiDaInviare = () => chiamaApi<MessaggioPronto[]>(`${B}/da-inviare`);
export const registraMessaggio = (versione_id: string, d: { tipo: TipoInvio; inviato: boolean; testo?: string }) =>
  chiamaApi<void>(`${B}/da-inviare/${versione_id}`, { corpo: d });

export interface MessaggiPreventivo {
  visibile: boolean;
  pronto: MessaggioPronto | null;
  motivo: string | null;
  prossimo: TipoInvio | null;
  prossimo_il: string | null;
  fermati_il: string | null;
}
export const leggiMessaggi = (id: string) => chiamaApi<MessaggiPreventivo>(`${B}/${id}/messaggi`);
export const fermaMessaggi = (id: string, fermi: boolean) =>
  chiamaApi<MessaggiPreventivo>(`${B}/${id}/messaggi`, { metodo: "PUT", corpo: { fermi } });
export const segnaRifiutato = (id: string, d: { motivo: MotivoRifiuto; nota: string | null }) =>
  chiamaApi<PreventivoDettaglio>(`${B}/${id}/rifiutato`, { corpo: d });

export const elencoConfigurazioni = (testo: string) =>
  chiamaApi<Configurazione[]>(`${B}/configurazioni`, { parametri: { testo: testo || undefined, limite: 50 } });
export const leggiConfigurazione = (id: string) => chiamaApi<Configurazione>(`${B}/configurazioni/${id}`);
export const leggiDisegno = (id: string) =>
  chiamaApi<{ configurazione_id: string; interno: string; esterno: string }>(`${B}/configurazioni/${id}/disegno`);
export interface NuoveMisure {
  larghezza_mm: number;
  altezza_mm: number;
  altezza_sopraluce_mm: number | null;
}
// "Modifica misure" (solo Ufficio e Amministratore): restituisce la configurazione aggiornata o la sua nuova versione.
export const modificaMisure = (id: string, d: NuoveMisure) =>
  chiamaApi<Configurazione>(`${B}/configurazioni/${id}/misure`, { metodo: "POST", corpo: d });
export const duplicaConfigurazione = (id: string) => chiamaApi<Configurazione>(`${B}/configurazioni/${id}/duplica`, { metodo: "POST" });

// Percorso guidato del Configuratore (spec 03, Allegato C.2): al salvataggio torna qui con ?configurazione=<id>.
export const ritornoDa = (preventivoId: string, versioneId: string) =>
  encodeURIComponent(`/preventivi/${preventivoId}?versione=${versioneId}`);
export const configuraNuovo = (preventivoId: string, versioneId: string) =>
  `/configuratore/nuova?ritorno=${ritornoDa(preventivoId, versioneId)}`;
export const apriNelConfiguratore = (cfgId: string, preventivoId: string, versioneId: string) =>
  `/configuratore/configurazioni/${cfgId}?ritorno=${ritornoDa(preventivoId, versioneId)}`;
// Le schermate del Configuratore sono solo per Ufficio e Amministratore (spec 03).
export const puoConfigurare = (r: Ruolo) => r === "amministratore" || r === "ufficio";
// Costo materiale e ore delle righe: solo Amministratore e Ufficio (scelta di Mattia, 10/12/2026).
export const vedeCosti = (r: Ruolo) => r === "amministratore" || r === "ufficio";
// Righe di un prodotto da aggiungere: serramento e voci separate, con prezzi scorporati e stime.
export const vociConfigurazione = (id: string) => chiamaApi<DatiRiga[]>(`${B}/configurazioni/${id}/voci`);

export const testiModello = (tipo?: TipoTesto) => chiamaApi<TestoModello[]>(`${B}/testi-modello`, { parametri: { tipo } });
export const creaTesto = (d: { nome: string; tipo: TipoTesto; testo: string; predefinito: boolean }) =>
  chiamaApi<TestoModello>(`${B}/testi-modello`, { corpo: d });
export const modificaTesto = (id: string, d: { nome?: string; testo?: string; predefinito?: boolean }) =>
  chiamaApi<TestoModello>(`${B}/testi-modello/${id}`, { metodo: "PATCH", corpo: d });
export const archiviaTesto = (id: string) => chiamaApi<TestoModello>(`${B}/testi-modello/${id}/archivia`, { metodo: "POST" });

const A = "/api/anagrafiche";
export const leggiCliente = (id: string) => chiamaApi<Cliente>(`${A}/soggetti/${id}`);
export const cercaClienti = (testo: string) => chiamaApi<ClienteBreve[]>(`${A}/soggetti`, { parametri: { testo, limite: 20 } });
export const timelineCliente = (id: string) =>
  chiamaApi<{ id: string; canale: string; data_ora: string; oggetto: string | null; testo: string | null; direzione: string | null }[]>(`${A}/soggetti/${id}/timeline`, {
    parametri: { limite: 50, piu_recenti_prima: true },
  });

export const elencoUtenti = () => chiamaApi<Utente[]>("/api/core/utenti");

// ---------- Preventivo da allegati (spec 04 §4.8, 17/12/2026): solo Amministratore e Ufficio ----------

export const ESTENSIONI_ALLEGATI = ".pdf,.jpg,.jpeg,.png,.webp,.xlsx,.csv,.txt";
export const SICUREZZA_MINIMA = 80;

export interface AllegatoCaricato {
  documento_id: string;
  nome: string;
  tipo_mime: string;
  dimensione: number;
}

export interface RiquadroDisegno {
  allegato: number;
  pagina: number;
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

export interface VarianteProposta {
  opzione: string;
  opzione_nome: string | null;
  valore: string | null;
  valore_nome: string | null;
  testo: string | null;
  di_base?: boolean; // non chiesta dal cliente: scelta di base dell'articolo, mostrata come ipotesi
}

export interface PosizioneProposta {
  descrizione_allegato: string | null;
  articolo_id: string | null;
  articolo_codice: string | null;
  articolo_nome: string | null;
  unita_misura: string | null;
  larghezza_mm: number | null;
  altezza_mm: number | null;
  quantita: Importo;
  locale: string | null;
  varianti: VarianteProposta[];
  sicurezza: number;
  ipotesi: string[]; // cosa ha supposto l'IA e cosa non ha trovato nel listino
  scelte_di_base: boolean; // vero dopo aver messo le scelte già spuntate (serratura…): se si tolgono non tornano
  disegno: RiquadroDisegno | null;
  prezzo_unitario: Importo | null;
  prezzo_totale: Importo | null;
  problemi: string[];
  avvisi: string[];
  da_scegliere: string[]; // opzioni obbligatorie senza scelta di base (es. profilo della persiana)
}

export interface PropostaAllegati {
  posizioni: PosizioneProposta[];
  domande: string[];
  note: string | null;
  costo_ia: string | null; // dollari USA, stima del costo della lettura (decimale come testo)
}

export interface ArticoloBreve {
  id: string;
  codice: string;
  nome: string;
  unita_misura: string;
  categoria_nome: string | null;
}

export const caricaAllegato = async (versioneId: string, file: File) =>
  (await inviaModulo<AllegatoCaricato[]>(`${B}/versioni/${versioneId}/allegati`, {}, file))[0];
export const propostaDaAllegati = (
  versioneId: string,
  d: { documenti: string[]; risposte: { domanda: string; risposta: string }[]; note: string | null },
) => chiamaApi<PropostaAllegati>(`${B}/versioni/${versioneId}/allegati/proposta`, { corpo: d });
export const prezzaPosizione = (p: PosizioneProposta) => chiamaApi<PosizioneProposta>(`${B}/allegati/prezzo`, { corpo: p });
export const articoliPerAllegati = () => chiamaApi<ArticoloBreve[]>(`${B}/allegati/articoli`);
export const inserisciDaAllegati = (versioneId: string, d: { documenti: string[]; posizioni: PosizioneProposta[] }) =>
  chiamaApi<Versione>(`${B}/versioni/${versioneId}/allegati/inserisci`, { corpo: d });
export const leggiDisegnoAllegato = (documentoId: string) =>
  chiamaApi<{ documento_id: string; immagine: string }>(`${B}/disegni/${documentoId}`);

// ---------- Varianti degli articoli e modifica in blocco (spec 04 §4.2-septies, 22/12/2026) ----------

// Dal Configuratore, in sola lettura (dipendenza ammessa, spec 09 §4.7).
export interface OpzioneArticolo {
  codice: string;
  nome: string;
  tipo: "scelta_singola" | "scelta_multipla" | "numero" | "testo";
  obbligatoria: boolean;
  visibile: boolean;
  valori: { codice: string; nome: string; maggiorazione: string | null }[];
}
export interface ArticoloConOpzioni {
  id: string;
  nome: string;
  opzioni: OpzioneArticolo[];
}
export const leggiArticolo = (id: string) => chiamaApi<ArticoloConOpzioni>(`/api/configuratore/prodotti/${id}`);

export interface RichiestaBlocco {
  configurazioni: string[];
  articolo_id: string | null;
  varianti: { opzione: string; nome: string; valori: string[] }[];
}
export interface PosizioneBlocco {
  configurazione_id: string;
  codice: string;
  articolo: string;
  articolo_nuovo: string;
  importo: string;
  importo_nuovo: string | null;
  cambia: boolean;
  problemi: string[];
  avvisi: string[];
}
export const anteprimaBlocco = (versioneId: string, d: RichiestaBlocco) =>
  chiamaApi<{ posizioni: PosizioneBlocco[] }>(`${B}/versioni/${versioneId}/blocco/anteprima`, { corpo: d });
export const modificaInBlocco = (versioneId: string, d: RichiestaBlocco) =>
  chiamaApi<Versione>(`${B}/versioni/${versioneId}/blocco`, { corpo: d });

// ---------- Foto e video interni (spec 04 §4.2-nonies): solo Amministratore e Ufficio, mai al cliente ----------

export interface Foto {
  documento_id: string;
  nome: string;
  video: boolean;
  creato_il: string;
  spuntata: boolean;
  provenienza: string | null;
}
export interface FotoDelPreventivo {
  unico: boolean; // il cliente ha solo questo preventivo: valgono tutte
  foto: Foto[];
}
export const vedeFoto = (r: Ruolo) => r === "amministratore" || r === "ufficio";
export const fotoPreventivo = (id: string) => chiamaApi<FotoDelPreventivo>(`${B}/${id}/foto`);
export const caricaFoto = (id: string, file: File) => inviaFile<FotoDelPreventivo>(`${B}/${id}/foto`, file);
export const spuntaFoto = (id: string, documentoId: string, spuntata: boolean) =>
  chiamaApi<FotoDelPreventivo>(`${B}/${id}/foto/${documentoId}`, { metodo: "PUT", corpo: { spuntata } });
export const miniaturaFoto = (id: string, documentoId: string) => `${B}/${id}/foto/${documentoId}/miniatura`;
