"""Oggetti scambiati con gli altri moduli (PUBBLICO).

Contiene anche le interfacce dei servizi esterni (`conversioni`, `calendario_esterno`,
`messaggi`, `firma`): il Core le definisce, il modulo Integrazioni le implementa
e le registra con le funzioni `registra_*` di `app.core.service`.
"""

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field


class Ruolo(StrEnum):
    AMMINISTRATORE = "amministratore"
    UFFICIO = "ufficio"
    AGENTE = "agente"
    CANTIERE = "cantiere"


class StatoConversione(StrEnum):
    NESSUNA = "nessuna"
    IN_CORSO = "in_corso"
    RIUSCITA = "riuscita"
    NON_RIUSCITA = "non_riuscita"


class AzioneAudit(StrEnum):
    CREA = "crea"
    MODIFICA = "modifica"
    ARCHIVIA = "archivia"


# ---------- Utenti ----------


class UtenteInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    nome: str
    cognome: str
    ruolo: Ruolo
    telefono: str | None = None
    attivo: bool


class NuovoUtente(BaseModel):
    email: str
    password: str = Field(min_length=8)
    nome: str = ""
    cognome: str = ""
    ruolo: Ruolo
    telefono: str | None = None


class Credenziali(BaseModel):
    email: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    utente: UtenteInfo


# ---------- Documenti ----------


class DocumentoInfo(BaseModel):
    id: uuid.UUID
    nome_originale: str
    estensione: str
    mime: str
    dimensione: int
    sha256: str
    modulo: str
    riferimento_id: uuid.UUID | None
    origine_id: uuid.UUID | None
    stato_conversione: StatoConversione
    stato: str
    creato_il: datetime


# ---------- Calendario ----------


class NuovoAppuntamento(BaseModel):
    titolo: str
    inizio: datetime
    fine: datetime
    luogo: str | None = None
    descrizione: str | None = None
    partecipanti: list[uuid.UUID] = []
    modulo: str | None = None
    riferimento_id: uuid.UUID | None = None


class ModificaAppuntamento(BaseModel):
    titolo: str | None = None
    inizio: datetime | None = None
    fine: datetime | None = None
    luogo: str | None = None
    descrizione: str | None = None
    partecipanti: list[uuid.UUID] | None = None


class AppuntamentoInfo(BaseModel):
    id: uuid.UUID
    titolo: str
    inizio: datetime
    fine: datetime
    luogo: str | None
    descrizione: str | None
    organizzatore_id: uuid.UUID | None
    partecipanti: list[uuid.UUID]
    modulo: str | None
    riferimento_id: uuid.UUID | None
    stato: str
    origine: str
    id_esterno: str | None


class AppuntamentoEsterno(BaseModel):
    """Appuntamento arrivato da Outlook, registrato da Integrazioni."""

    id_esterno: str
    titolo: str
    inizio: datetime
    fine: datetime
    luogo: str | None = None
    descrizione: str | None = None
    organizzatore_id: uuid.UUID | None = None
    partecipanti: list[uuid.UUID] = []
    annullato: bool = False


# ---------- Messaggi e firma ----------


class CanaleMessaggio(StrEnum):
    EMAIL = "email"
    WHATSAPP = "whatsapp"


class StatoMessaggio(StrEnum):
    INVIATO = "inviato"
    CONSEGNATO = "consegnato"
    LETTO = "letto"
    ERRORE = "errore"


class SceltaMessaggio(BaseModel):
    """Risposta rapida offerta al cliente: pulsante o voce di elenco su WhatsApp, riga numerata per email."""

    titolo: str = Field(min_length=1, max_length=24)
    descrizione: str | None = Field(default=None, max_length=72)
    id: str | None = None  # se manca si usa il titolo


class RichiestaMessaggio(BaseModel):
    canale: CanaleMessaggio
    destinatario: str  # email, oppure cellulare in formato E.164
    oggetto: str | None = None
    testo: str = ""
    allegati: list[uuid.UUID] = []  # cor_doc_id
    modello_meta: str | None = None  # nome del modello WhatsApp approvato da Meta
    parametri_modello: list[str] = []
    modulo_origine: str
    riferimento_id: uuid.UUID | None = None
    chiave_idempotenza: str | None = None  # la stessa chiave non genera un secondo invio
    operatore_id: uuid.UUID | None = None  # utente che ha premuto Invia, se il messaggio lo scrive una persona
    scelte: list[SceltaMessaggio] = Field(default=[], max_length=10)
    scelte_pulsante: str | None = Field(default=None, max_length=20)  # testo del tasto che apre l'elenco, di base "Scegli"


class DocumentoPerBackup(BaseModel):
    id: uuid.UUID
    nome_originale: str
    percorso_relativo: str
    sha256: str
    dimensione: int
    creato_il: datetime


class EsitoPartitaIva(BaseModel):
    partita_iva: str
    paese: str = "IT"
    valida: bool
    nome: str | None = None
    indirizzo: str | None = None
    verificata_il: datetime


# ---------- Interfacce implementate da Integrazioni ----------


class ErroreConversione(Exception):
    pass


class Convertitore(Protocol):
    """core.conversioni: converte un file (es. DWG/DXF) in PDF.

    DEPRECATA il 04/12/2026: la conversione passa dalla coda di Integrazioni
    (evento core.documento_salvato -> documenti.leggi -> documenti.registra_conversione).
    """

    def converti_in_pdf(self, contenuto: bytes, estensione: str) -> bytes: ...


class CalendarioEsterno(Protocol):
    """core.calendario_esterno: sincronizza un appuntamento con il calendario Outlook dell'utente.

    Restituisce l'id dell'evento in Outlook.
    """

    def sincronizza(self, appuntamento: AppuntamentoInfo) -> str: ...


class Messaggi(Protocol):
    """core.messaggi: invio di email e WhatsApp."""

    def invia(
        self,
        canale: str,
        destinatario: str,
        oggetto: str | None,
        testo: str,
        allegati: list[uuid.UUID] | None = None,
    ) -> str: ...

    def invia_messaggio(self, richiesta: RichiestaMessaggio) -> str:
        """Registra e invia il messaggio; restituisce subito l'id dell'invio nel CRM (int_inv_id).
        L'id esterno e gli aggiornamenti di stato arrivano con l'evento core.messaggio_aggiornato."""
        ...


class ErroreModelloIA(Exception):
    """Il modello non ha risposto, o ha risposto fuori dallo schema richiesto."""


FORMATI_IMMAGINE_IA = ("image/jpeg", "image/png", "image/webp")
"""Tipi di immagine accettati da ModelloIA.genera_json_da_immagine."""

FORMATI_DOCUMENTI_IA = ("application/pdf",) + FORMATI_IMMAGINE_IA
"""Tipi di documento accettati da ModelloIA.genera_json_da_documenti."""


class DocumentoIA(BaseModel):
    """Un documento da far leggere al modello IA (PDF anche scansionato, oppure foto)."""

    contenuto: bytes
    tipo_mime: str
    nome: str = ""


class LivelloIA(StrEnum):
    """Quanto lavoro chiede la richiesta al modello IA (decisione 20 della specifica 00).

    - STANDARD: lettura di allegati, disegni e foto, controlli sui dati.
    - LEGGERO: lavori semplici e ripetitivi (es. abbinare una descrizione al codice giusto di un elenco),
      affidati a un modello più economico.
    """

    STANDARD = "standard"
    LEGGERO = "leggero"


class UsoIA(BaseModel):
    """Consumo di una chiamata al modello IA, restituito a chi lo chiede (parametro `uso`)."""

    modello: str | None = None
    token_entrata: int | None = None
    token_uscita: int | None = None
    costo_stimato: Decimal | None = None  # dollari USA, stima dal listino del fornitore


class ModelloIA(Protocol):
    """core.modello_ia: risposta di un modello di IA, validata contro uno schema JSON fisso.

    Parametri facoltativi comuni (decisione 20 della specifica 00):
    - `livello`: LivelloIA, di base STANDARD.
    - `uso`: se è una lista, chi implementa ci aggiunge un UsoIA per ogni chiamata fatta (anche se non riesce).
    Le `istruzioni` sono la parte fissa della richiesta: chi implementa può tenerle in memoria presso il
    fornitore tra una chiamata e l'altra, quindi vanno messe lì solo le parti che non cambiano.
    """

    def genera_json(
        self, istruzioni: str, testo: str, schema: dict, *,
        livello: LivelloIA = LivelloIA.STANDARD, uso: list[UsoIA] | None = None,
    ) -> dict:
        """Restituisce un oggetto conforme a `schema` (JSON Schema). Fuori schema: ErroreModelloIA."""
        ...

    def genera_json_da_immagine(
        self, istruzioni: str, immagine: bytes, tipo_mime: str, schema: dict, *,
        livello: LivelloIA = LivelloIA.STANDARD, uso: list[UsoIA] | None = None,
    ) -> dict:
        """Come genera_json, ma legge una sola immagine (es. foto di uno scontrino).

        `tipo_mime` tra FORMATI_IMMAGINE_IA, altrimenti ErroreModelloIA("formato non supportato").
        Immagine fino al limite file del Core (50 MB): chi implementa la riduce se serve
        e non la salva. Fuori schema: ErroreModelloIA."""
        ...

    def genera_json_da_documenti(
        self, istruzioni: str, documenti: list[DocumentoIA], schema: dict, *,
        testo: str | None = None, livello: LivelloIA = LivelloIA.STANDARD, uso: list[UsoIA] | None = None,
    ) -> dict:
        """Come genera_json, ma legge più documenti nella stessa richiesta (es. allegati di un preventivo).

        Ogni `tipo_mime` tra FORMATI_DOCUMENTI_IA: PDF anche di più pagine o scansionati, e foto.
        Formato non supportato: ErroreModelloIA("formato non supportato"). Chi implementa
        non salva i documenti. `testo` facoltativo: la parte che cambia da una chiamata all'altra
        (es. risposte dell'ufficio), letta dopo i documenti. Istruzioni e documenti possono restare in
        memoria presso il fornitore. Fuori schema: ErroreModelloIA."""
        ...


class AnteprimaDocumenti(Protocol):
    """core.anteprima_documenti: pagine di un PDF come immagini."""

    def pagina_come_immagine(self, contenuto_pdf: bytes, pagina: int, dpi: int = 150) -> bytes:
        """Restituisce la pagina `pagina` (contata da 1) del PDF come immagine PNG.

        PDF illeggibile o pagina inesistente: ValueError."""
        ...


class DatiAziendali(Protocol):
    """core.dati_aziendali: verifica dei dati di un'azienda (partita IVA su VIES)."""

    def verifica_partita_iva(self, partita_iva: str, paese: str = "IT") -> EsitoPartitaIva: ...


class PrecisionePosizione(StrEnum):
    CIVICO = "civico"
    VIA = "via"
    COMUNE = "comune"


class PosizioneTrovata(BaseModel):
    lat: Decimal = Field(max_digits=9, decimal_places=6)
    lng: Decimal = Field(max_digits=9, decimal_places=6)
    precisione: PrecisionePosizione


class ErroreMappe(Exception):
    """Servizio delle mappe non raggiungibile o in errore."""

    def __init__(self, messaggio: str, da_riprovare: bool = True) -> None:
        super().__init__(messaggio)
        self.da_riprovare = da_riprovare


class Mappe(Protocol):
    """core.mappe: coordinate di un indirizzo. None = indirizzo non trovato o incompleto."""

    def trova_posizione(
        self,
        via: str | None,
        cap: str | None,
        comune: str | None,
        provincia: str | None = None,
        nazione: str | None = None,
    ) -> PosizioneTrovata | None: ...
