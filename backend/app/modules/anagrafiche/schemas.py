"""Oggetti scambiati con gli altri moduli e con il gestionale (PUBBLICO)."""

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field

from app.core.schemas import DocumentoInfo


class TipoSoggetto(StrEnum):
    AZIENDA = "azienda"
    PRIVATO = "privato"


class RuoloSoggetto(StrEnum):
    CLIENTE = "cliente"
    POTENZIALE = "potenziale"
    FORNITORE = "fornitore"
    PROGETTISTA = "progettista"
    ALTRO = "altro"


class StatoSoggetto(StrEnum):
    ATTIVO = "attivo"
    ARCHIVIATO = "archiviato"


class StatoValidazione(StrEnum):
    DA_VERIFICARE = "da_verificare"
    VERIFICATO = "verificato"
    DUPLICATO_RILEVATO = "duplicato_rilevato"
    RICHIEDE_REVISIONE = "richiede_revisione"


class TipoIndirizzo(StrEnum):
    SEDE_LEGALE = "sede legale"
    SEDE_OPERATIVA = "sede operativa"
    RESIDENZA = "residenza"
    ALTRO = "altro"


class TipoRecapito(StrEnum):
    TELEFONO = "telefono"
    CELLULARE = "cellulare"
    EMAIL = "email"


class Canale(StrEnum):
    TELEFONO = "telefono"
    WHATSAPP = "whatsapp"
    EMAIL = "email"
    NOTA = "nota"
    CANTIERE = "cantiere"  # "Cantiere aperto/chiuso" e foto di cantiere, dagli eventi di Cantieri (non si inserisce a mano)


class Direzione(StrEnum):
    ENTRATA = "entrata"
    USCITA = "uscita"


ESITO_APPUNTAMENTO_FISSATO = "appuntamento fissato"
ESITO_PERSA = "persa"
ESITO_DA_APP = "inviato dall'app WhatsApp"
ESITO_AUTOMATICA = "email automatica"  # newsletter, avvisi e risposte automatiche


# ---------- Soggetti ----------
# Nessun dato è obbligatorio oltre al tipo (decisione del 03/12/2026).


class DatiSoggetto(BaseModel):
    tipo: TipoSoggetto
    ruoli: list[RuoloSoggetto] = []
    ragione_sociale: str | None = None
    nome: str | None = None
    cognome: str | None = None
    partita_iva: str | None = None
    codice_fiscale: str | None = None
    codice_sdi: str | None = None
    pec: str | None = None
    agente_id: uuid.UUID | None = None
    note: str | None = None


class ModificaSoggetto(BaseModel):
    """Solo i campi indicati vengono cambiati."""

    tipo: TipoSoggetto | None = None
    ruoli: list[RuoloSoggetto] | None = None
    ragione_sociale: str | None = None
    nome: str | None = None
    cognome: str | None = None
    partita_iva: str | None = None
    codice_fiscale: str | None = None
    codice_sdi: str | None = None
    pec: str | None = None
    agente_id: uuid.UUID | None = None
    note: str | None = None


class SoggettoInfo(DatiSoggetto):
    id: uuid.UUID
    denominazione: str
    stato: StatoSoggetto
    stato_validazione: StatoValidazione = StatoValidazione.DA_VERIFICARE
    validazione_nota: str | None = None
    validato_il: datetime | None = None
    duplicato_di_id: uuid.UUID | None = None
    messaggi_consenso_il: datetime | None = None
    messaggi_stop_il: datetime | None = None
    creato_il: datetime
    modificato_il: datetime


class DatiReferente(BaseModel):
    nome: str | None = None
    cognome: str | None = None
    ruolo: str | None = None
    note: str | None = None


class ReferenteInfo(DatiReferente):
    id: uuid.UUID
    soggetto_id: uuid.UUID


class DatiIndirizzo(BaseModel):
    tipo: TipoIndirizzo
    via: str | None = None
    cap: str | None = None
    comune: str | None = None
    provincia: str | None = None
    nazione: str | None = None
    lat: Decimal | None = None
    lng: Decimal | None = None


class OriginePosizione(StrEnum):
    AUTOMATICA = "automatica"
    MANUALE = "manuale"


class IndirizzoInfo(DatiIndirizzo):
    id: uuid.UUID
    soggetto_id: uuid.UUID
    posizione_origine: OriginePosizione | None = None
    posizione_cercata_il: datetime | None = None


class DatiRecapito(BaseModel):
    tipo: TipoRecapito
    valore: str
    referente_id: uuid.UUID | None = None
    whatsapp: bool = False
    principale: bool = False


class RecapitoInfo(DatiRecapito):
    id: uuid.UUID
    soggetto_id: uuid.UUID


class SoggettoDettaglio(SoggettoInfo):
    referenti: list[ReferenteInfo] = []
    indirizzi: list[IndirizzoInfo] = []
    recapiti: list[RecapitoInfo] = []


# ---------- Scheda ridotta per il ruolo Cantiere (specifica 01, sezione 10) ----------


class TelefonoCantiere(BaseModel):
    """Numero di telefono (fisso o cellulare) visibile al ruolo Cantiere."""

    id: uuid.UUID
    tipo: TipoRecapito
    valore: str
    referente_id: uuid.UUID | None = None
    principale: bool = False


class ReferenteCantiere(BaseModel):
    id: uuid.UUID
    nome: str | None = None
    cognome: str | None = None
    ruolo: str | None = None


class SoggettoCantiere(BaseModel):
    """Soggetto come lo vede il ruolo Cantiere: niente email, codici fiscali, note o agente."""

    id: uuid.UUID
    tipo: TipoSoggetto
    denominazione: str
    ragione_sociale: str | None = None
    nome: str | None = None
    cognome: str | None = None


class SoggettoCantiereDettaglio(SoggettoCantiere):
    # Niente indirizzi del cliente (decisione del 26/12/2026): il tecnico vede solo l'indirizzo del cantiere, in Cantieri.
    telefoni: list[TelefonoCantiere] = []
    referenti: list[ReferenteCantiere] = []


class FiltriSoggettiCantiere(BaseModel):
    testo: str | None = None
    limite: int = Field(default=50, ge=1, le=500)
    salta: int = Field(default=0, ge=0)


class FiltriSoggetti(BaseModel):
    testo: str | None = None
    tipo: TipoSoggetto | None = None
    ruolo: RuoloSoggetto | None = None
    stato: StatoSoggetto | None = StatoSoggetto.ATTIVO
    stato_validazione: StatoValidazione | None = None
    agente_id: uuid.UUID | None = None
    limite: int = Field(default=50, ge=1, le=500)
    salta: int = Field(default=0, ge=0)


class FiltriConversazioni(FiltriSoggetti):
    """Filtri dell'elenco delle conversazioni e della tabella dei contatti (specifica 01, §4)."""

    stato: StatoSoggetto | None = None  # vuoto: gli attivi, più gli archiviati che hanno riscritto
    canale: Canale | None = None
    da_rispondere: bool = False
    tutti: bool = False  # anche i soggetti senza contatti, in ordine di nome


# ---------- Validazione dei dati (specifica 01, sezione 11-bis) ----------


class DatiValidazione(BaseModel):
    stato: StatoValidazione
    nota: str | None = None
    duplicato_di_id: uuid.UUID | None = None  # obbligatorio con stato duplicato_rilevato


class DatiMessaggi(BaseModel):
    """Messaggi automatici ai privati: True segna ora, False toglie, None lascia com'è."""

    consenso: bool | None = None
    stop: bool | None = None


class PossibileDuplicato(BaseModel):
    soggetto: SoggettoInfo
    motivi: list[str]
    punteggio: float  # da 0 a 1: 1 = stessa partita IVA o codice fiscale


# ---------- Contatti (timeline) ----------


class NuovoContatto(BaseModel):
    """Dati per `registra_contatto`, usati da Integrazioni e dal gestionale.

    Se `soggetto_id` manca, il soggetto si cerca da `mittente` (telefono o email);
    se non si trova, il contatto finisce nella coda "da abbinare".
    `allegati` sono documenti già salvati in core.documenti.
    """

    canale: Canale
    direzione: Direzione | None = None
    data_ora: datetime
    soggetto_id: uuid.UUID | None = None
    referente_id: uuid.UUID | None = None
    operatore_id: uuid.UUID | None = None
    mittente: str | None = None
    nome_mittente: str | None = None  # come si presenta sul canale, es. nome del profilo WhatsApp
    oggetto: str | None = None
    testo: str | None = None
    durata_sec: int | None = Field(default=None, ge=0)
    esito: str | None = None
    id_esterno: str | None = None
    allegati: list[uuid.UUID] = []


class AllegatoInfo(BaseModel):
    documento_id: uuid.UUID
    nome_originale: str
    estensione: str
    dimensione: int
    stato_conversione: str
    pdf_id: uuid.UUID | None = None
    provenienza: str | None = None


class FotoSoggetto(BaseModel):
    """Foto o video del soggetto con la sua provenienza (es. "Scheda cliente", "WhatsApp", "Cantiere C-2026/004 · prima")."""

    documento: DocumentoInfo
    tipo: str  # "foto" o "video"
    provenienza: str


class ClienteConCoordinate(BaseModel):
    """Indirizzo con coordinate di un soggetto attivo, per proporre il cliente vicino sul telefono."""

    soggetto_id: uuid.UUID
    denominazione: str
    indirizzo_id: uuid.UUID
    tipo_indirizzo: TipoIndirizzo
    indirizzo: str
    lat: Decimal
    lng: Decimal


class ContattoInfo(BaseModel):
    id: uuid.UUID
    soggetto_id: uuid.UUID | None
    referente_id: uuid.UUID | None
    operatore_id: uuid.UUID | None
    canale: Canale
    direzione: Direzione | None
    data_ora: datetime
    oggetto: str | None
    testo: str | None
    durata_sec: int | None
    esito: str | None
    id_esterno: str | None
    mittente: str | None
    nome_mittente: str | None = None
    suggerito_id: uuid.UUID | None = None  # scheda che sembra la stessa persona, da confermare
    suggerito_nome: str | None = None
    appuntamento_id: uuid.UUID | None
    allegati: list[AllegatoInfo] = []
    collegamento: str | None = None  # pagina del gestionale da aprire (es. /cantieri/<id> per le voci di cantiere)


class UltimoContatto(BaseModel):
    """L'ultimo contatto di un soggetto, con il testo accorciato."""

    canale: Canale
    direzione: Direzione | None
    data_ora: datetime
    oggetto: str | None
    testo: str | None
    durata_sec: int | None
    esito: str | None


class ConversazioneInfo(BaseModel):
    soggetto: SoggettoInfo
    ultimo: UltimoContatto | None  # vuoto se il soggetto non ha contatti
    da_rispondere: bool
    telefono: str | None
    email: str | None
    comune: str | None


class ConteggiViste(BaseModel):
    """Quanti elementi ha ogni vista di Anagrafiche."""

    conversazioni: int
    da_rispondere: int
    da_abbinare: int  # mittenti diversi, non singoli messaggi
    canali: dict[Canale, int]
    contatti: int
    ruoli: dict[RuoloSoggetto, int]
    archiviati: int


class FinestraWhatsApp(BaseModel):
    """Un numero che ha scritto su WhatsApp e fino a quando gli si può rispondere con un testo libero (24 ore)."""

    numero: str
    referente_id: uuid.UUID | None = None
    scade_il: datetime
    aperta: bool
    ultimo_contatto_id: uuid.UUID  # ultimo WhatsApp scambiato con il numero, in entrata o in uscita
    da_rispondere: bool  # l'ultimo l'ha scritto il cliente


class NuovaRisposta(BaseModel):
    """Risposta WhatsApp scritta e inviata da una persona. Senza soggetto: numero non ancora abbinato."""

    numero: str
    testo: str = ""
    soggetto_id: uuid.UUID | None = None
    chiave: str = Field(min_length=8, max_length=100)  # la stessa chiave non invia due volte (doppio clic)


class NuovaEmail(BaseModel):
    """Email scritta in Anagrafiche e inviata dal CRM (sezione 5.10)."""

    soggetto_id: uuid.UUID
    destinatario: str
    oggetto: str = ""
    testo: str = ""
    chiave: str = Field(min_length=8, max_length=100)


class WhatsAppDaApp(BaseModel):
    """WhatsApp scritto nel CRM e mandato dall'app del telefono (sezione 5.10)."""

    numero: str
    testo: str = Field(min_length=1)
    chiave: str = Field(min_length=8, max_length=100)


class FiltriTimeline(BaseModel):
    canale: Canale | None = None
    direzione: Direzione | None = None
    dal: datetime | None = None
    al: datetime | None = None
    operatore_id: uuid.UUID | None = None
    piu_recenti_prima: bool = True
    limite: int = Field(default=100, ge=1, le=1000)
    salta: int = Field(default=0, ge=0)


class Abbinamento(BaseModel):
    soggetto_id: uuid.UUID
    referente_id: uuid.UUID | None = None
    salva_recapito: bool = False


class DatiMittente(BaseModel):
    """Chi ha scritto, ricavato dai suoi messaggi (specifica 01, sezione 5.8). Mai dati fiscali."""

    nome: str | None = None
    cognome: str | None = None
    ditta: str | None = None
    email: str | None = None
    telefono: str | None = None
    ruolo: RuoloSoggetto | None = None


class EsitoInserimento(BaseModel):
    """`soggetto_id`: la scheda a cui ora è collegato il contatto. Vuoto se resta da abbinare,
    con in `simili` le schede che potrebbero essere la stessa persona."""

    soggetto_id: uuid.UUID | None = None
    creato: bool = False
    simili: list[PossibileDuplicato] = []


class DatiAppuntamento(BaseModel):
    titolo: str
    inizio: datetime
    fine: datetime
    luogo: str | None = None
    partecipanti: list[uuid.UUID] = []


# ---------- Import da Excel ----------


class RigaDaControllare(BaseModel):
    """Riga del file da controllare a mano.

    `importata` dice se la riga è stata comunque salvata (es. senza un telefono non valido);
    `soggetto_id` è il soggetto creato o quello già esistente che sembra un doppione.
    """

    riga: int
    motivo: str
    importata: bool
    soggetto_id: uuid.UUID | None = None


class RisultatoImport(BaseModel):
    documento_id: uuid.UUID
    creati: int
    da_controllare: list[RigaDaControllare]
