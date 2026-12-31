"""Foto e video del lavoro nel preventivo (specifica 04, §4.2-nonies): solo interni, mai al cliente.

I file stanno nella scheda del cliente (Anagrafiche) o arrivano dal cantiere: qui si tiene solo quali valgono
per il preventivo. PDF, email, WhatsApp e link non passano da questo file.
"""

import logging
import uuid
from io import BytesIO

from PIL import Image, ImageOps
from sqlalchemy.orm import Session

from app.core import service as core
from app.core.schemas import AzioneAudit, DocumentoInfo
from app.modules.anagrafiche import service as anagrafiche
from app.modules.preventivi import repository
from app.modules.preventivi.models import Preventivo
from app.modules.preventivi.schemas import FotoInfo, FotoPreventivo, StatoPreventivo

log = logging.getLogger("crm.preventivi")

ESTENSIONI_FOTO = {"jpg", "jpeg", "png", "webp", "gif", "heic", "heif"}
ESTENSIONI_VIDEO = {"mp4", "mov", "m4v", "webm", "3gp"}
LATO_MINIATURA = 480
APERTI = (StatoPreventivo.BOZZA, StatoPreventivo.INVIATO)


def ammessa(nome: str) -> bool:
    return nome.rpartition(".")[2].lower() in ESTENSIONI_FOTO | ESTENSIONI_VIDEO


def _e_foto(d: DocumentoInfo) -> bool:
    return d.stato == "attivo" and d.estensione.lower() in ESTENSIONI_FOTO | ESTENSIONI_VIDEO


def _voci(p: Preventivo) -> dict[uuid.UUID, dict]:
    return {uuid.UUID(v["cor_doc_id"]): v for v in p.pre_pre_foto or []}


def elenco(sessione: Session, p: Preventivo) -> FotoPreventivo:
    """Foto e video del cliente e quelli già collegati al preventivo, dal più recente."""
    voci = _voci(p)
    documenti = {d.id: d for d in anagrafiche.documenti_soggetto(sessione, p.pre_pre_ana_sog_id)}
    for documento_id in voci.keys() - documenti.keys():
        d = core.documenti.get(sessione, documento_id)
        if d is not None:
            documenti[d.id] = d
    foto = [
        FotoInfo(
            documento_id=d.id,
            nome=d.nome_originale,
            video=d.estensione.lower() in ESTENSIONI_VIDEO,
            creato_il=d.creato_il,
            spuntata=voci.get(d.id, {}).get("spuntata", False),
            provenienza=voci.get(d.id, {}).get("provenienza"),
        )
        for d in documenti.values() if _e_foto(d)
    ]
    return FotoPreventivo(
        unico=len(repository.del_soggetto(sessione, p.pre_pre_ana_sog_id)) <= 1,
        foto=sorted(foto, key=lambda f: f.creato_il, reverse=True),
    )


def _segna(
    sessione: Session, p: Preventivo, documento_id: uuid.UUID, spuntata: bool, provenienza: str | None, utente_id,
) -> None:
    prima = p.pre_pre_foto
    voci = _voci(p)
    vecchia = voci.get(documento_id, {})
    voci[documento_id] = {
        "cor_doc_id": str(documento_id),
        "spuntata": spuntata,
        "provenienza": provenienza or vecchia.get("provenienza"),
    }
    p.pre_pre_foto = list(voci.values())
    p.pre_pre_modificato_da = utente_id
    sessione.flush()
    core.audit.registra(
        sessione, "preventivi", "preventivi", p.pre_pre_id, AzioneAudit.MODIFICA,
        {"pre_pre_foto": prima}, {"pre_pre_foto": p.pre_pre_foto}, utente_id,
    )


def spunta(sessione: Session, p: Preventivo, documento_id: uuid.UUID, spuntata: bool, utente_id=None) -> bool:
    """Falso se il documento non è una foto o un video di questo cliente."""
    if documento_id not in {f.documento_id for f in elenco(sessione, p).foto}:
        return False
    _segna(sessione, p, documento_id, spuntata, None, utente_id)
    return True


def carica(sessione: Session, p: Preventivo, file, nome: str, utente_id=None) -> None:
    """Il file va una volta sola, nella scheda del cliente, ed è già spuntato per questo preventivo."""
    d = anagrafiche.salva_documento_soggetto(sessione, p.pre_pre_ana_sog_id, file, nome, utente_id)
    _segna(sessione, p, d.id, True, None, utente_id)


def miniatura(sessione: Session, p: Preventivo, documento_id: uuid.UUID) -> bytes | None:
    """JPEG piccolo della foto; None se non è di questo cliente, è un video o non si riesce a leggere (es. HEIC)."""
    foto = next((f for f in elenco(sessione, p).foto if f.documento_id == documento_id), None)
    if foto is None or foto.video:
        return None
    try:
        with Image.open(BytesIO(core.documenti.leggi(sessione, documento_id))) as originale:
            originale.draft("RGB", (LATO_MINIATURA, LATO_MINIATURA))
            immagine = ImageOps.exif_transpose(originale).convert("RGB")
    except Exception:  # noqa: BLE001 - una foto illeggibile si mostra senza miniatura
        log.info("Miniatura non disponibile per il documento %s", documento_id)
        return None
    immagine.thumbnail((LATO_MINIATURA, LATO_MINIATURA))
    uscita = BytesIO()
    immagine.save(uscita, "JPEG", quality=80)
    return uscita.getvalue()


def _uuid(valore) -> uuid.UUID | None:
    return uuid.UUID(str(valore)) if valore else None


def foto_salvata(sessione: Session, dati: dict) -> None:
    """Evento cantieri.foto_salvata: la foto è già spuntata sul preventivo indicato (preventivo_id) o, se è solo del
    cliente, sul suo unico preventivo aperto. Con più preventivi aperti sceglie l'ufficio."""
    documento_id, soggetto_id = _uuid(dati.get("documento_id")), _uuid(dati.get("soggetto_id"))
    if documento_id is None or soggetto_id is None:
        return
    preventivo_id = _uuid(dati.get("preventivo_id"))
    if preventivo_id is None and dati.get("cantiere_id"):
        return
    if preventivo_id is None:
        aperti = [
            x for x in repository.del_soggetto(sessione, soggetto_id)
            if x.pre_pre_stato in APERTI and x.pre_pre_archiviato_il is None
        ]
        if len(aperti) != 1:
            return
        preventivo_id = aperti[0].pre_pre_id
    p = repository.preventivo(sessione, preventivo_id, per_modifica=True)
    # Già arrivata: non si rimette la spunta che l'ufficio ha tolto.
    if p is None or p.pre_pre_ana_sog_id != soggetto_id or documento_id in _voci(p):
        return
    provenienza = None
    if dati.get("cantiere_id") and dati.get("codice"):
        provenienza = " · ".join(x for x in (f"Cantiere {dati['codice']}", dati.get("fase")) if x)
    _segna(sessione, p, documento_id, True, provenienza, None)
