"""Oggetti pubblici del modulo Commesse (PUBBLICO): usati dalle API e dagli altri moduli.

Importi in euro al netto dell'IVA. Specifica: docs/specifiche/05-commesse.md.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field


class StatoCommessa(StrEnum):
    APERTA = "aperta"
    DA_FINIRE = "da_finire"
    CHIUSA = "chiusa"
    ARCHIVIATA = "archiviata"


# Commesse su cui si lavora ancora (usate da Cantieri per collegare il cantiere).
STATI_APERTI = (StatoCommessa.APERTA, StatoCommessa.DA_FINIRE)


class StatoMancanza(StrEnum):
    DA_FARE = "da_fare"
    FATTA = "fatta"
    ANNULLATA = "annullata"


class CategoriaCosto(StrEnum):
    ORE_OFFICINA = "ore_officina"
    ORE_CANTIERE = "ore_cantiere"
    MATERIALI = "materiali"
    SUBAPPALTO = "subappalto"
    TRASPORTI = "trasporti"
    NOLEGGI = "noleggi"
    ALTRO = "altro"



CATEGORIE_ORE = (CategoriaCosto.ORE_OFFICINA, CategoriaCosto.ORE_CANTIERE)


class FontePrezzo(StrEnum):
    TARIFFA_ORARIA = "tariffa_oraria"
    PREZZARIO_REGIONALE = "prezzario_regionale"
    OFFERTA_FORNITORE = "offerta_fornitore"
    MANUALE = "manuale"


class FonteCosto(StrEnum):
    MANUALE = "manuale"
    CANTIERI = "cantieri"


class StatoRiga(StrEnum):
    VALIDO = "valido"
    ANNULLATO = "annullato"


class TipoRicavo(StrEnum):
    CONTRATTO = "contratto"
    VARIANTE = "variante"


class CategoriaDocumento(StrEnum):
    ACCETTAZIONE_CLIENTE = "accettazione_cliente"
    PROGETTO = "progetto"
    ORDINE_FORNITORE = "ordine_fornitore"
    DDT = "ddt"
    FATTURA = "fattura"
    VERBALE = "verbale"
    FOTO = "foto"
    ALTRO = "altro"


# Specifica 05, 4.5: i tecnici vedono sempre i disegni e mai questi documenti.
CATEGORIE_SEMPRE_TECNICI = (CategoriaDocumento.PROGETTO,)
CATEGORIE_MAI_TECNICI = (
    CategoriaDocumento.FATTURA,
    CategoriaDocumento.ORDINE_FORNITORE,
    CategoriaDocumento.ACCETTAZIONE_CLIENTE,
)


# ---------- Commessa ----------


class PreventivoFirmato(BaseModel):
    """Dati dell'evento preventivi.preventivo_firmato (specifica 04, sezione 7)."""

    pre_pre_id: uuid.UUID
    pre_ver_id: uuid.UUID | None = None
    ana_sog_id: uuid.UUID
    age_age_id: uuid.UUID | None = None
    variante_di_pre_pre_id: uuid.UUID | None = None
    metodo: str | None = None
    totale_imponibile: Decimal
    totale: Decimal | None = None
    cor_doc_id: uuid.UUID | None = None
    data_accettazione: date | None = None  # se manca: oggi (ora italiana)
    titolo: str | None = None  # oggetto del preventivo
    ana_ind_id: uuid.UUID | None = None  # indirizzo dei lavori del preventivo (28/12/2026)


class CommessaInfo(BaseModel):
    id: uuid.UUID
    numero: str
    titolo: str
    cliente_id: uuid.UUID
    indirizzo_id: uuid.UUID | None
    preventivo_id: uuid.UUID
    versione_id: uuid.UUID | None
    metodo_accettazione: str | None
    responsabile_id: uuid.UUID | None
    stato: StatoCommessa
    data_accettazione: date
    data_chiusura: date | None
    importo_contratto: Decimal
    note: str | None
    pronta_il: datetime | None = None
    pronta_da: uuid.UUID | None = None
    creato_il: datetime
    modificato_il: datetime


class ModificaCommessa(BaseModel):
    """Campi modificabili dall'ufficio. Solo i campi inviati vengono cambiati."""

    titolo: str | None = Field(default=None, min_length=1)
    indirizzo_id: uuid.UUID | None = None
    responsabile_id: uuid.UUID | None = None
    note: str | None = None


class FiltriCommesse(BaseModel):
    testo: str | None = None  # numero o titolo
    stato: StatoCommessa | None = None
    cliente_id: uuid.UUID | None = None
    responsabile_id: uuid.UUID | None = None
    dal: date | None = None  # data di accettazione
    al: date | None = None
    limite: int = Field(default=100, ge=1, le=1000)
    salta: int = Field(default=0, ge=0)


# ---------- Cose da finire ----------


class NuovaMancanza(BaseModel):
    descrizione: str = Field(min_length=1)
    contatto_id: uuid.UUID | None = None  # telefonata, email o WhatsApp del cliente (timeline di Anagrafiche)


class MancanzaInfo(BaseModel):
    id: uuid.UUID
    commessa_id: uuid.UUID
    descrizione: str
    contatto_id: uuid.UUID | None
    stato: StatoMancanza
    fatta_il: date | None
    creato_il: datetime


# ---------- Costi e ricavi ----------


class NuovoCosto(BaseModel):
    """Una riga di costo. Per le ore, se manca il prezzo si usa la tariffa della commessa.

    `importo` si calcola da quantità × prezzo unitario; si indica a mano solo se mancano.
    """

    categoria: CategoriaCosto
    descrizione: str | None = None
    data: date
    quantita: Decimal | None = None
    unita: str | None = None
    prezzo_unitario: Decimal | None = None
    importo: Decimal | None = None
    fonte_prezzo: FontePrezzo | None = None
    riferimento_prezzo: str | None = None
    contatto_id: uuid.UUID | None = None  # email del fornitore con il prezzo
    fornitore_id: uuid.UUID | None = None
    documento_id: uuid.UUID | None = None
    fonte: FonteCosto = FonteCosto.MANUALE
    id_esterno: str | None = None  # id dell'evento di origine: evita doppioni


class CostoInfo(BaseModel):
    id: uuid.UUID
    commessa_id: uuid.UUID
    categoria: CategoriaCosto
    descrizione: str | None
    data: date
    quantita: Decimal | None
    unita: str | None
    prezzo_unitario: Decimal | None
    importo: Decimal
    fonte_prezzo: FontePrezzo
    riferimento_prezzo: str | None
    contatto_id: uuid.UUID | None
    fornitore_id: uuid.UUID | None
    documento_id: uuid.UUID | None
    fonte: FonteCosto
    id_esterno: str | None
    stato: StatoRiga
    creato_il: datetime


class RicavoInfo(BaseModel):
    id: uuid.UUID
    commessa_id: uuid.UUID
    tipo: TipoRicavo
    descrizione: str | None
    data: date
    importo: Decimal
    preventivo_id: uuid.UUID | None
    stato: StatoRiga
    creato_il: datetime


# ---------- Documenti ----------


class DocumentoCommessaInfo(BaseModel):
    id: uuid.UUID
    commessa_id: uuid.UUID
    documento_id: uuid.UUID
    categoria: CategoriaDocumento
    nome_originale: str | None = None
    visibile_tecnici: bool = False
    creato_il: datetime


class VisibileTecnici(BaseModel):
    visibile: bool


# ---------- Economia ----------


class ParametriEconomici(BaseModel):
    """Tariffe e percentuali in vigore. Usate dall'agente IA di controllo economico (specifica 08, §4.2)."""

    tariffa_officina: Decimal
    tariffa_cantiere: Decimal
    perc_costi_generali: Decimal
    perc_utile_target: Decimal
    personalizzati: bool = False  # True se la commessa ha almeno un valore diverso da quelli generali


class ModificaParametri(BaseModel):
    """Per le impostazioni generali: i valori inviati sostituiscono quelli attuali.
    Per una commessa: un valore None toglie l'eccezione e torna al valore generale."""

    tariffa_officina: Decimal | None = Field(default=None, ge=0)
    tariffa_cantiere: Decimal | None = Field(default=None, ge=0)
    perc_costi_generali: Decimal | None = Field(default=None, ge=0, le=100)
    perc_utile_target: Decimal | None = Field(default=None, ge=0, le=100)


class RiepilogoEconomico(BaseModel):
    commessa_id: uuid.UUID
    ricavi_contratto: Decimal
    ricavi_varianti: Decimal
    ricavi_totali: Decimal
    costi_per_categoria: dict[CategoriaCosto, Decimal]
    ore_per_categoria: dict[CategoriaCosto, Decimal]
    costi_totali: Decimal
    margine: Decimal
    margine_perc: Decimal | None  # sul ricavo totale; None se non ci sono ricavi


class CommessaDettaglio(CommessaInfo):
    mancanze: list[MancanzaInfo] = []
    costi: list[CostoInfo] = []
    ricavi: list[RicavoInfo] = []
    documenti: list[DocumentoCommessaInfo] = []
    riepilogo: RiepilogoEconomico
    parametri: ParametriEconomici
    proponi_chiusura: bool = False  # tutte le cose da finire sono fatte


class FiltriStorico(BaseModel):
    cliente_id: uuid.UUID | None = None
    dal: date | None = None  # data di chiusura
    al: date | None = None
    limite: int = Field(default=200, ge=1, le=1000)


class CommessaChiusa(BaseModel):
    """Commessa chiusa con i suoi numeri, per le medie dell'agente di controllo economico."""

    commessa: CommessaInfo
    riepilogo: RiepilogoEconomico
