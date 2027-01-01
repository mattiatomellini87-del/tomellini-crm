"""Oggetti scambiati dal modulo Preventivi (PUBBLICO): usati dalle API e dagli altri moduli.

Commesse e Agenti IA leggono le versioni con `service.get_versione` e `service.get_versione_firmata`:
ogni riga porta id, tipo, descrizione, quantità, unità di misura, prezzo applicato, imponibile
e la copia della configurazione (specifica 04, sezione 6).
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field

SCONTO_MASSIMO = Decimal("20")  # percentuale massima rispetto al prezzo del Configuratore
VALIDITA_GIORNI = 30  # giorni di calendario dalla data del preventivo (decisione 18/12/2026)
GIORNI_PROMEMORIA = 3


class StatoPreventivo(StrEnum):
    BOZZA = "bozza"
    INVIATO = "inviato"
    FIRMATO = "firmato"
    RIFIUTATO = "rifiutato"
    SCADUTO = "scaduto"
    ARCHIVIATO = "archiviato"


class StatoVersione(StrEnum):
    BOZZA = "bozza"
    INVIATA = "inviata"
    FIRMATA = "firmata"
    RIFIUTATA = "rifiutata"
    SCADUTA = "scaduta"
    SUPERATA = "superata"


class TipoRiga(StrEnum):
    PRODOTTO_CONFIGURATO = "prodotto_configurato"
    VOCE_PRODOTTO = "voce_prodotto"  # accessorio o maggiorazione separata dal serramento (§4.2-quater)
    LIBERA = "libera"
    SEZIONE = "sezione"
    TESTO = "testo"
    SCONTO = "sconto"


class RegimeIva(StrEnum):
    ORDINARIA_22 = "ordinaria_22"
    RIDOTTA_10 = "ridotta_10"
    MISTA_10_22 = "mista_10_22"


class CanaleInvio(StrEnum):
    EMAIL = "email"
    WHATSAPP = "whatsapp"
    A_MANO = "a_mano"


class TipoInvio(StrEnum):
    PREVENTIVO = "preventivo"
    PROMEMORIA_SCADENZA = "promemoria_scadenza"
    # Messaggi ai privati preparati dal CRM e inviati da una persona (§4.10, 31/12/2026)
    SOLLECITO = "sollecito"
    FEEDBACK = "feedback"
    GRAZIE = "grazie"


class MotivoRifiuto(StrEnum):
    PREZZO = "prezzo"
    TEMPI = "tempi"
    ALTRO_FORNITORE = "altro_fornitore"
    LAVORO_RIMANDATO = "lavoro_rimandato"
    ALTRO = "altro"


class StatoInvio(StrEnum):
    IN_CODA = "in_coda"
    INVIATO = "inviato"
    CONSEGNATO = "consegnato"
    LETTO = "letto"
    ERRORE = "errore"
    SALTATO = "saltato"  # messaggio preparato dal CRM che l'ufficio ha scelto di non mandare


class Layout(StrEnum):
    """Layout del PDF e dei messaggi (23/12/2026): privato con presentazione, azienda senza testi di marketing."""

    PRIVATO = "privato"
    CASA = "casa"  # "Privato - da convincere" (§4.12, 31/12/2026): nome solo per il gestionale
    AZIENDA = "azienda"


class MetodoFirma(StrEnum):
    CODICE_WHATSAPP = "codice_whatsapp"  # eliminato il 25/12/2026: resta solo per leggere eventuali dati vecchi
    EMAIL_CLIENTE = "email_cliente"
    PDF_FIRMATO_CLIENTE = "pdf_firmato_cliente"
    CONFERMA_UFFICIO = "conferma_ufficio"  # 28/12/2026: "Trasforma in commessa", senza firma né file


class StatoFirma(StrEnum):
    """Oggi si registra solo FIRMATA; gli altri stati erano della firma con codice, eliminata il 25/12/2026."""

    RICHIESTA = "richiesta"
    FIRMATA = "firmata"
    RIFIUTATA = "rifiutata"
    ANNULLATA = "annullata"
    SCADUTA = "scaduta"


class TipoTesto(StrEnum):
    INTRODUZIONE = "introduzione"
    CONDIZIONI = "condizioni"
    PAGAMENTO = "pagamento"
    MESSAGGIO_INVIO = "messaggio_invio"
    MESSAGGIO_PROMEMORIA = "messaggio_promemoria"


# ---------- Dati in ingresso ----------


class NuovoPreventivo(BaseModel):
    soggetto_id: uuid.UUID
    referente_id: uuid.UUID | None = None
    referenti_id: list[uuid.UUID] | None = None  # in ordine; se presente vale al posto di referente_id
    indirizzo_id: uuid.UUID | None = None
    agente_id: uuid.UUID | None = None  # facoltativo: il modulo Agenti è in pausa
    responsabile_id: uuid.UUID | None = None
    oggetto: str | None = None
    note_interne: str | None = None
    # Numero scritto a mano (10/12/2026); vuoto: automatico anno/progressivo.
    numero: str | None = Field(default=None, max_length=40)


class DatiRifiuto(BaseModel):
    motivo: MotivoRifiuto
    nota: str | None = Field(default=None, max_length=1000)


class FermaMessaggi(BaseModel):
    fermi: bool


class ModificaPreventivo(BaseModel):
    """Solo i campi presenti vengono cambiati."""

    numero: str | None = Field(default=None, max_length=40)  # solo finché il preventivo è in bozza
    # Cambio cliente (18/12/2026): solo in bozza; referente e indirizzo del cliente vecchio si svuotano.
    soggetto_id: uuid.UUID | None = None

    referente_id: uuid.UUID | None = None
    referenti_id: list[uuid.UUID] | None = None  # in ordine; se presente vale al posto di referente_id
    indirizzo_id: uuid.UUID | None = None
    agente_id: uuid.UUID | None = None
    responsabile_id: uuid.UUID | None = None
    oggetto: str | None = None
    note_interne: str | None = None


class DatiReferentePreventivo(BaseModel):
    """Referente scritto dal preventivo: si salva nella scheda del cliente (§4.2-duodecies)."""

    nome: str | None = None
    cognome: str | None = None
    ruolo: str | None = None
    telefono: str | None = None
    email: str | None = None


class ReferentePreventivo(DatiReferentePreventivo):
    id: uuid.UUID


class ModificaVersione(BaseModel):
    """Solo i campi presenti vengono cambiati. Ammessa solo su una versione in bozza."""

    testo_introduttivo: str | None = None
    condizioni: str | None = None
    pagamento: str | None = None
    sconto_percentuale: Decimal | None = Field(default=None, ge=0, le=100)
    valida_fino: date | None = None
    mostra_iva: bool | None = None  # IVA e totale nel PDF (14/12/2026)
    layout: Layout | None = None  # vuoto = dal tipo di cliente (23/12/2026)
    mostra_uw: bool | None = None  # trasmittanza Uw delle posizioni nel PDF (18/12/2026)
    schema_iva_agevolata: bool | None = None  # schema IVA agevolata nel PDF e nei calcoli (14/12/2026)
    quota_manodopera: Decimal | None = Field(default=None, ge=0, le=100)
    detrazione_percentuale: Literal[36, 50] | None = None  # vuota = non mostrare (31/12/2026)


class ControlloPdf(BaseModel):
    """Avvisi per l'ufficio sul PDF per il cliente (§4.12) e posizioni contate nella detrazione."""

    avvisi: list[str] = []
    schede: list[str] = []  # titoli delle schede tecniche nel PDF
    detraibili: list[uuid.UUID] = []  # prima riga di ogni posizione detraibile, per scelta o per proposta


class BasePrezzo(StrEnum):
    """Prezzo per il cliente di una posizione del Configuratore (§4.2-terdecies)."""

    LISTINO = "listino"
    CONSIGLIATO = "consigliato"


class DatiRiga(BaseModel):
    tipo: TipoRiga
    codice: str | None = None
    descrizione: str | None = None
    unita_misura: str | None = None
    quantita: Decimal | None = Field(default=None, ge=0)
    prezzo_listino: Decimal | None = Field(default=None, ge=0)
    prezzo_unitario: Decimal | None = Field(default=None, ge=0)
    sconto_percentuale: Decimal | None = Field(default=None, ge=0, le=100)
    regime_iva: RegimeIva | None = None
    bene_significativo: bool = False
    valore_bene_significativo: Decimal | None = Field(default=None, ge=0)
    # Solo per "prodotto_configurato": la configurazione salvata nel Configuratore (cfg_cnf_id).
    # Codice, misure e prezzo di listino si leggono dal Configuratore; prezzo_listino qui viene ignorato.
    configurazione_id: uuid.UUID | None = None
    # Voci separate, costo materiale e ore (§4.2-quater). voce: "SERRAMENTO" o codice dell'opzione del Configuratore.
    voce: str | None = None
    costo_materiale: Decimal | None = Field(default=None, ge=0)  # per unità
    ore_officina: Decimal | None = Field(default=None, ge=0)  # per unità
    ore_montaggio: Decimal | None = Field(default=None, ge=0)  # per unità
    costi_stimati: bool = False
    locale: str | None = Field(default=None, max_length=100)  # es. "Piano terra" (Riepilogo, 16/12/2026)
    # Articoli (17/12/2026): riga non stampata nel PDF; compresa_in = posizione (da 1, nell'elenco inviato) della
    # riga in cui è compreso l'importo di questa riga.
    nascondi_pdf: bool = False
    compresa_in: int | None = Field(default=None, ge=1)
    # Preventivo da allegati (§4.8): disegno preso dall'allegato (core.documenti), se il Configuratore non disegna.
    disegno_documento_id: uuid.UUID | None = None
    # Listino o consigliato (§4.2-terdecies), solo per Amministratore e Ufficio. base_prezzo vale quella della riga del
    # prodotto; vuota = scelta di prima o della versione. prezzo_consigliato è quello ricevuto in lettura: serve solo a
    # riconoscere un prezzo scritto a mano, il valore lo ricalcola sempre il backend.
    base_prezzo: BasePrezzo | None = None
    prezzo_consigliato: Decimal | None = Field(default=None, ge=0)
    detraibile: bool | None = None  # detrazione fiscale (§4.12), sulla prima riga della posizione; vuota = proposta


# ---------- Preventivo da allegati (§4.8, 17/12/2026) ----------

FORMATI_ALLEGATI = {
    "pdf": "application/pdf",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "csv": "text/csv",
    "txt": "text/plain",
}
"""Allegati che si possono far leggere all'IA, per estensione."""

DA_COMPLETARE = "DA COMPLETARE"
"""Inizio delle posizioni che il CRM non ha potuto prezzare (§4.11): finché ce n'è una il preventivo non parte."""

SICUREZZA_MINIMA = 80
"""Sotto questa sicurezza (in %) l'IA chiede conferma: propone da sola solo oltre l'80%."""


class AllegatoCaricato(BaseModel):
    documento_id: uuid.UUID
    nome: str
    tipo_mime: str
    dimensione: int


class RiquadroDisegno(BaseModel):
    """Dove si trova il disegno della posizione nell'allegato: coordinate da 0 a 1, dall'angolo in alto a sinistra."""

    allegato: int = Field(ge=1)  # posizione dell'allegato nell'elenco inviato, da 1
    pagina: int = Field(default=1, ge=1)
    x0: float = Field(ge=0, le=1)
    y0: float = Field(ge=0, le=1)
    x1: float = Field(ge=0, le=1)
    y1: float = Field(ge=0, le=1)


class VarianteProposta(BaseModel):
    opzione: str  # codice dell'opzione del Configuratore
    opzione_nome: str | None = None
    valore: str | None = None  # codice del valore; vuoto per le opzioni a testo o numero
    valore_nome: str | None = None
    testo: str | None = None
    di_base: bool = False  # non chiesta dal cliente: scelta di base dell'articolo, da mostrare come ipotesi


class PosizioneProposta(BaseModel):
    descrizione_allegato: str | None = None  # cosa ha letto l'IA nell'allegato
    articolo_id: uuid.UUID | None = None
    articolo_codice: str | None = None
    articolo_nome: str | None = None
    unita_misura: str | None = None
    larghezza_mm: int | None = Field(default=None, gt=0)
    altezza_mm: int | None = Field(default=None, gt=0)
    quantita: Decimal = Field(default=Decimal(1), gt=0)
    locale: str | None = Field(default=None, max_length=100)
    varianti: list[VarianteProposta] = []
    sicurezza: int = Field(default=0, ge=0, le=100)
    ipotesi: list[str] = []  # cosa ha supposto l'IA e cosa non ha trovato nel listino (non si salva)
    # Vero dopo aver messo le scelte già spuntate dell'articolo (es. serratura): così, se l'ufficio le toglie, non tornano.
    scelte_di_base: bool = False
    disegno: RiquadroDisegno | None = None
    # Calcolati dal Configuratore, mai dall'IA.
    prezzo_unitario: Decimal | None = None
    prezzo_totale: Decimal | None = None
    problemi: list[str] = []  # errori che impediscono l'inserimento (articolo mancante, misure, regole che bloccano)
    avvisi: list[str] = []
    da_scegliere: list[str] = []  # codici delle opzioni obbligatorie senza scelta di base (es. profilo della persiana)


class RispostaDomanda(BaseModel):
    domanda: str
    risposta: str


class RichiestaProposta(BaseModel):
    documenti: list[uuid.UUID] = Field(min_length=1, max_length=10)
    risposte: list[RispostaDomanda] = []
    note: str | None = None  # indicazioni dell'ufficio per l'IA


class PropostaAllegati(BaseModel):
    posizioni: list[PosizioneProposta]
    domande: list[str] = []  # al massimo DOMANDE_MAX, facoltative
    note: str | None = None
    costo_ia: Decimal | None = None  # costo stimato della lettura in dollari USA (non si salva)


# ---------- Modifica in blocco (§4.2-septies, 22/12/2026) ----------


class VarianteBlocco(BaseModel):
    opzione: str  # codice dell'opzione del Configuratore
    nome: str | None = None  # per i messaggi
    valori: list[str] = []  # codici dei valori; vuoto = togli la variante


class RichiestaBlocco(BaseModel):
    """Cambia articolo (gruppo e voce) e varianti di più posizioni insieme."""

    configurazioni: list[uuid.UUID] = Field(min_length=1)
    articolo_id: uuid.UUID | None = None  # vuoto: resta l'articolo di ogni posizione
    varianti: list[VarianteBlocco] = []


class PosizioneBlocco(BaseModel):
    configurazione_id: uuid.UUID
    codice: str
    articolo: str
    articolo_nuovo: str
    importo: Decimal  # della posizione con le sue voci, sconti di riga compresi, IVA esclusa
    importo_nuovo: Decimal | None = None
    cambia: bool = True  # falso: per questa posizione non cambia nulla, resta com'è
    problemi: list[str] = []  # impediscono di applicare
    avvisi: list[str] = []


class AnteprimaBlocco(BaseModel):
    posizioni: list[PosizioneBlocco]


class DisegnoAllegato(BaseModel):
    documento_id: uuid.UUID
    immagine: str  # data URL PNG, da mostrare così com'è nel gestionale


class RichiestaInserimento(BaseModel):
    documenti: list[uuid.UUID] = Field(min_length=1, max_length=10)
    posizioni: list[PosizioneProposta] = Field(min_length=1)


class Destinatario(BaseModel):
    canale: CanaleInvio
    destinatario: str | None = None  # email o cellulare E.164; vuoto per "a mano"
    recapito_id: uuid.UUID | None = None


class RichiestaInvio(BaseModel):
    destinatari: list[Destinatario] = Field(min_length=1)
    messaggio: str | None = None  # se vuoto: testo modello predefinito, altrimenti quello del layout
    data_emissione: date | None = None  # vuota: oggi al primo invio, la data che c'è già nei reinvii


class DatiAccettazione(BaseModel):
    metodo: MetodoFirma  # solo email_cliente o pdf_firmato_cliente
    firmatario_nome: str | None = None
    firmatario_cognome: str | None = None
    firmatario_recapito: str | None = None
    contatto_id: uuid.UUID | None = None  # email o messaggio della timeline del cliente
    conferma_fuori_validita: bool = False  # versione superata o scaduta: serve la conferma


class DatiTrasformaInCommessa(BaseModel):
    conferma_fuori_validita: bool = False


class DatiTestoModello(BaseModel):
    nome: str
    tipo: TipoTesto
    testo: str
    predefinito: bool = False


class ModificaTestoModello(BaseModel):
    nome: str | None = None
    testo: str | None = None
    predefinito: bool | None = None


class FiltriPreventivi(BaseModel):
    testo: str | None = None  # numero o oggetto
    stato: StatoPreventivo | None = None
    archiviati: bool | None = False  # False: esclusi; True: solo archiviati; None: tutti
    soggetto_id: uuid.UUID | None = None
    agente_id: uuid.UUID | None = None
    dal: date | None = None
    al: date | None = None
    limite: int = Field(default=50, ge=1, le=500)
    salta: int = Field(default=0, ge=0)


# ---------- Dati in uscita ----------


class VoceIva(BaseModel):
    aliquota: Decimal
    imponibile: Decimal
    imposta: Decimal


class RigaInfo(DatiRiga):
    id: uuid.UUID
    ordine: int
    configurazione_id: uuid.UUID | None = None
    configurazione_snapshot: dict | None = None
    descrizione_essenziale: str | None = None  # prodotti del Configuratore: solo le informazioni essenziali
    aliquota_iva: Decimal | None = None
    imponibile: Decimal | None = None  # totale della riga, senza IVA
    compresa_in_id: uuid.UUID | None = None  # id della riga in cui è compreso l'importo
    fatturata_per_pezzo: Decimal | None = None  # mq o ml fatturati per un pezzo; vuota se la riga si conta a pezzi


class InvioInfo(BaseModel):
    id: uuid.UUID
    versione_id: uuid.UUID
    tipo: TipoInvio
    canale: CanaleInvio
    destinatario: str | None
    recapito_id: uuid.UUID | None
    messaggio: str | None
    stato: StatoInvio
    data_ora: datetime
    id_esterno: str | None
    errore: str | None


class FirmaInfo(BaseModel):
    id: uuid.UUID
    versione_id: uuid.UUID
    metodo: MetodoFirma
    stato: StatoFirma
    richiesta_il: datetime | None
    esito_il: datetime | None
    firmatario_nome: str | None
    firmatario_cognome: str | None
    firmatario_recapito: str | None
    motivo_rifiuto: str | None
    id_esterno: str | None
    documento_id: uuid.UUID | None
    prova_documento_id: uuid.UUID | None
    contatto_id: uuid.UUID | None


class VersioneInfo(BaseModel):
    id: uuid.UUID
    preventivo_id: uuid.UUID
    numero: int
    stato: StatoVersione
    data_emissione: date | None
    valida_fino: date | None
    cliente_snapshot: dict | None
    testo_introduttivo: str | None
    condizioni: str | None
    pagamento: str | None
    sconto_percentuale: Decimal | None
    totale_imponibile: Decimal
    totale_iva: Decimal
    riepilogo_iva: list[VoceIva]
    totale: Decimal
    documento_id: uuid.UUID | None  # PDF della versione
    documento_nome: str | None = None
    bloccata_il: datetime | None
    promemoria_inviato_il: datetime | None
    mostra_iva: bool = False
    mostra_uw: bool = False
    layout: Layout = Layout.PRIVATO
    schema_iva_agevolata: bool = False
    quota_manodopera: Decimal = Decimal("20")
    detrazione_percentuale: Decimal | None = None
    righe: list[RigaInfo] = []
    invii: list[InvioInfo] = []
    firme: list[FirmaInfo] = []
    # Bozza con posizioni cambiate nel Configuratore o in comune con un altro preventivo (§4.2-undecies).
    da_allineare: bool = False


class EsitoAllineamento(BaseModel):
    """Cosa è cambiato aprendo la bozza (§4.2-undecies). Le posizioni si contano come nel Riepilogo."""

    versione: VersioneInfo
    aggiornate: list[int] = []
    copiate: list[int] = []
    avvisi: list[str] = []


class VersioneFirmata(VersioneInfo):
    """Per Commesse: la versione firmata con il documento di accettazione."""

    soggetto_id: uuid.UUID
    agente_id: uuid.UUID | None
    variante_di_id: uuid.UUID | None
    metodo_accettazione: MetodoFirma
    documento_accettazione_id: uuid.UUID | None
    firmata_il: datetime | None


class TipoElementoLavoro(StrEnum):
    POSIZIONE = "posizione"
    SEZIONE = "sezione"
    TESTO = "testo"


class VoceLavoro(BaseModel):
    descrizione: str
    quantita: Decimal | None = None
    unita_misura: str | None = None


class ElementoLavoro(BaseModel):
    """Una posizione del preventivo (prodotto o riga libera), oppure un titolo o un testo tra le posizioni."""

    tipo: TipoElementoLavoro
    numero: int | None = None  # "Pos." come nel PDF del cliente; solo per le posizioni
    locale: str | None = None
    codice: str | None = None
    descrizione: str | None = None
    quantita: Decimal | None = None
    unita_misura: str | None = None
    larghezza_mm: int | None = None
    altezza_mm: int | None = None
    disegno: str | None = None  # data URL, SVG del Configuratore o immagine dall'allegato
    voci: list[VoceLavoro] = []  # varianti e accessori


class ReferenteLavoro(BaseModel):
    """Referente per i tecnici: mai l'email."""

    nome: str
    ruolo: str | None = None
    telefono: str | None = None


class SchedaLavoro(BaseModel):
    """Preventivo firmato per i tecnici (§4.9): nessun campo per importi, sconti, IVA, costi, pagamento, note interne."""

    versione_id: uuid.UUID
    preventivo_id: uuid.UUID
    numero: str
    revisione: int
    oggetto: str | None = None
    firmata_il: datetime | None = None
    cliente: str | None = None
    referente: str | None = None  # il primo dei referenti
    telefono: str | None = None  # del primo referente, altrimenti del cliente
    referenti: list[ReferenteLavoro] = []  # vuoto nelle versioni inviate prima del 29/12/2026
    elementi: list[ElementoLavoro] = []


class VersioneBreve(BaseModel):
    id: uuid.UUID
    numero: int
    stato: StatoVersione
    totale: Decimal
    bloccata_il: datetime | None


class PreventivoInfo(BaseModel):
    id: uuid.UUID
    numero: str
    anno: int
    progressivo: int
    soggetto_id: uuid.UUID
    referente_id: uuid.UUID | None
    referenti_id: list[uuid.UUID] = []
    indirizzo_id: uuid.UUID | None
    agente_id: uuid.UUID | None
    responsabile_id: uuid.UUID | None
    oggetto: str | None
    stato: StatoPreventivo
    versione_corrente_id: uuid.UUID | None
    revisione: int | None  # numero della versione corrente
    totale: Decimal | None  # totale della versione corrente
    note_interne: str | None
    variante_di_id: uuid.UUID | None
    archiviato_il: datetime | None = None
    rifiuto_motivo: MotivoRifiuto | None = None
    rifiuto_nota: str | None = None
    da_richiesta_il: datetime | None = None  # bozza creata dal CRM dalle indicazioni del cliente (§4.11)
    creato_il: datetime
    modificato_il: datetime


class MessaggioPronto(BaseModel):
    """Testo preparato dal CRM, da inviare a mano (§4.10). Senza canale il cliente non ha cellulare né email."""

    versione_id: uuid.UUID
    preventivo_id: uuid.UUID
    numero: str
    soggetto_id: uuid.UUID
    cliente: str
    tipo: TipoInvio
    canale: CanaleInvio | None
    destinatario: str | None
    oggetto: str
    testo: str


class EsitoMessaggio(BaseModel):
    tipo: TipoInvio
    inviato: bool  # False = saltato
    testo: str | None = Field(default=None, max_length=4000)  # come l'ha corretto l'ufficio


class MessaggiPreventivo(BaseModel):
    """Messaggi del preventivo (§4.10): quello pronto, il prossimo previsto o il motivo per cui non ce ne sono."""

    visibile: bool
    pronto: MessaggioPronto | None = None
    motivo: str | None = None
    prossimo: TipoInvio | None = None
    prossimo_il: date | None = None
    fermati_il: datetime | None = None


class PreventivoDettaglio(PreventivoInfo):
    versioni: list[VersioneBreve] = []
    varianti: list[uuid.UUID] = []
    versione_corrente: VersioneInfo | None = None


class TestoModelloInfo(DatiTestoModello):
    id: uuid.UUID
    stato: str


class FotoInfo(BaseModel):
    """Foto o video del cliente nel preventivo, solo per l'ufficio (§4.2-nonies)."""

    documento_id: uuid.UUID
    nome: str
    video: bool
    creato_il: datetime
    spuntata: bool  # vale per questo preventivo
    provenienza: str | None = None  # es. "Cantiere C-2026/004 · prima"


class FotoPreventivo(BaseModel):
    unico: bool  # il cliente ha solo questo preventivo: valgono tutte le foto, anche senza spunta
    foto: list[FotoInfo]


class SceltaFoto(BaseModel):
    spuntata: bool


class NuoveMisure(BaseModel):
    """"Modifica misure" su una riga prodotto: il Configuratore ricalcola prezzo, disegno e controlli."""

    larghezza_mm: int = Field(gt=0)
    altezza_mm: int = Field(gt=0)
    altezza_sopraluce_mm: int | None = Field(default=None, gt=0)


class DisegnoFinestra(BaseModel):
    """Disegno SVG della finestra (dal Configuratore), vista dall'interno e dall'esterno."""

    configurazione_id: uuid.UUID
    interno: str
    esterno: str


# ---------- Ore di cantiere (§4.2-decies, 29/12/2026): solo Amministratore e Ufficio ----------


class GruppoOreCantiere(BaseModel):
    gruppo: str
    nome: str
    pezzi: Decimal | None = None  # vuoto per "Altro lavoro"
    operatori: int
    ore: Decimal  # per ciascun operatore
    ore_lavoro: Decimal
    operatori_stima: int
    ore_stima: Decimal
    stimata: bool = False  # tempi non scritti nel foglio di Mattia
    corretto: bool = False


class OreCantiere(BaseModel):
    gruppi: list[GruppoOreCantiere]
    ore_totali: Decimal
    importo_consigliato: Decimal  # ore × tariffa, più costi generali e utile


class CorrezioneOreCantiere(BaseModel):
    """operatori e ore tutti e due vuoti: si torna alla stima."""

    gruppo: str = Field(min_length=1, max_length=50)
    operatori: int | None = Field(default=None, ge=0, le=50)
    ore: Decimal | None = Field(default=None, ge=0, le=9999, decimal_places=2)


# ---------- Listino o consigliato (§4.2-terdecies, 29/12/2026): solo Amministratore e Ufficio ----------


class SceltaBasePrezzi(BaseModel):
    """configurazione_id vuota: tutto il preventivo, comprese le posizioni che si aggiungeranno."""

    base: BasePrezzo
    configurazione_id: uuid.UUID | None = None


class PosizionePrezzi(BaseModel):
    configurazione_id: uuid.UUID
    base: BasePrezzo
    ha_consigliato: bool  # falso: nessuna voce ha un consigliato, la posizione resta a listino
    senza_consigliato: int = 0  # voci con un prezzo che restano a listino
    a_mano: int = 0  # voci con un prezzo scritto a mano, che la scelta non cambia
    montaggio: Decimal = Decimal("0")  # montaggio compreso oggi nel prezzo della posizione


class PrezziVersione(BaseModel):
    base: BasePrezzo | None  # vuota = posizioni miste
    imponibile_listino: Decimal | None  # con lo sconto sul totale; vuoti se non si possono calcolare
    imponibile_consigliato: Decimal | None
    # Bozza con posizioni a consigliato: imponibile con i prezzi di oggi, se è diverso da quello salvato.
    imponibile_aggiornato: Decimal | None = None
    posizioni: list[PosizionePrezzi] = []
    sconto_sotto_i_costi: bool = False  # uno sconto su posizioni a consigliato supera l'utile
