"""Oggetti scambiati dal modulo Preventivi (PUBBLICO): usati dalle API e dagli altri moduli.

Commesse e Agenti IA leggono le versioni con `service.get_versione` e `service.get_versione_firmata`:
ogni riga porta id, tipo, descrizione, quantità, unità di misura, prezzo applicato, imponibile
e la copia della configurazione (specifica 04, sezione 6).
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field

SCONTO_MASSIMO = Decimal("20")  # percentuale massima rispetto al prezzo del Configuratore
VALIDITA_GIORNI = 30  # giorni LAVORATIVI dalla data di invio (decisione 07/12/2026)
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


class StatoInvio(StrEnum):
    IN_CODA = "in_coda"
    INVIATO = "inviato"
    CONSEGNATO = "consegnato"
    LETTO = "letto"
    ERRORE = "errore"


class MetodoFirma(StrEnum):
    CODICE_WHATSAPP = "codice_whatsapp"
    EMAIL_CLIENTE = "email_cliente"
    PDF_FIRMATO_CLIENTE = "pdf_firmato_cliente"


class StatoFirma(StrEnum):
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
    indirizzo_id: uuid.UUID | None = None
    agente_id: uuid.UUID | None = None  # facoltativo: il modulo Agenti è in pausa
    responsabile_id: uuid.UUID | None = None
    oggetto: str | None = None
    note_interne: str | None = None


class ModificaPreventivo(BaseModel):
    """Solo i campi presenti vengono cambiati."""

    referente_id: uuid.UUID | None = None
    indirizzo_id: uuid.UUID | None = None
    agente_id: uuid.UUID | None = None
    responsabile_id: uuid.UUID | None = None
    oggetto: str | None = None
    note_interne: str | None = None


class ModificaVersione(BaseModel):
    """Solo i campi presenti vengono cambiati. Ammessa solo su una versione in bozza."""

    testo_introduttivo: str | None = None
    condizioni: str | None = None
    pagamento: str | None = None
    sconto_percentuale: Decimal | None = Field(default=None, ge=0, le=100)
    valida_fino: date | None = None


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
    # Voci separate, costi e margini (§4.2-quater). voce: "SERRAMENTO" o codice dell'opzione del Configuratore.
    voce: str | None = None
    costo_materiale: Decimal | None = Field(default=None, ge=0)  # per unità
    ore_officina: Decimal | None = Field(default=None, ge=0)  # per unità
    ore_montaggio: Decimal | None = Field(default=None, ge=0)  # per unità
    costi_stimati: bool = False


class ContiRiga(BaseModel):
    """Conti di una riga, per unità (§4.2-quater). Solo per Amministratore e Ufficio."""

    manodopera: Decimal
    costo_diretto: Decimal
    costi_generali: Decimal
    costo_totale: Decimal
    utile: Decimal
    prezzo_calcolato: Decimal
    margine: Decimal | None  # prezzo applicato (con lo sconto di riga) − costo totale
    margine_percentuale: Decimal | None  # sul costo totale
    sotto_utile: bool


class Destinatario(BaseModel):
    canale: CanaleInvio
    destinatario: str | None = None  # email o cellulare E.164; vuoto per "a mano"
    recapito_id: uuid.UUID | None = None


class RichiestaInvio(BaseModel):
    destinatari: list[Destinatario] = Field(min_length=1)
    messaggio: str | None = None  # se vuoto si usa il testo modello predefinito
    firmatario_nome: str | None = None  # con il cellulare: si apre la firma con codice WhatsApp
    firmatario_cellulare: str | None = None


class DatiAccettazione(BaseModel):
    metodo: MetodoFirma  # solo email_cliente o pdf_firmato_cliente: il codice WhatsApp arriva da Integrazioni
    firmatario_nome: str | None = None
    firmatario_cognome: str | None = None
    firmatario_recapito: str | None = None
    contatto_id: uuid.UUID | None = None  # email o messaggio della timeline del cliente
    conferma_fuori_validita: bool = False  # versione superata o scaduta: serve la conferma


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
    conti: ContiRiga | None = None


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
    bloccata_il: datetime | None
    promemoria_inviato_il: datetime | None
    righe: list[RigaInfo] = []
    invii: list[InvioInfo] = []
    firme: list[FirmaInfo] = []


class VersioneFirmata(VersioneInfo):
    """Per Commesse: la versione firmata con il documento di accettazione."""

    soggetto_id: uuid.UUID
    agente_id: uuid.UUID | None
    variante_di_id: uuid.UUID | None
    metodo_accettazione: MetodoFirma
    documento_accettazione_id: uuid.UUID | None
    firmata_il: datetime | None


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
    creato_il: datetime
    modificato_il: datetime


class PreventivoDettaglio(PreventivoInfo):
    versioni: list[VersioneBreve] = []
    varianti: list[uuid.UUID] = []
    versione_corrente: VersioneInfo | None = None


class TestoModelloInfo(DatiTestoModello):
    id: uuid.UUID
    stato: str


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
