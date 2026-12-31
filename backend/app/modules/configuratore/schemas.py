"""Oggetti pubblici del modulo Configuratore (PUBBLICO): usati dalle API e dagli altri moduli.

Misure in millimetri, importi in euro al netto dell'IVA. Specifica: docs/specifiche/03-configuratore.md.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field

from app.core.schemas import DocumentoInfo


class TipoOpzione(StrEnum):
    SCELTA_SINGOLA = "scelta_singola"
    SCELTA_MULTIPLA = "scelta_multipla"
    NUMERO = "numero"
    TESTO = "testo"


class Gravita(StrEnum):
    BLOCCA = "blocca"
    RICHIEDE_REVISIONE = "richiede_revisione"
    FUORI_STANDARD = "fuori_standard"
    AVVISO = "avviso"


class EsitoTecnico(StrEnum):
    DA_CONTROLLARE = "da_controllare"
    OK = "ok"
    RICHIEDE_REVISIONE = "richiede_revisione"
    FUORI_STANDARD = "fuori_standard"
    VALIDATA_UFFICIO = "validata_ufficio"


class StatoConfigurazione(StrEnum):
    BOZZA = "bozza"
    IN_USO = "in_uso"
    SOSTITUITA = "sostituita"
    ARCHIVIATA = "archiviata"


class PassoPercorso(StrEnum):
    """Passaggi del percorso guidato (specifica 03, Allegato C)."""

    PRODOTTO = "prodotto"
    MISURE = "misure"
    APERTURA = "apertura"
    COLORI = "colori"
    VETRI_ACCESSORI = "vetri_accessori"


class AperturaAnta(StrEnum):
    FISSA = "fissa"  # fisso nell'anta
    BATTENTE = "battente"  # per le porte: a tirare (si apre verso l'interno)
    RIBALTA = "ribalta"  # vasistas con maniglia in alto
    ANTA_RIBALTA = "anta_ribalta"
    # Allegato Q (16/12/2026).
    FISSA_TELAIO = "fissa_telaio"  # vetro fisso direttamente nel telaio
    BATTENTE_ESTERNA = "battente_esterna"  # porta a spingere (si apre verso l'esterno)
    RIBALTA_MANIGLIA_BASSO = "ribalta_maniglia_basso"
    RIBALTA_MANIGLIA_DESTRA = "ribalta_maniglia_destra"
    RIBALTA_MANIGLIA_SINISTRA = "ribalta_maniglia_sinistra"
    SCORREVOLE = "scorrevole"  # scorrevole parallelo
    ALZANTE_SCORREVOLE = "alzante_scorrevole"
    TRASLANTE = "traslante"  # scorrevole a ribalta
    BILICO_ORIZZONTALE = "bilico_orizzontale"
    BILICO_VERTICALE = "bilico_verticale"
    # Allegato T (17/12/2026), porte.
    LIBRO = "libro"  # porta a libro o a soffietto: lato = verso cui si piega
    ROTOTRASLANTE = "rototraslante"  # lato = lato verso cui trasla


# Aperture che non hanno parti apribili (Allegato Q).
APERTURE_FISSE = frozenset({AperturaAnta.FISSA, AperturaAnta.FISSA_TELAIO})
# Aperture con il lato: cerniere per battenti e porte, verso di scorrimento per le scorrevoli (Allegato Q).
APERTURE_CON_LATO = frozenset({
    AperturaAnta.BATTENTE, AperturaAnta.ANTA_RIBALTA, AperturaAnta.BATTENTE_ESTERNA,
    AperturaAnta.SCORREVOLE, AperturaAnta.ALZANTE_SCORREVOLE, AperturaAnta.TRASLANTE,
    AperturaAnta.LIBRO, AperturaAnta.ROTOTRASLANTE,
})
APERTURE_SCORREVOLI = frozenset({AperturaAnta.SCORREVOLE, AperturaAnta.ALZANTE_SCORREVOLE, AperturaAnta.TRASLANTE})


class LatoCerniere(StrEnum):
    """Lato delle cerniere visto dall'interno."""

    SINISTRA = "sinistra"
    DESTRA = "destra"


class OrigineDistinta(StrEnum):
    DISTINTA = "distinta"
    STIMA_IA = "stima_ia"


# ---------- Catalogo ----------


class CategoriaInfo(BaseModel):
    id: uuid.UUID
    padre_id: uuid.UUID | None
    codice: str
    nome: str
    ordine: int


class ValoreInfo(BaseModel):
    id: uuid.UUID
    codice: str
    nome: str
    documento_id: uuid.UUID | None = None
    colore_hex: str | None = None
    descrizione: str | None = None
    # Maggiorazione del listino in vigore in parole, es. "+35 € a pezzo" (Mattia, 12/12/2026). Vuota se non costa.
    maggiorazione: str | None = None


class OpzioneInfo(BaseModel):
    id: uuid.UUID
    codice: str
    nome: str
    tipo: TipoOpzione
    obbligatoria: bool
    predefinito_id: uuid.UUID | None
    valori: list[ValoreInfo] = []
    passo: PassoPercorso = PassoPercorso.VETRI_ACCESSORI
    aiuto: str | None = None
    # Falso per le opzioni ricavate dalle ante (TIPOLOGIA, APERTURA): non si chiedono.
    visibile: bool = True
    # Allegato V: valori già scelti nelle configurazioni nuove, che si possono togliere (serratura nelle porte).
    valori_proposti: list[str] = []


class PortaInfo(BaseModel):
    """Porta letta dal nome della voce (Allegato T, T.2): numero di ante e tipo non si scelgono."""

    ante: int
    tipo: str  # battente, scorrevole_scomparsa, scorrevole_ridosso, libro, soffietto, rototraslante
    lavorata: bool = False
    vetro: bool = False
    oblo: bool = False
    blindata: bool = False
    sigla: str | None = None


class InferriataInfo(BaseModel):
    apribile: bool
    snodo: bool = False


class ZanzarieraInfo(BaseModel):
    tipo: str  # "verticale", "orizzontale" o "fissa" (Allegato Y)
    motorizzata: bool = False


class PersianaInfo(BaseModel):
    """Persiana venduta da sola (Allegato AB), letta dal nome della voce come nel serramento (Allegato W)."""
    principale: int  # ante dal lato principale (quello scelto con "Lato persiana")
    altro: int
    tipo: str  # "ANTONE", "LAMELLE_FISSE", "LAMELLE_ORIENTABILI"
    interna: bool = False
    libro: bool = False
    con_lato: bool = False  # ante diverse sui due lati: si sceglie il lato persiana


class TapparellaInfo(BaseModel):
    tipo: str  # "pvc", "alluminio", "blindata", "acciaio" (Allegato Z)
    passo_mm: int


class ParapettoInfo(BaseModel):
    """Parapetto, recinzione o cancello letto dal nome della voce (Allegato X, X.2)."""

    tipo: str  # parapetto, recinzione, cancello_pedonale, cancello_carraio
    vetro: bool = False
    materiale: str = "ferro"  # ferro, inox
    corrimano: str | None = None  # inox, legno, ferro; vuoto = senza corrimano
    led: bool = False
    inclinato: bool = False
    altezza_mm: int  # altezza proposta


class PortoneInfo(BaseModel):
    """Portone o serranda letto dal nome della voce (Allegato AD)."""

    tipo: str  # sezionale, basculante, scorrevole, rapida, serranda, battente
    ante: int = 1
    porta_pedonale: bool = False
    motorizzato: bool = False
    finitura: str = "lamiera"
    sigla: str | None = None
    # Cosa si sceglie: porta_pedonale, verso, lato_motore, battente; vuoto = niente.
    scelta: str | None = None


class ProdottoInfo(BaseModel):
    id: uuid.UUID
    categoria_id: uuid.UUID
    codice: str
    nome: str
    descrizione: str | None
    materiale: str | None
    sistema: str | None
    unita_misura: str
    larghezza_min_mm: int | None
    larghezza_max_mm: int | None
    altezza_min_mm: int | None
    altezza_max_mm: int | None
    peso_anta_max_kg: Decimal | None
    documento_id: uuid.UUID | None
    tipi: list[str] = []  # tipi di serramento: FINESTRA, PORTAFINESTRA, PORTA, FISSO (Allegato J)
    codice_esterno: str | None = None  # codice nel programma preventivi Tomellini (Allegato P)
    # Disegno della finestra, ante e aperture solo per i gruppi dei serramenti (Allegato S, S.1).
    con_disegno: bool = True
    # "finestra", "porta" (Allegato T) o vuoto; per le porte com'è fatta la porta, letta dal nome della voce.
    tipo_disegno: str | None = "finestra"
    porta: PortaInfo | None = None
    # "inferriata" (Allegato U): fissa o apribile, con o senza doppio snodo, dal nome della voce.
    inferriata: InferriataInfo | None = None
    # "zanzariera" (Allegato Y): verticale, orizzontale o fissa, motorizzata o no, dal nome della voce.
    zanzariera: ZanzarieraInfo | None = None
    # "persiana" (Allegato AB): persiana venduta da sola, ante e tipo dal nome della voce.
    persiana: PersianaInfo | None = None
    # "tapparella" (Allegato Z): solo i teli del gruppo Tapparelle; guide, kit e motori sono senza disegno.
    tapparella: TapparellaInfo | None = None
    # "parapetto" o "cancello" (Allegato X): parapetti, recinzione e cancelli, dal nome della voce.
    parapetto: ParapettoInfo | None = None
    # "portone" (Allegato AD): portoni e serrande, dal nome della voce.
    portone: PortoneInfo | None = None
    # Sezione Articoli (Allegato R): descrizione per l'ufficio e bandierine proposte alla riga del preventivo.
    descrizione_interna: str | None = None
    nascondi_pdf: bool = False
    importo_compreso: bool = False


class ProdottoDettaglio(ProdottoInfo):
    opzioni: list[OpzioneInfo]


class ListinoInfo(BaseModel):
    id: uuid.UUID
    codice: str
    nome: str
    valido_dal: date
    valido_al: date | None
    stato: str


class MaterialeInfo(BaseModel):
    id: uuid.UUID
    codice: str
    descrizione: str
    unita_misura: str
    prezzo_unitario: Decimal | None = None


# ---------- Configurazione ----------


class Scelta(BaseModel):
    """Scelta per un'opzione, indicata con il codice (es. opzione "APERTURA", valori ["ANTA_RIBALTA"]).

    Per le opzioni a scelta singola si passa un solo valore; per numero e testo si usa `testo`.
    """

    opzione: str
    valori: list[str] = []
    testo: str | None = None


class Anta(BaseModel):
    """Un'anta della finestra, da sinistra a destra vista dall'interno.

    larghezza_mm vuota = ante tutte uguali. Il lato serve per battente, anta-ribalta e porte (lato delle cerniere)
    e per le scorrevoli (lato verso cui scorre l'anta per aprirsi).
    Allegato Q: traversi orizzontali (altezze in mm dal basso dell'anta) e inglesine (righe × colonne) solo
    disegnati, senza prezzo; maniglione antipanico per le porte.
    """

    larghezza_mm: int | None = Field(default=None, gt=0)
    apertura: AperturaAnta
    lato: LatoCerniere | None = None
    traversi_mm: list[int] = Field(default=[], max_length=4)
    inglesine_righe: int = Field(default=0, ge=0, le=10)
    inglesine_colonne: int = Field(default=0, ge=0, le=10)
    antipanico: bool = False
    # Porte a 2 ante (Allegato T): anta semifissa, senza maniglia; l'altra è la principale.
    semifissa: bool = False


class VarianteDisegno(BaseModel):
    """Scelte di disegno di una variante del serramento (Allegati U e W), per codice dell'opzione.

    Inferriata: ante 1 o 2 (vuoto = proposta dalla larghezza); lato = cerniere con 1 anta, viste dall'esterno.
    Persiana: solo lato = dove stanno le ante in più (1 anta, 3 ante, ...), visto dall'esterno.
    Zanzariera orizzontale (Allegato Y): ante 1 o 2 (vuoto = proposta dalla larghezza); lato = cassonetto con
    1 anta, visto dall'esterno.
    Tapparella (Allegato Z): solo lato = lato del comando (cinghia o motore), visto dall'interno.
    """

    ante: int | None = Field(default=None, ge=1, le=2)
    lato: LatoCerniere | None = None


class DatiConfigurazione(BaseModel):
    prodotto_id: uuid.UUID
    quantita: Decimal = Field(default=Decimal(1), gt=0)
    larghezza_mm: int = Field(gt=0)
    altezza_mm: int = Field(gt=0)
    scelte: list[Scelta] = []
    # Revisione 1 (Allegato C). Facoltativi: senza ante si usano TIPOLOGIA e APERTURA come prima.
    ante: list[Anta] = Field(default=[], max_length=4)
    altezza_sopraluce_mm: int | None = Field(default=None, gt=0)
    # Allegato U: scelte di disegno delle varianti, per codice dell'opzione (es. "TOM_INFERRIATE_NEW").
    varianti_disegno: dict[str, VarianteDisegno] = {}


class Problema(BaseModel):
    regola: str | None = None
    gravita: Gravita
    messaggio: str
    # Opzione interessata e passaggio del percorso dove si corregge (Allegato C, C.1).
    opzione: str | None = None
    passo: PassoPercorso | None = None


class EsitoValidazione(BaseModel):
    problemi: list[Problema]
    # Esito delle sole regole del prodotto (l'agente tecnico può poi aggiornarlo).
    esito: EsitoTecnico
    bloccante: bool


class TipoFonte(StrEnum):
    """Da dove viene un prezzo consigliato (Allegato P.13)."""

    LISTINO_FORNITORE = "listino_fornitore"
    INTERNET = "internet"
    STIMA_IA = "stima_ia"


class ComposizioneConsigliato(BaseModel):
    """Provenienza e composizione di un prezzo consigliato (Allegato P.13). Campi vuoti = non registrati.

    materiale + manodopera + costi generali (10%) + utile (20%) = prezzo consigliato, al centesimo.
    """

    tipo_fonte: TipoFonte | None = None
    fonte_breve: str | None = None
    costo_materiale: Decimal | None = None
    ore_officina: Decimal | None = None
    ore_montaggio: Decimal | None = None
    manodopera: Decimal | None = None  # ore × 30 €
    costi_generali: Decimal | None = None
    utile: Decimal | None = None
    composizione_stimata: bool = False


class FonteConsigliata(ComposizioneConsigliato):
    """Prezzo consigliato di una voce della configurazione, per un'unità (usato dalla stampa "Interno")."""

    opzione_codice: str | None  # vuoto = prezzo base della voce
    valore_codice: str | None
    importo_consigliato: Decimal | None  # vuoto se la voce non ha una stima sua
    fonte: str | None = None


class VocePrezzo(ComposizioneConsigliato):
    descrizione: str
    calcolo: str
    importo: Decimal
    # Allegato P: stesso calcolo con il prezzo consigliato (dove manca la stima, il prezzo di listino).
    importo_consigliato: Decimal | None = None
    stima: bool = False  # vero se la riga ha un prezzo consigliato suo
    opzione_codice: str | None = None
    valore_codice: str | None = None
    fonte: str | None = None  # testo completo, con il calcolo della stima
    # Allegato P.16: quantità fatturata per un pezzo (minimo compreso); vuote per percentuali e tabelle.
    unita: str | None = None  # mq, ml o pz
    quantita: Decimal | None = None


class QuantitaVoce(BaseModel):
    opzione_codice: str | None  # vuoto = prezzo base della voce
    valore_codice: str | None
    importo: Decimal
    unita: str | None
    quantita: Decimal | None


class QuantitaFatturate(BaseModel):
    """Unità di misura dell'articolo e quantità fatturata per un pezzo, minimo compreso (Allegato P.16)."""

    unita: str
    quantita: Decimal
    voci: list[QuantitaVoce]


class ComposizioneTotale(BaseModel):
    """Somma delle composizioni delle voci, per tutta la quantità (Allegato P.13)."""

    costo_materiale: Decimal
    ore_officina: Decimal
    ore_montaggio: Decimal
    costo_officina: Decimal
    costo_montaggio: Decimal
    costi_generali: Decimal
    utile: Decimal
    # Voci senza composizione: prezzo di listino, percentuali o stime senza ore registrate.
    senza_composizione: Decimal
    stimata: bool


class MontaggioMedio(BaseModel):
    """Montaggio in cantiere indicativo di un articolo, per tutta la quantità (Allegato P.17). Non sta nelle voci né nei
    totali consigliati: il conto esatto, su tutto il preventivo, si fa con `ore_cantiere`."""

    ore_lavoro: Decimal
    costo: Decimal  # ore × 30 €
    prezzo: Decimal  # con costi generali e utile


class VoceMontaggio(BaseModel):
    """Ore di cantiere di una famiglia di articoli (Allegato P.17)."""

    gruppo: str  # codice stabile, es. "serramenti"
    nome: str
    pezzi: Decimal  # metri per parapetti e corrimano
    operatori: int
    ore: Decimal  # per ciascun operatore, su tutti i pezzi
    ore_lavoro: Decimal  # operatori × ore
    stimata: bool  # falso se viene dal foglio di Mattia


class MontaggioCantiere(BaseModel):
    voci: list[VoceMontaggio] = []
    ore_totali: Decimal = Decimal(0)


class DettaglioPrezzo(BaseModel):
    listino_id: uuid.UUID | None
    listino_codice: str | None
    superficie_mq: Decimal
    superficie_fatturata_mq: Decimal
    voci: list[VocePrezzo]
    prezzo_unitario: Decimal | None
    prezzo_totale: Decimal | None
    avviso: str | None = None
    # Allegato P: totale con i prezzi consigliati, solo confronto (al preventivo passa il prezzo di listino).
    prezzo_unitario_consigliato: Decimal | None = None
    prezzo_totale_consigliato: Decimal | None = None
    composizione: ComposizioneTotale | None = None
    montaggio_medio: MontaggioMedio | None = None


class AnteprimaConfigurazione(BaseModel):
    validazione: EsitoValidazione
    prezzo: DettaglioPrezzo
    descrizione: str
    # Disegno SVG della finestra vista dall'interno e dall'esterno.
    disegno_interno: str
    disegno_esterno: str
    # Allegato AA: trasmittanza termica Uw (W/m²K) dei serramenti, o il motivo per cui non si calcola.
    uw: Decimal | None = None
    uw_nota: str | None = None


class OpzioneScelta(BaseModel):
    opzione_id: uuid.UUID
    valore_id: uuid.UUID | None
    opzione: str
    valore: str
    prezzo: Decimal
    opzione_codice: str | None = None
    valore_codice: str | None = None
    passo: PassoPercorso | None = None


class RigaDistintaInfo(BaseModel):
    materiale_id: uuid.UUID | None = None
    codice: str | None = None
    descrizione: str
    quantita: Decimal
    unita_misura: str | None = None
    prezzo_unitario: Decimal | None = None
    totale: Decimal
    origine: OrigineDistinta = OrigineDistinta.DISTINTA


class ConfigurazionePrezzata(BaseModel):
    """Quello che Preventivi copia nella riga (specifica 03, §6 e §4.6). Il prezzo è sempre quello di listino."""

    id: uuid.UUID
    codice: str
    versione: int
    precedente_id: uuid.UUID | None
    prodotto_id: uuid.UUID
    prodotto_codice: str
    prodotto_nome: str
    listino_id: uuid.UUID | None
    descrizione: str
    unita_misura: str
    quantita: Decimal
    larghezza_mm: int
    altezza_mm: int
    ante: list[Anta] = []
    altezza_sopraluce_mm: int | None = None
    varianti_disegno: dict[str, VarianteDisegno] = {}
    prezzo_unitario_listino: Decimal | None
    prezzo_totale_listino: Decimal | None
    opzioni: list[OpzioneScelta]
    esito_tecnico: EsitoTecnico
    alert: list[dict]
    prezzo_consigliato: Decimal | None
    validata_da: uuid.UUID | None
    validata_il: datetime | None
    nota_validazione: str | None
    documento_id: uuid.UUID | None
    stato: StatoConfigurazione
    in_uso_dal: datetime | None
    creato_il: datetime
    modificato_il: datetime
    # Allegato R: valori proposti per la riga del preventivo, dall'articolo.
    nascondi_pdf: bool = False
    importo_compreso: bool = False
    # Allegato AA: trasmittanza termica Uw in W/m²K (UNI EN ISO 10077-1); vuota se non calcolabile.
    uw: Decimal | None = None


class DistintaConfigurazione(BaseModel):
    """Per l'agente di controllo economico (specifica 08, §4.2)."""

    configurazione_id: uuid.UUID
    righe: list[RigaDistintaInfo]
    costo_materia_prima: Decimal | None
    ore_officina: Decimal | None
    ore_cantiere: Decimal | None
    costo_industriale: Decimal | None
    prezzo_consigliato: Decimal | None
    esito_tecnico: EsitoTecnico


class EsitoTecnicoAgente(BaseModel):
    """Risultato dell'agente tecnico (modulo agenti_ia), salvato con registra_esito_tecnico."""

    esito: EsitoTecnico
    alert: list[dict] = []
    distinta: list[RigaDistintaInfo] = []
    ore_officina: Decimal | None = None
    ore_cantiere: Decimal | None = None
    costo_industriale: Decimal | None = None
    prezzo_consigliato: Decimal | None = None
    aia_ese_id: uuid.UUID | None = None


class FiltriConfigurazioni(BaseModel):
    testo: str | None = None
    prodotto_id: uuid.UUID | None = None
    stato: StatoConfigurazione | None = None
    limite: int = Field(default=50, ge=1, le=200)
    salta: int = Field(default=0, ge=0)


class Validazione(BaseModel):
    nota: str = Field(min_length=1)


# ---------- Sezione Articoli (Allegato R) ----------

TIPI_CALCOLO_ARTICOLO = ("pezzo", "mq", "ml_larghezza", "corpo", "ore")
UNITA_ARTICOLO = ("pz", "mq", "ml", "mm", "corpo", "ore")


class StatoArticolo(StrEnum):
    ATTIVO = "attivo"
    ARCHIVIATO = "archiviato"


class FiltriArticoli(BaseModel):
    categoria_id: uuid.UUID | None = None
    testo: str | None = None
    stato: StatoArticolo | None = StatoArticolo.ATTIVO


class ArticoloInfo(ProdottoInfo):
    stato: str
    categoria_nome: str | None = None


class PrezzoArticolo(ComposizioneConsigliato):
    """Una riga di prezzo in vigore oggi, della voce (valore_id vuoto) o di una variante."""

    id: uuid.UUID
    listino_id: uuid.UUID
    listino_codice: str
    valore_id: uuid.UUID | None
    opzione_nome: str | None = None
    valore_nome: str | None = None
    tipo: str
    importo: Decimal
    importo_consigliato: Decimal | None
    fonte_consigliato: str | None
    minimo_mq: Decimal | None
    minimo_ml: Decimal | None
    minimo_quantita: Decimal | None
    larghezza_fino_mm: int | None
    altezza_fino_mm: int | None
    larghezza_da_mm: int | None
    formula_quantita: str | None
    valido_dal: date | None


class ArticoloDettaglio(ArticoloInfo):
    listino_id: uuid.UUID | None
    listino_codice: str | None
    prezzi: list[PrezzoArticolo]
    opzioni: list[OpzioneInfo]


class DatiArticolo(BaseModel):
    """Campi che l'Amministratore scrive nella scheda articolo. Il codice si sceglie solo alla creazione."""

    categoria_id: uuid.UUID
    nome: str = Field(min_length=1)
    descrizione: str | None = None
    descrizione_interna: str | None = None
    unita_misura: str = "pz"
    larghezza_min_mm: int | None = Field(default=None, ge=0)
    larghezza_max_mm: int | None = Field(default=None, ge=0)
    altezza_min_mm: int | None = Field(default=None, ge=0)
    altezza_max_mm: int | None = Field(default=None, ge=0)
    nascondi_pdf: bool = False
    importo_compreso: bool = False


class NuovoArticolo(DatiArticolo):
    codice: str = Field(min_length=1)
    tipo_calcolo: str = "pezzo"
    importo: Decimal = Field(default=Decimal(0), ge=0)
    minimo: Decimal | None = Field(default=None, ge=0)


class CopiaArticolo(BaseModel):
    codice: str = Field(min_length=1)
    nome: str | None = None


class NuovoPrezzo(BaseModel):
    """Prezzo nuovo per la voce (valore_id vuoto) o per una variante: si aggiunge una riga, non si sovrascrive.

    Per le righe a tabella o con rinforzo si indicano le misure della riga da cambiare.
    """

    valore_id: uuid.UUID | None = None
    tipo: str
    importo: Decimal = Field(ge=0)
    minimo: Decimal | None = Field(default=None, ge=0)
    importo_consigliato: Decimal | None = Field(default=None, ge=0)
    fonte_consigliato: str | None = None
    # Allegato P.13. Ore per unità di prezzo; vuote = come nel prezzo di oggi, se il consigliato non cambia.
    tipo_fonte: TipoFonte | None = None
    fonte_breve: str | None = None
    ore_officina: Decimal | None = Field(default=None, ge=0)
    ore_montaggio: Decimal | None = Field(default=None, ge=0)
    valido_dal: date | None = None
    larghezza_fino_mm: int | None = None
    altezza_fino_mm: int | None = None
    larghezza_da_mm: int | None = None


# ---------- Varianti dei serramenti nell'elenco Articoli (Allegato AC) ----------


class GruppoVarianti(BaseModel):
    """Gruppo che nel listino Tomellini esiste solo come variante dei serramenti (profili, tinte)."""

    codice: str
    nome: str
    varianti: int


class ArticoloDelGruppo(BaseModel):
    """Articolo che ha un gruppo di varianti: dove si può aggiungere una variante nuova (AC.5)."""

    id: uuid.UUID
    codice: str
    nome: str


class FiltriVarianti(BaseModel):
    gruppo: str | None = None  # vuoto = tutti gli 8 gruppi (AC.6: profili e tinte nell'elenco "Tutti")
    testo: str | None = None
    stato: StatoArticolo | None = StatoArticolo.ATTIVO  # vuoto = attive e archiviate (AC.5)


class VarianteListino(BaseModel):
    """Una variante (es. un profilo) con il prezzo in vigore negli articoli che la usano.

    Se gli articoli hanno prezzi diversi, importo_min e importo_max sono diversi.
    """

    gruppo_codice: str
    gruppo_nome: str
    codice: str
    nome: str
    descrizione: str | None = None
    articoli: int
    tipo: str | None = None
    importo_min: Decimal | None = None
    importo_max: Decimal | None = None
    stato: str = "attivo"  # "archiviato" se archiviata in tutti gli articoli (AC.5)


class UsoVariante(ComposizioneConsigliato):
    articolo_id: uuid.UUID
    articolo_codice: str
    articolo_nome: str
    stato: str = "attivo"
    tipo: str | None = None
    importo: Decimal | None = None
    minimo: Decimal | None = None
    importo_consigliato: Decimal | None = None
    fonte_consigliato: str | None = None
    valido_dal: date | None = None


class VarianteDettaglio(VarianteListino):
    usi: list[UsoVariante]
    trasmittanza: dict | None = None  # nodi del profilo per la Uw (Allegato AA)
    colore_hex: str | None = None


class NodoProfilo(BaseModel):
    uf: Decimal = Field(gt=0, le=10)
    mm: int = Field(gt=0, le=500)


class TrasmittanzaProfilo(BaseModel):
    """Dati per la Uw di un profilo (Allegato AA): un nodo mancante prende i valori di "telaio"."""

    telaio: NodoProfilo
    centrale: NodoProfilo | None = None
    fisso: NodoProfilo | None = None
    traverso: NodoProfilo | None = None
    psi_doppio: Decimal | None = Field(default=None, ge=0, le=1)
    psi_triplo: Decimal | None = Field(default=None, ge=0, le=1)
    fonte: str | None = None

    def come_json(self) -> dict:
        """Numeri come nel JSON dei dati caricati (es. {"uf": 1.38, "mm": 95})."""
        def numeri(x):
            if isinstance(x, dict):
                return {k: numeri(v) for k, v in x.items()}
            return float(x) if isinstance(x, Decimal) else x
        return numeri(self.model_dump(exclude_none=True))


class DatiVariante(BaseModel):
    """Campi della variante che l'Amministratore cambia in tutti gli articoli (AC.5). Il codice non cambia."""

    nome: str = Field(min_length=1)
    descrizione: str | None = None
    trasmittanza: TrasmittanzaProfilo | None = None
    colore_hex: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")


class NuovaVariante(DatiVariante):
    """Variante nuova del gruppo (AC.5): si aggiunge agli articoli indicati (vuoto = tutti quelli del gruppo)."""

    codice: str = Field(min_length=1, pattern=r"^[A-Za-z0-9_\-]+$")
    tipo: str = "pezzo"
    importo: Decimal = Field(default=Decimal(0), ge=0)
    minimo: Decimal | None = Field(default=None, ge=0)
    articoli: list[uuid.UUID] | None = None


class NuovoPrezzoVariante(BaseModel):
    """Prezzo nuovo per una variante in tutti gli articoli che la usano; i prezzi vecchi restano.

    tipo vuoto: ogni articolo tiene il tipo di calcolo che ha già.
    """

    tipo: str | None = None
    importo: Decimal = Field(ge=0)
    valido_dal: date | None = None
    # Vuoti = ogni articolo tiene minimo e prezzo consigliato che ha già (AC.5).
    minimo: Decimal | None = Field(default=None, ge=0)
    importo_consigliato: Decimal | None = Field(default=None, ge=0)
    fonte_consigliato: str | None = None
    # Allegato P.13. Ore per unità di prezzo; vuote = come nel prezzo di oggi, se il consigliato non cambia.
    tipo_fonte: TipoFonte | None = None
    fonte_breve: str | None = None
    ore_officina: Decimal | None = Field(default=None, ge=0)
    ore_montaggio: Decimal | None = Field(default=None, ge=0)


# ---------- Schede tecniche dei materiali (Allegato AF) ----------


class TipoScheda(StrEnum):
    PROFILO = "profilo"
    VETRO = "vetro"
    MANIGLIA = "maniglia"
    ALTRO = "altro"


class RifVoce(BaseModel):
    """Voce del listino: gruppo e codice, uguali in tutti gli articoli che la usano."""

    gruppo: str
    codice: str


class VoceListino(RifVoce):
    nome: str
    gruppo_nome: str


class VoceSchedabile(VoceListino):
    avviso: bool  # il preventivo avvisa se manca la scheda
    non_serve: bool = False
    scheda_id: uuid.UUID | None = None
    scheda_titolo: str | None = None


class SchedaTecnicaInfo(BaseModel):
    id: uuid.UUID
    titolo: str
    documento_id: uuid.UUID
    nome_file: str
    pagine: int
    dimensione: int
    caricata_il: datetime
    stato: str
    voci: list[VoceListino]
    precedenti: list[DocumentoInfo] = []  # PDF sostituiti, dal più recente


class DatiScheda(BaseModel):
    titolo: str = Field(min_length=1)
    voci: list[RifVoce]


class NonServe(RifVoce):
    non_serve: bool


class SchedaDaStampare(BaseModel):
    documento_id: uuid.UUID  # PDF in core.documenti
    titolo: str
    tipo: TipoScheda
    voci: list[str]


class SchedeTecniche(BaseModel):
    """Schede dei materiali di più configurazioni, senza doppioni, e voci che ne sono prive."""

    schede: list[SchedaDaStampare]
    mancanti: list[VoceListino]
