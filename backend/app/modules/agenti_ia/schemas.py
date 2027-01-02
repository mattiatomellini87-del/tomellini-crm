"""Oggetti pubblici del modulo Agenti IA (PUBBLICO)."""

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.anagrafiche.schemas import DatiMittente


class Agente(StrEnum):
    DATA_QUALITY_ANAGRAFICHE = "data_quality_anagrafiche"


class StatoEsecuzione(StrEnum):
    IN_CORSO = "in_corso"
    COMPLETATA = "completata"
    ERRORE = "errore"


class FonteModifica(StrEnum):
    CALCOLO = "calcolo"
    VIES = "vies"
    IA = "ia"


class StatoModifica(StrEnum):
    APPLICATA = "applicata"
    DA_CONFERMARE = "da_confermare"
    CONFERMATA = "confermata"
    RIFIUTATA = "rifiutata"


class StatoDuplicato(StrEnum):
    DA_VALUTARE = "da_valutare"
    CONFERMATO = "confermato"
    ESCLUSO = "escluso"


class EsecuzioneInfo(BaseModel):
    id: uuid.UUID
    agente: str
    modulo: str
    riferimento_id: uuid.UUID
    stato: StatoEsecuzione
    esito: str | None = None
    log: str | None = None
    uscita: dict | None = None
    modello: str | None = None
    durata_ms: int | None = None
    errore: str | None = None
    creato_il: datetime


class ModificaInfo(BaseModel):
    id: uuid.UUID
    esecuzione_id: uuid.UUID
    agente: str
    modulo: str
    riferimento_id: uuid.UUID
    campo: str
    valore_prima: str | None = None
    valore_nuovo: str | None = None
    fonte: FonteModifica
    certezza: int | None = None
    stato: StatoModifica
    deciso_da: uuid.UUID | None = None
    deciso_il: datetime | None = None
    creato_il: datetime


class DuplicatoInfo(BaseModel):
    id: uuid.UUID
    esecuzione_id: uuid.UUID
    riferimento_id: uuid.UUID
    simile_riferimento_id: uuid.UUID
    motivo: str | None = None
    punteggio: int
    certo: bool
    stato: StatoDuplicato
    deciso_da: uuid.UUID | None = None
    creato_il: datetime


class ProposteDaConfermare(BaseModel):
    modifiche: list[ModificaInfo] = []
    duplicati: list[DuplicatoInfo] = []


class RichiestaRilancio(BaseModel):
    agente: Agente = Agente.DATA_QUALITY_ANAGRAFICHE
    riferimento_id: uuid.UUID


class TempoRiferimentoInfo(BaseModel):
    """Ore tipiche per unità di prodotto (tabella tempi_riferimento)."""

    id: uuid.UUID
    categoria: str
    descrizione: str
    unita: str
    ore_officina: Decimal
    ore_cantiere: Decimal
    fonte: str
    riferimento: str | None = None
    campioni: int
    stato: str


class StimaRicontrollo(BaseModel):
    agente: Agente
    schede: int
    costo_stimato_euro: float = Field(description="Stima indicativa del costo del modello IA")


# ---------- Risposta del modello IA per l'agente Data Quality (specifica 08, §4.1) ----------


class PropostaIA(BaseModel):
    campo: str
    valore: str
    certezza: int = Field(ge=0, le=100)
    spiegazione: str | None = None


class DuplicatoIA(BaseModel):
    soggetto_id: uuid.UUID
    certezza: int = Field(ge=0, le=100)
    motivo: str | None = None


class RispostaDataQuality(BaseModel):
    esito: str
    certezza_esito: int = Field(ge=0, le=100)
    motivo: str
    proposte: list[PropostaIA] = []
    duplicati: list[DuplicatoIA] = []


SCHEMA_RISPOSTA_DATA_QUALITY: dict = {
    "type": "object",
    "additionalProperties": False,
    "required": ["esito", "certezza_esito", "motivo", "proposte", "duplicati"],
    "properties": {
        "esito": {"type": "string", "enum": ["verificato", "duplicato_rilevato", "richiede_revisione"]},
        "certezza_esito": {"type": "integer", "minimum": 0, "maximum": 100},
        "motivo": {"type": "string"},
        "proposte": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["campo", "valore", "certezza", "spiegazione"],
                "properties": {
                    "campo": {"type": "string", "enum": ["ragione_sociale", "nome", "cognome"]},
                    "valore": {"type": "string"},
                    "certezza": {"type": "integer", "minimum": 0, "maximum": 100},
                    "spiegazione": {"type": "string"},
                },
            },
        },
        "duplicati": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["soggetto_id", "certezza", "motivo"],
                "properties": {
                    "soggetto_id": {"type": "string"},
                    "certezza": {"type": "integer", "minimum": 0, "maximum": 100},
                    "motivo": {"type": "string"},
                },
            },
        },
    },
}


# ---------- Bozza di risposta (specifica 08, §4.4) ----------


class EsitoBozza(StrEnum):
    BOZZA = "bozza"
    NON_SICURA = "non_sicura"  # l'IA non ha capito cosa vuole il cliente
    NON_SERVE = "non_serve"  # abbiamo già risposto, o sono passate 24 ore
    NON_DISPONIBILE = "non_disponibile"  # modello IA spento o in errore


class RichiestaBozza(BaseModel):
    """Il soggetto, oppure solo il numero se non è ancora abbinato."""

    numero: str
    soggetto_id: uuid.UUID | None = None
    rifai: bool = False
    istruzioni: str | None = Field(default=None, max_length=1000)
    bozza_attuale: str | None = Field(default=None, max_length=4096)


class BozzaRispostaInfo(BaseModel):
    esecuzione_id: uuid.UUID | None = None
    esito: EsitoBozza
    testo: str = ""
    motivo: str = ""
    telefonare: bool = False
    riusata: bool = False


class RispostaBozzaIA(BaseModel):
    esito: EsitoBozza
    testo: str
    motivo: str
    telefonare: bool


SCHEMA_BOZZA_RISPOSTA: dict = {
    "type": "object",
    "additionalProperties": False,
    "required": ["esito", "testo", "motivo", "telefonare"],
    "properties": {
        "esito": {"type": "string", "enum": ["bozza", "non_sicura"]},
        "testo": {"type": "string"},
        "motivo": {"type": "string"},
        "telefonare": {"type": "boolean"},
    },
}


# ---------- Contatti automatici (specifica 08, §4.5) ----------


class EsitoContatti(StrEnum):
    CREATO = "creato"
    COMPLETATO = "completato"  # aggiunti dati mancanti a una scheda esistente
    ABBINATO = "abbinato"
    SUGGERITO = "suggerito"  # forse è già in anagrafica: decide l'operatore
    PROPOSTO = "proposto"  # dati non sicuri: scheda già compilata, da confermare
    NIENTE = "niente"


class SchedaProposta(BaseModel):
    """Scheda già compilata di chi ha scritto, da confermare. `da_controllare`: i campi poco sicuri."""

    esecuzione_id: uuid.UUID
    dati: DatiMittente
    da_controllare: list[str] = []


class ConfermaScheda(DatiMittente):
    """I dati visti e corretti dall'operatore. `persona_nuova`: crea anche se c'è una scheda simile."""

    persona_nuova: bool = False


class EsitoScheda(BaseModel):
    """`soggetto_id` vuoto: c'è una scheda simile, `simile` è il suo nome."""

    soggetto_id: uuid.UUID | None = None
    simile: str | None = None


class RispostaContattiIA(BaseModel):
    nome: str
    cognome: str
    certezza_nome: int = Field(ge=0, le=100)
    ditta: str
    certezza_ditta: int = Field(ge=0, le=100)
    email: str
    certezza_email: int = Field(ge=0, le=100)
    telefono: str
    certezza_telefono: int = Field(ge=0, le=100)
    ruolo: Literal["", "potenziale", "fornitore", "progettista", "altro"]
    certezza_ruolo: int = Field(ge=0, le=100)
    automatico: bool


_CERTEZZA = {"type": "integer", "minimum": 0, "maximum": 100}
SCHEMA_CONTATTI_AUTOMATICI: dict = {
    "type": "object",
    "additionalProperties": False,
    "required": ["nome", "cognome", "certezza_nome", "ditta", "certezza_ditta", "email", "certezza_email",
                 "telefono", "certezza_telefono", "ruolo", "certezza_ruolo", "automatico"],
    "properties": {
        "nome": {"type": "string"},
        "cognome": {"type": "string"},
        "certezza_nome": _CERTEZZA,
        "ditta": {"type": "string"},
        "certezza_ditta": _CERTEZZA,
        "email": {"type": "string"},
        "certezza_email": _CERTEZZA,
        "telefono": {"type": "string"},
        "certezza_telefono": _CERTEZZA,
        "ruolo": {"type": "string", "enum": ["", "potenziale", "fornitore", "progettista", "altro"]},
        "certezza_ruolo": _CERTEZZA,
        "automatico": {"type": "boolean"},
    },
}


# ---------- Prima risposta ai clienti privati (specifica 08, §4.6) ----------


class Lavoro(StrEnum):
    FINESTRE_PORTE = "finestre_porte"
    RINGHIERE = "ringhiere"
    INFERRIATE = "inferriate"
    SCURI = "scuri"
    ALTRO = "altro"


class PassoPercorso(StrEnum):
    ATTESA = "attesa"  # ha scritto, non abbiamo ancora risposto
    SALUTO = "saluto"  # gli abbiamo chiesto casa o azienda e quale lavoro
    DOMANDE = "domande"
    MISURE = "misure"  # gli abbiamo chiesto le misure che mancavano
    CONCLUSO = "concluso"
    UFFICIO = "ufficio"  # ci pensa una persona


PASSI_APERTI = {PassoPercorso.ATTESA, PassoPercorso.SALUTO, PassoPercorso.DOMANDE, PassoPercorso.MISURE}


class StatoBozzaPreventivo(StrEnum):
    ATTESA_SCHEDA = "attesa_scheda"  # il numero non è ancora abbinato a una scheda
    RICHIESTA = "richiesta"
    CREATA = "creata"
    ERRORE = "errore"


class LetturaRichiestaIA(BaseModel):
    """Cosa c'è scritto nei messaggi del cliente. Cosa fare lo decide il codice."""

    richiesta: Literal["preventivo", "altro", "non_chiara"]
    cliente: Literal["casa", "azienda", "non_detto"]
    lavoro: Lavoro | Literal["non_detto"]
    misure: bool
    domanda: bool
    persona: bool
    basta_messaggi: bool
    riassunto: str


SCHEMA_LETTURA_RICHIESTA: dict = {
    "type": "object",
    "additionalProperties": False,
    "required": ["richiesta", "cliente", "lavoro", "misure", "domanda", "persona", "basta_messaggi", "riassunto"],
    "properties": {
        "richiesta": {"type": "string", "enum": ["preventivo", "altro", "non_chiara"]},
        "cliente": {"type": "string", "enum": ["casa", "azienda", "non_detto"]},
        "lavoro": {"type": "string", "enum": [*(x.value for x in Lavoro), "non_detto"]},
        "misure": {"type": "boolean"},
        "domanda": {"type": "boolean"},
        "persona": {"type": "boolean"},
        "basta_messaggi": {"type": "boolean"},
        "riassunto": {"type": "string"},
    },
}


class RispostaPronta(BaseModel):
    """Testo preparato dal CRM, che una persona invia da WhatsApp."""

    passo: PassoPercorso
    canale: str
    testo: str
    preparata_il: datetime


class RispostaInviata(BaseModel):
    """`passo` è quello della bozza aperta: se nel frattempo la bozza è cambiata si sa comunque cosa è partito."""

    passo: PassoPercorso
    testo: str = Field(min_length=1, max_length=4096)


class PercorsoInfo(BaseModel):
    id: uuid.UUID
    numero: str
    soggetto_id: uuid.UUID | None = None
    cliente: str | None = None  # nome della scheda
    passo: PassoPercorso
    motivo: str | None = None
    lavoro: Lavoro | None = None
    riassunto: str | None = None
    bozza_stato: StatoBozzaPreventivo | None = None
    bozza_errore: str | None = None
    preventivo_id: uuid.UUID | None = None
    risposta: RispostaPronta | None = None
    creato_il: datetime


class ImpostazioniAgenti(BaseModel):
    prima_risposta_attiva: bool = False
