"""Oggetti scambiati dal modulo Cantieri con le API e con gli altri moduli (PUBBLICO)."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

RAGGIO_PREDEFINITO_M = 300


class StatoCantiere(StrEnum):
    PIANIFICATO = "pianificato"
    APERTO = "aperto"
    SOSPESO = "sospeso"
    CHIUSO = "chiuso"
    ARCHIVIATO = "archiviato"


class ModoPresenza(StrEnum):
    PROPOSTO_VICINANZA = "proposto_vicinanza"
    SCELTO_A_MANO = "scelto_a_mano"
    INSERITO_UFFICIO = "inserito_ufficio"


class StatoPresenza(StrEnum):
    DA_CONFERMARE = "da_confermare"
    CONFERMATA = "confermata"
    CORRETTA = "corretta"


class TipoDiario(StrEnum):
    NOTA = "nota"
    FOTO = "foto"
    PROBLEMA = "problema"
    MATERIALE_MANCANTE = "materiale_mancante"
    FINE_LAVORI = "fine_lavori"


class FaseFoto(StrEnum):
    PRIMA = "prima"
    DURANTE = "durante"
    DOPO = "dopo"


class StatoScontrino(StrEnum):
    DA_LEGGERE = "da_leggere"
    DA_CONTROLLARE = "da_controllare"
    CONFERMATO = "confermato"
    SCARTATO = "scartato"


class EsitoLettura(StrEnum):
    SICURA = "sicura"
    DA_CONTROLLARE = "da_controllare"
    NON_RIUSCITA = "non_riuscita"
    NON_DISPONIBILE = "non_disponibile"


class CategoriaSpesa(StrEnum):
    """Stesse categorie dei costi di Commesse (il carburante è "trasporti")."""

    MATERIALI = "materiali"
    TRASPORTI = "trasporti"
    NOLEGGI = "noleggi"
    ALTRO = "altro"


class Pagamento(StrEnum):
    CONTANTI = "contanti"
    CARTA = "carta"
    ALTRO = "altro"


class Affidabilita(StrEnum):
    ALTA = "alta"
    MEDIA = "media"
    BASSA = "bassa"


# ---------- Cantieri ----------


class DatiCantiere(BaseModel):
    nome: str = Field(min_length=1)
    ana_sog_id: uuid.UUID | None = None
    ana_ind_id: uuid.UUID | None = None
    via: str | None = None
    cap: str | None = None
    comune: str | None = None
    provincia: str | None = None
    nazione: str | None = "IT"
    lat: Decimal | None = Field(default=None, ge=-90, le=90)
    lng: Decimal | None = Field(default=None, ge=-180, le=180)
    raggio_m: int = Field(default=RAGGIO_PREDEFINITO_M, ge=20, le=5000)
    data_inizio_prevista: date | None = None
    data_fine_prevista: date | None = None
    istruzioni_accesso: str | None = None
    note: str | None = None


class NuovoCantiere(DatiCantiere):
    com_com_id: uuid.UUID


class ModificaCantiere(BaseModel):
    """Solo i campi inviati vengono cambiati."""

    nome: str | None = Field(default=None, min_length=1)
    via: str | None = None
    cap: str | None = None
    comune: str | None = None
    provincia: str | None = None
    nazione: str | None = None
    lat: Decimal | None = Field(default=None, ge=-90, le=90)
    lng: Decimal | None = Field(default=None, ge=-180, le=180)
    raggio_m: int | None = Field(default=None, ge=20, le=5000)
    data_inizio_prevista: date | None = None
    data_fine_prevista: date | None = None
    istruzioni_accesso: str | None = None
    note: str | None = None


class CantiereInfo(DatiCantiere):
    id: uuid.UUID
    codice: str
    com_com_id: uuid.UUID
    stato: StatoCantiere
    aperto_il: datetime | None = None
    chiuso_il: datetime | None = None
    creato_il: datetime


class FiltriCantieri(BaseModel):
    testo: str | None = None
    stato: StatoCantiere | None = None
    comune: str | None = None
    limite: int = Field(default=100, ge=1, le=500)
    salta: int = Field(default=0, ge=0)


class CantiereApp(BaseModel):
    """Quello che l'app scarica per il riconoscimento per vicinanza: niente altro."""

    id: uuid.UUID
    codice: str
    nome: str
    indirizzo: str
    lat: Decimal
    lng: Decimal
    raggio_m: int
    pianificato_oggi: bool = False


class CommessaSenzaCantiere(BaseModel):
    com_com_id: uuid.UUID
    dati: dict


# ---------- Squadre e pianificazione ----------


class DatiSquadra(BaseModel):
    nome: str = Field(min_length=1)
    caposquadra_id: uuid.UUID | None = None
    note: str | None = None


class SquadraInfo(DatiSquadra):
    id: uuid.UUID
    stato: str
    membri: list[uuid.UUID] = []


class NuovoMembro(BaseModel):
    cor_ute_id: uuid.UUID
    dal: date | None = None


class DatiPianificazione(BaseModel):
    can_can_id: uuid.UUID
    can_squ_id: uuid.UUID | None = None
    cor_ute_id: uuid.UUID | None = None
    dal: date
    al: date
    note: str | None = None


class PianificazioneInfo(DatiPianificazione):
    id: uuid.UUID


# ---------- Presenze ----------


class PresenzaDaApp(BaseModel):
    """Inviata dall'app; l'id lo genera il telefono. Reinviarla non crea doppioni."""

    id: uuid.UUID
    can_can_id: uuid.UUID
    data: date
    ore: Decimal | None = Field(default=None, gt=0, le=24, decimal_places=2)
    arrivo_il: datetime | None = None
    modo: ModoPresenza = ModoPresenza.PROPOSTO_VICINANZA
    distanza_m: int | None = Field(default=None, ge=0)
    note: str | None = None
    # Il caposquadra può registrare per un ragazzo della sua squadra senza telefono.
    per_cor_ute_id: uuid.UUID | None = None


class PresenzaDaUfficio(BaseModel):
    can_can_id: uuid.UUID
    cor_ute_id: uuid.UUID
    data: date
    ore: Decimal = Field(gt=0, le=24, decimal_places=2)
    note: str | None = None


class CorrezioneOre(BaseModel):
    ore: Decimal = Field(ge=0, le=24, decimal_places=2)
    note: str | None = None


class ConfermaPresenza(BaseModel):
    ore: Decimal | None = Field(default=None, gt=0, le=24, decimal_places=2)


class PresenzaInfo(BaseModel):
    id: uuid.UUID
    can_can_id: uuid.UUID
    cor_ute_id: uuid.UUID
    registrata_da_cor_ute_id: uuid.UUID | None
    data: date
    arrivo_il: datetime | None
    ore: Decimal | None
    modo: ModoPresenza
    distanza_m: int | None
    stato: StatoPresenza
    note: str | None
    sincronizzata_il: datetime | None


class FiltriPresenze(BaseModel):
    can_can_id: uuid.UUID | None = None
    cor_ute_id: uuid.UUID | None = None
    stato: StatoPresenza | None = None
    dal: date | None = None
    al: date | None = None
    limite: int = Field(default=200, ge=1, le=1000)
    salta: int = Field(default=0, ge=0)


class OreCommessa(BaseModel):
    com_com_id: uuid.UUID
    can_can_id: uuid.UUID | None
    ore: Decimal
    per_persona: dict[uuid.UUID, Decimal]


# ---------- Diario ----------


class VoceDiarioDaApp(BaseModel):
    id: uuid.UUID
    can_can_id: uuid.UUID
    data_ora: datetime
    tipo: TipoDiario
    fase: FaseFoto | None = None
    testo: str | None = None


class VoceDiarioInfo(VoceDiarioDaApp):
    model_config = ConfigDict(from_attributes=True)

    cor_ute_id: uuid.UUID
    documenti: list[uuid.UUID] = []
    sincronizzata_il: datetime | None = None


# ---------- Scontrini ----------


class LetturaScontrino(BaseModel):
    """Campi chiesti al modello IA (schema JSON fisso). Ogni campo può mancare."""

    data: date | None = None
    fornitore: str | None = None
    fornitore_partita_iva: str | None = None
    numero: str | None = None
    totale: Decimal | None = None
    imponibile: Decimal | None = None
    iva: Decimal | None = None
    pagamento: Pagamento | None = None
    descrizione: str | None = None
    categoria: CategoriaSpesa | None = None
    affidabilita: Affidabilita = Affidabilita.BASSA


class CorrezioneScontrino(BaseModel):
    """Campi corretti dall'ufficio: solo quelli inviati cambiano."""

    data: date | None = None
    fornitore: str | None = None
    fornitore_partita_iva: str | None = None
    numero: str | None = None
    totale: Decimal | None = Field(default=None, ge=0)
    imponibile: Decimal | None = Field(default=None, ge=0)
    iva: Decimal | None = Field(default=None, ge=0)
    pagamento: Pagamento | None = None
    descrizione: str | None = None
    categoria: CategoriaSpesa | None = None
    note: str | None = None


class ScontrinoInfo(BaseModel):
    id: uuid.UUID
    can_can_id: uuid.UUID
    com_com_id: uuid.UUID
    cor_ute_id: uuid.UUID
    cor_doc_id: uuid.UUID
    caricato_il: datetime
    stato: StatoScontrino
    data: date | None
    fornitore: str | None
    fornitore_partita_iva: str | None
    fornitore_ana_sog_id: uuid.UUID | None
    numero: str | None
    totale: Decimal | None
    imponibile: Decimal | None
    iva: Decimal | None
    pagamento: str | None
    descrizione: str | None
    categoria: str | None
    lettura_affidabilita: str | None
    letto_il: datetime | None
    esito_lettura: EsitoLettura | None
    motivi_controllo: list[str]
    confermato_il: datetime | None
    confermato_da_cor_ute_id: uuid.UUID | None
    note: str | None


class FiltriScontrini(BaseModel):
    can_can_id: uuid.UUID | None = None
    com_com_id: uuid.UUID | None = None
    stato: StatoScontrino | None = None
    limite: int = Field(default=100, ge=1, le=500)
    salta: int = Field(default=0, ge=0)
