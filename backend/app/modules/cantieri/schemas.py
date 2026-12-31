"""Oggetti scambiati dal modulo Cantieri con le API e con gli altri moduli (PUBBLICO)."""

import uuid
from datetime import date, datetime, time
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

RAGGIO_PREDEFINITO_M = 300
ORA_INIZIO_PREDEFINITA = time(8, 0)
ORA_FINE_PREDEFINITA = time(17, 0)


def _mezzora(v: Decimal | None) -> Decimal | None:
    """Le ore si inseriscono a passi di mezz'ora (decisione di Mattia, 26/12/2026)."""
    if v is not None and (v * 2) % 1 != 0:
        raise ValueError("Le ore vanno inserite a passi di mezz'ora (es. 7,5)")
    return v


Mezzora = AfterValidator(_mezzora)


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
    cliente: str | None = None
    commessa_numero: str | None = None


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


class ModificaSquadra(BaseModel):
    """Solo i campi inviati vengono cambiati. sciolta=True mette da parte la squadra (non si cancella)."""

    nome: str | None = Field(default=None, min_length=1)
    caposquadra_id: uuid.UUID | None = None
    note: str | None = None
    sciolta: bool | None = None


class DatiPianificazione(BaseModel):
    """Un'uscita: una squadra e/o tecnici singoli su un cantiere, dal giorno al giorno."""

    can_can_id: uuid.UUID
    can_squ_id: uuid.UUID | None = None
    cor_ute_id: uuid.UUID | None = None
    tecnici: list[uuid.UUID] = []
    dal: date
    al: date
    ora_inizio: time = ORA_INIZIO_PREDEFINITA
    ora_fine: time = ORA_FINE_PREDEFINITA
    nota_evidenza: str | None = None
    note: str | None = None  # DEPRECATA dal 26/12/2026


class ModificaPianificazione(BaseModel):
    can_can_id: uuid.UUID | None = None
    can_squ_id: uuid.UUID | None = None
    tecnici: list[uuid.UUID] | None = None
    dal: date | None = None
    al: date | None = None
    ora_inizio: time | None = None
    ora_fine: time | None = None
    nota_evidenza: str | None = None


class PianificazioneInfo(DatiPianificazione):
    id: uuid.UUID
    persone: list[uuid.UUID] = []  # tecnici effettivi: membri della squadra + tecnici singoli
    cantiere_codice: str | None = None
    cantiere_nome: str | None = None
    indirizzo: str | None = None
    lat: Decimal | None = None
    lng: Decimal | None = None
    cor_cal_id: uuid.UUID | None = None
    annullata_il: datetime | None = None
    caposquadra_id: uuid.UUID | None = None  # può inserire le ore dei colleghi della squadra


# ---------- Presenze ----------


class PresenzaDaApp(BaseModel):
    """Inviata dall'app; l'id lo genera il telefono. Reinviarla non crea doppioni."""

    id: uuid.UUID
    can_can_id: uuid.UUID
    data: date
    ore: Annotated[Decimal | None, Field(default=None, gt=0, le=24, decimal_places=2), Mezzora] = None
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
    ore: Annotated[Decimal, Field(gt=0, le=24, decimal_places=2), Mezzora]
    note: str | None = None


class CorrezioneOre(BaseModel):
    ore: Annotated[Decimal, Field(ge=0, le=24, decimal_places=2), Mezzora]
    note: str | None = None


class ConfermaPresenza(BaseModel):
    ore: Annotated[Decimal | None, Field(default=None, gt=0, le=24, decimal_places=2), Mezzora] = None


class MotivoNonLavorato(StrEnum):
    FERIE = "ferie"
    MALATTIA = "malattia"
    PROGRAMMA_CAMBIATO = "programma_cambiato"
    ALTRO = "altro"


class NonLavorato(BaseModel):
    """Il tecnico dichiara che in un giorno pianificato non ha lavorato: il promemoria non lo chiede più."""

    id: uuid.UUID
    can_can_id: uuid.UUID
    data: date
    motivo: MotivoNonLavorato
    note: str | None = None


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
    non_lavorato: bool = False
    motivo_non_lavorato: str | None = None
    nota_fatta_il: datetime | None = None
    nota_fatta_da: uuid.UUID | None = None
    cor_cal_id: uuid.UUID | None = None
    com_man_id: uuid.UUID | None = None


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


class FotoDaSalvare(BaseModel):
    """Una foto o un video di "Foto e video". L'id lo genera il telefono: reinviarla non crea doppioni."""

    id: uuid.UUID
    can_can_id: uuid.UUID | None = None
    ana_sog_id: uuid.UUID | None = None  # solo senza cantiere: la foto va nella scheda del cliente
    fase: FaseFoto | None = None
    scattata_il: datetime | None = None
    testo: str | None = None
    # "Più tardi" (solo ufficio e amministratore): né cantiere né cliente; il luogo resta per sistemarla dopo.
    piu_tardi: bool = False
    lat: Decimal | None = Field(default=None, ge=-90, le=90)
    lng: Decimal | None = Field(default=None, ge=-180, le=180)


class FotoDaCollegareInfo(BaseModel):
    id: uuid.UUID
    documento_id: uuid.UUID
    cor_ute_id: uuid.UUID
    scattata_il: datetime
    lat: Decimal | None = None
    lng: Decimal | None = None
    tipo: str
    stato: str  # da_collegare, collegata, scartata
    can_can_id: uuid.UUID | None = None
    ana_sog_id: uuid.UUID | None = None


class CollegaFoto(BaseModel):
    can_can_id: uuid.UUID | None = None
    ana_sog_id: uuid.UUID | None = None
    fase: FaseFoto | None = None


class FotoSalvata(BaseModel):
    documento_id: uuid.UUID
    can_can_id: uuid.UUID | None
    ana_sog_id: uuid.UUID | None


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


# ---------- Telefono del tecnico ----------


class GiornoMancante(BaseModel):
    """Giorno passato in cui il tecnico era pianificato e non ha né ore né "non ho lavorato"."""

    data: date
    cor_ute_id: uuid.UUID
    can_can_id: uuid.UUID
    cantiere_codice: str
    cantiere_nome: str
    pianificazione_id: uuid.UUID


# ---------- Lavori non in elenco ----------


class StatoLavoroManuale(StrEnum):
    DA_COLLEGARE = "da_collegare"
    COLLEGATO = "collegato"
    A_SE = "a_se"
    SCARTATO = "scartato"


class LavoroManualeDaApp(BaseModel):
    id: uuid.UUID
    data: date
    ore: Annotated[Decimal, Field(gt=0, le=24, decimal_places=2), Mezzora]
    cliente: str | None = None
    luogo: str | None = None
    descrizione: str | None = None
    note: str | None = None


class LavoroManualeInfo(LavoroManualeDaApp):
    cor_ute_id: uuid.UUID
    stato: StatoLavoroManuale
    motivo_scarto: str | None = None
    can_prs_id: uuid.UUID | None = None
    nota_fatta_il: datetime | None = None
    nota_fatta_da: uuid.UUID | None = None
    cor_cal_id: uuid.UUID | None = None
    com_man_id: uuid.UUID | None = None
    creato_il: datetime


class CollegaLavoro(BaseModel):
    can_can_id: uuid.UUID


# ---------- Note dei tecnici: restano "da fare" finché l'ufficio non preme Fatta ----------


class TipoNota(StrEnum):
    PRESENZA = "presenza"
    LAVORO = "lavoro"


class NotaDaFare(BaseModel):
    tipo: TipoNota
    id: uuid.UUID
    cor_ute_id: uuid.UUID
    data: date
    testo: str
    can_can_id: uuid.UUID | None = None
    cantiere_codice: str | None = None
    cantiere_nome: str | None = None
    com_com_id: uuid.UUID | None = None
    cliente: str | None = None
    luogo: str | None = None
    cor_cal_id: uuid.UUID | None = None
    com_man_id: uuid.UUID | None = None
    creato_il: datetime


class AppuntamentoDaNota(BaseModel):
    titolo: str | None = None
    inizio: datetime
    fine: datetime
    partecipanti: list[uuid.UUID] = []


class CosaMancaDaNota(BaseModel):
    descrizione: str | None = None


# ---------- Ricerca ----------


class RisultatoRicerca(BaseModel):
    tipo: str  # cantiere, presenza, lavoro, pianificazione, scontrino
    id: uuid.UUID
    can_can_id: uuid.UUID | None = None
    titolo: str
    dettaglio: str | None = None
    data: date | None = None


# ---------- Documenti della commessa visti dal cantiere ----------


class DocumentoCantiere(BaseModel):
    id: uuid.UUID  # id del collegamento in commesse.documenti
    documento_id: uuid.UUID
    categoria: str
    nome_originale: str | None = None
    visibile_tecnici: bool = False
    creato_il: datetime | None = None


class VisibilitaDocumento(BaseModel):
    visibile: bool


class CollegaDocumento(BaseModel):
    documento_id: uuid.UUID
    categoria: str = "progetto"


# ---------- Giorno di montaggio (31/12/2026, spec 06 §4.1-quinquies) ----------


class StatoPosa(StrEnum):
    NON_PRONTA = "non_pronta"
    AZIENDA = "azienda"  # per le aziende il giorno si fissa come prima
    CONTROLLA_TIPO = "controlla_tipo"  # tipo Privato con partita IVA o ragione sociale (o il contrario)
    SENZA_GIORNI = "senza_giorni"  # nessuna squadra libera nei prossimi giorni: li sceglie l'ufficio
    BOZZA = "bozza"
    INVIATA = "inviata"
    PROMEMORIA = "promemoria"  # due giorni lavorativi senza risposta: bozza del promemoria
    IN_ATTESA = "in_attesa"  # altri due giorni dopo il promemoria
    DA_LEGGERE = "da_leggere"  # il cliente ha risposto con parole sue
    SCELTO = "scelto"
    ALTRO_GIORNO = "altro_giorno"
    CONFERMATA = "confermata"


RISPOSTA_ALTRO = "altro"
RISPOSTA_DA_LEGGERE = "da_leggere"


class GiornoProposto(BaseModel):
    giorno: date
    can_squ_id: uuid.UUID | None = None
    squadra: str | None = None


class GiornoLibero(BaseModel):
    giorno: date
    squadre: list[SquadraInfo]


class PosaInfo(BaseModel):
    cantiere_id: uuid.UUID
    commessa_id: uuid.UUID
    numero: str
    cliente: str | None = None
    stato: StatoPosa
    giorni: list[GiornoProposto] = []
    bozza: str | None = None  # messaggio pronto da inviare con l'ok dell'ufficio
    canale: str | None = None
    destinatario: str | None = None
    pronta_il: datetime | None = None
    chiesta_il: datetime | None = None
    promemoria_il: datetime | None = None
    risposta: str | None = None
    risposta_il: datetime | None = None
    confermata_il: datetime | None = None
    can_pia_id: uuid.UUID | None = None


class GiorniPosa(BaseModel):
    giorni: list[GiornoProposto] = Field(min_length=2, max_length=2)


class InvioPosa(BaseModel):
    testo: str | None = None  # se vuoto parte la bozza preparata dal CRM


class RispostaPosa(BaseModel):
    risposta: str  # "AAAA-MM-GG" oppure "altro"


class ConfermaPosa(BaseModel):
    giorno: date
    can_squ_id: uuid.UUID
    ora_inizio: time = ORA_INIZIO_PREDEFINITA
    ora_fine: time = ORA_FINE_PREDEFINITA
    testo: str | None = None
