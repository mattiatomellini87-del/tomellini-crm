"""Funzioni del modulo Preventivi (specifica 04).

PUBBLICHE per gli altri moduli (sezione 6): get_preventivo, get_versione, get_versione_firmata,
cerca_preventivi, elenca_preventivi_soggetto, bozza_da_richiesta. Le altre funzioni le usano le API del modulo,
gli ascoltatori degli eventi e il lavoro notturno.

Regole principali:
- una versione inviata si blocca (bloccata_il) e non si modifica più (solo la data, in un reinvio): si crea la
  versione successiva;
- i PDF delle versioni bloccate (con la data cambiata se ne aggiunge uno) e i file di accettazione del cliente non si sostituiscono mai;
- sconto massimo 20% rispetto al prezzo del Configuratore; oltre, solo l'Amministratore (deroga in audit);
- i prodotti configurati arrivano da configuratore.service con il prezzo di listino; al primo invio
  le configurazioni si segnano "in uso" (segna_in_uso);
- l'invio passa da core.messaggi, implementato da Integrazioni;
- il cliente accetta con un'email scritta da lui o con il PDF firmato da lui, e l'ufficio lo registra: la firma con
  codice WhatsApp non esiste più (Mattia, 25/12/2026).
"""

import base64
import hashlib
import hmac
import logging
import os
import re
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core import service as core
from app.core.config import impostazioni
from app.core.schemas import AzioneAudit, CanaleMessaggio, RichiestaMessaggio, StatoMessaggio
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import (
    DatiRecapito,
    DatiReferente,
    RecapitoInfo,
    ReferenteInfo,
    SoggettoDettaglio,
    TipoRecapito,
    TipoSoggetto,
)
from app.modules.configuratore import service as configuratore
from app.modules.configuratore.schemas import (
    Anta,
    AperturaAnta,
    ConfigurazionePrezzata,
    DatiConfigurazione,
    FiltriConfigurazioni,
    Gravita,
    LatoCerniere,
    ProdottoDettaglio,
    Scelta,
    SchedeTecniche,
    StatoConfigurazione,
    TipoOpzione,
)
from app.modules.preventivi import (
    articoli,
    base_prezzi,
    calcoli,
    descrizioni,
    events,
    foto,
    pdf,
    pdf_casa,
    pdf_interno,
    pdf_lavoro,
    pdf_schede,
    repository,
    stime,
    vendita,
)
from app.modules.preventivi.models import Firma, Invio, Preventivo, Riga, TestoModello, Versione
from app.modules.preventivi.schemas import (
    AnteprimaBlocco,
    BasePrezzo,
    CanaleInvio,
    ControlloPdf,
    CorrezioneOreCantiere,
    DA_COMPLETARE,
    DatiAccettazione,
    DatiReferentePreventivo,
    DatiTrasformaInCommessa,
    DatiRiga,
    DatiRifiuto,
    DatiTestoModello,
    DisegnoFinestra,
    EsitoAllineamento,
    ElementoLavoro,
    FiltriPreventivi,
    FirmaInfo,
    Layout,
    GruppoOreCantiere,
    InvioInfo,
    MetodoFirma,
    ModificaPreventivo,
    ModificaTestoModello,
    ModificaVersione,
    MotivoRifiuto,
    NuoveMisure,
    NuovoPreventivo,
    OreCantiere,
    PosizioneBlocco,
    PosizionePrezzi,
    PreventivoDettaglio,
    PreventivoInfo,
    PrezziVersione,
    ReferenteLavoro,
    ReferentePreventivo,
    RegimeIva,
    RichiestaBlocco,
    RichiestaInvio,
    RigaInfo,
    SceltaBasePrezzi,
    SchedaLavoro,
    StatoFirma,
    StatoInvio,
    StatoPreventivo,
    StatoVersione,
    TestoModelloInfo,
    TipoElementoLavoro,
    TipoInvio,
    TipoRiga,
    TipoTesto,
    VALIDITA_GIORNI,
    VersioneBreve,
    VersioneFirmata,
    VersioneInfo,
    VoceIva,
    VoceLavoro,
)

log = logging.getLogger("crm.preventivi")

MODULO = "preventivi"
# Indirizzo del CRM nei link delle schede tecniche: i preventivi già inviati usano quello di quando sono partiti.
INDIRIZZO_CRM = "https://backend-production-89931af2.up.railway.app"
FUSO_ITALIA = ZoneInfo("Europe/Rome")
MODELLO_META_INVIO = "invio_preventivo"
ZERO = Decimal("0")


class ErrorePreventivi(Exception):
    """Dato non valido o operazione non permessa."""


class NonTrovato(ErrorePreventivi):
    pass


class ScontoOltreLimite(ErrorePreventivi):
    pass


class ConfermaNecessaria(ErrorePreventivi):
    """L'operazione è possibile solo con una conferma esplicita (es. versione scaduta)."""


# =====================================================================
# Utilità
# =====================================================================


def _adesso() -> datetime:
    return datetime.now(UTC)


def _oggi() -> date:
    return _adesso().astimezone(FUSO_ITALIA).date()


def _id(valore) -> uuid.UUID | None:
    if valore is None or isinstance(valore, uuid.UUID):
        return valore
    return uuid.UUID(str(valore))


def _valori(oggetto) -> dict:
    valori = {}
    for colonna in oggetto.__table__.columns:
        v = getattr(oggetto, colonna.key)
        valori[colonna.key] = str(v) if isinstance(v, Decimal) else v
    return valori


def _audit(sessione: Session, tabella: str, record_id: uuid.UUID, azione, prima, dopo, utente_id) -> None:
    core.audit.registra(sessione, MODULO, tabella, record_id, azione, prima, dopo, utente_id)


def _preventivo(sessione: Session, preventivo_id: uuid.UUID, per_modifica: bool = False) -> Preventivo:
    p = repository.preventivo(sessione, preventivo_id, per_modifica)
    if p is None:
        raise NonTrovato("Preventivo non trovato")
    return p


def _versione(sessione: Session, versione_id: uuid.UUID) -> Versione:
    v = repository.versione(sessione, versione_id)
    if v is None:
        raise NonTrovato("Versione non trovata")
    return v


def _versione_e_preventivo(sessione: Session, versione_id: uuid.UUID) -> tuple[Versione, Preventivo]:
    v = _versione(sessione, versione_id)
    # Il blocco sul preventivo evita due operazioni contemporanee sulla stessa pratica.
    return v, _preventivo(sessione, v.pre_ver_pre_pre_id, per_modifica=True)


def _controlla_modificabile(p: Preventivo) -> None:
    if p.pre_pre_stato == StatoPreventivo.FIRMATO:
        raise ErrorePreventivi("Il preventivo è firmato e non si modifica più")
    if p.pre_pre_stato == StatoPreventivo.ARCHIVIATO:
        raise ErrorePreventivi("Il preventivo è eliminato")
    if p.pre_pre_archiviato_il is not None:
        raise ErrorePreventivi("Il preventivo è in archivio: ripristinalo per modificarlo")


def _numero_manuale(sessione: Session, numero: str | None, escluso: uuid.UUID | None = None) -> str | None:
    """Numero scritto a mano (10/12/2026): unico tra tutti i preventivi, maiuscole e minuscole comprese."""
    numero = (numero or "").strip()
    if not numero:
        return None
    if repository.numero_usato(sessione, numero, escluso):
        raise ErrorePreventivi(f"Il numero {numero} è già usato da un altro preventivo")
    return numero


def _controlla_bozza(v: Versione) -> None:
    if v.pre_ver_stato != StatoVersione.BOZZA or v.pre_ver_bloccata_il is not None:
        raise ErrorePreventivi("La versione è già stata inviata: per cambiarla crea una nuova versione")


def _controlla_cliente(sessione: Session, soggetto_id, referenti_id, indirizzo_id):
    soggetto = anagrafiche.get_soggetto(sessione, soggetto_id)
    if soggetto is None:
        raise ErrorePreventivi("Cliente non trovato in Anagrafiche")
    if set(referenti_id) - {r.id for r in soggetto.referenti}:
        raise ErrorePreventivi("Il referente non appartiene al cliente")
    if indirizzo_id and indirizzo_id not in {i.id for i in soggetto.indirizzi}:
        raise ErrorePreventivi("L'indirizzo non appartiene al cliente")
    return soggetto


def _referenti_id(p: Preventivo) -> list[uuid.UUID]:
    if p.pre_pre_referenti is not None:
        return [uuid.UUID(str(i)) for i in p.pre_pre_referenti]
    return [p.pre_pre_ana_ref_id] if p.pre_pre_ana_ref_id else []


def _referenti_scelti(dati: NuovoPreventivo | ModificaPreventivo) -> list[uuid.UUID]:
    if dati.referenti_id is not None:
        return list(dict.fromkeys(dati.referenti_id))
    return [dati.referente_id] if dati.referente_id else []


def _imposta_referenti(p: Preventivo, referenti_id: list[uuid.UUID]) -> None:
    p.pre_pre_referenti = [str(i) for i in referenti_id]
    p.pre_pre_ana_ref_id = referenti_id[0] if referenti_id else None


def _testo_predefinito(sessione: Session, tipo: TipoTesto) -> str | None:
    t = repository.testo_predefinito(sessione, tipo.value)
    return t.pre_tmo_testo if t else None


# =====================================================================
# Conversione in oggetti pubblici
# =====================================================================


def _descrizione_essenziale(r: Riga) -> str | None:
    """Testo breve dei prodotti del Configuratore; None se la descrizione è stata riscritta a mano.

    Dal 09/12/2026 i nuovi prodotti partono già dal testo breve; le righe più vecchie hanno la descrizione completa.
    """
    snapshot = r.pre_rig_configurazione_snapshot
    if r.pre_rig_tipo != TipoRiga.PRODOTTO_CONFIGURATO or not snapshot:
        return None
    breve = descrizioni.essenziale(snapshot)
    if (r.pre_rig_descrizione or "") not in ((snapshot.get("descrizione") or ""), breve or ""):
        return None
    return breve


def _testo_pdf(r: Riga) -> str | None:
    """Nel PDF il testo essenziale va a capo a ogni voce, perché la colonna è stretta."""
    breve = _descrizione_essenziale(r)
    return breve.replace(" · ", "\n") if breve else r.pre_rig_descrizione


def testo_uw(snapshot: dict | None) -> str | None:
    """Riga della trasmittanza per il PDF (§4.4, 18/12/2026), dalla copia della configurazione; None se manca."""
    valore = (snapshot or {}).get("uw")
    if valore in (None, ""):
        return None
    try:
        uw = Decimal(str(valore)).quantize(Decimal("0.01"))
    except ArithmeticError:
        return None
    return f"Trasmittanza termica Uw {str(uw).replace('.', ',')} W/m²K (UNI EN ISO 10077-1)"


def _testo_pdf_con_uw(r: Riga, mostra_uw: bool) -> str | None:
    testo = _testo_pdf(r)
    if not mostra_uw or r.pre_rig_tipo != TipoRiga.PRODOTTO_CONFIGURATO:
        return testo
    uw = testo_uw(r.pre_rig_configurazione_snapshot)
    return f"{testo}\n{uw}" if uw and testo else (uw or testo)


@dataclass(frozen=True)
class Fatturata:
    """Unità di una riga e quantità fatturata per un pezzo: vuota quando la riga si conta a pezzi."""

    unita: str | None
    per_pezzo: Decimal | None = None

    def quantita(self, pezzi: Decimal | None) -> Decimal | None:
        return pezzi if pezzi is None or not self.per_pezzo else pezzi * self.per_pezzo

    def prezzo(self, a_pezzo: Decimal | None) -> Decimal | None:
        return a_pezzo if a_pezzo is None or not self.per_pezzo else calcoli.tondo(a_pezzo / self.per_pezzo)


def _fatturate(sessione: Session, righe: list[Riga]) -> dict[uuid.UUID, Fatturata]:
    """Articoli a mq o a ml: metri fatturati e unità di ogni voce, dal Configuratore (Mattia, 28/12/2026)."""
    letti: dict = {}
    esito = {}
    for r in righe:
        esito[r.pre_rig_id] = Fatturata(r.pre_rig_unita_misura)
        id_cfg = r.pre_rig_cfg_cnf_id
        if id_cfg is None:
            continue
        if id_cfg not in letti:
            fatturate = configuratore.quantita_fatturate(sessione, id_cfg)
            letti[id_cfg] = (fatturate, configuratore.get_configurazione(sessione, id_cfg) if fatturate else None)
        fatturate, cfg = letti[id_cfg]
        if fatturate is None or cfg is None:
            continue
        unita, per_pezzo = fatturate.unita, fatturate.quantita
        if r.pre_rig_voce and r.pre_rig_voce not in stime.RIGHE_PRODOTTO:
            voci = {(v.unita, v.quantita) for v in _fonti_voce(cfg, r.pre_rig_voce, fatturate.voci)
                    if v.importo and v.unita}
            if len(voci) == 1:
                unita, per_pezzo = voci.pop()
        # Unità o quantità scritte a mano dall'ufficio: restano come sono.
        intera = r.pre_rig_quantita is None or r.pre_rig_quantita % 1 == 0
        if intera and (r.pre_rig_unita_misura or "").strip().lower() in (fatturate.unita, unita):
            esito[r.pre_rig_id] = Fatturata(unita, None if unita == "pz" else per_pezzo)
    return esito


def _info_righe(sessione: Session, righe: list[Riga]) -> list[RigaInfo]:
    ordini = {r.pre_rig_id: r.pre_rig_ordine for r in righe}
    fatturate = _fatturate(sessione, righe)
    return [_info_riga(r, ordini, fatturate[r.pre_rig_id]) for r in righe]


def _info_riga(r: Riga, ordini: dict, fatturata: Fatturata) -> RigaInfo:
    return RigaInfo(
        id=r.pre_rig_id,
        ordine=r.pre_rig_ordine,
        tipo=TipoRiga(r.pre_rig_tipo),
        codice=r.pre_rig_codice,
        descrizione=r.pre_rig_descrizione,
        unita_misura=fatturata.unita,
        fatturata_per_pezzo=fatturata.per_pezzo,
        quantita=r.pre_rig_quantita,
        prezzo_listino=r.pre_rig_prezzo_listino,
        prezzo_unitario=r.pre_rig_prezzo_unitario,
        sconto_percentuale=r.pre_rig_sconto_percentuale,
        regime_iva=RegimeIva(r.pre_rig_regime_iva) if r.pre_rig_regime_iva else None,
        bene_significativo=r.pre_rig_bene_significativo,
        valore_bene_significativo=r.pre_rig_valore_bene_significativo,
        configurazione_id=r.pre_rig_cfg_cnf_id,
        configurazione_snapshot=r.pre_rig_configurazione_snapshot,
        descrizione_essenziale=_descrizione_essenziale(r),
        aliquota_iva=r.pre_rig_aliquota_iva,
        imponibile=r.pre_rig_totale,
        voce=r.pre_rig_voce,
        costo_materiale=r.pre_rig_costo_materiale,
        ore_officina=r.pre_rig_ore_officina,
        ore_montaggio=r.pre_rig_ore_montaggio,
        costi_stimati=r.pre_rig_costi_stimati,
        locale=r.pre_rig_locale,
        nascondi_pdf=r.pre_rig_nascondi_pdf,
        compresa_in=ordini.get(r.pre_rig_compresa_in_pre_rig_id),
        compresa_in_id=r.pre_rig_compresa_in_pre_rig_id,
        disegno_documento_id=r.pre_rig_disegno_cor_doc_id,
        base_prezzo=_base_di(r),
        prezzo_consigliato=r.pre_rig_prezzo_consigliato,
        detraibile=r.pre_rig_detraibile,
    )


def _base_di(r: Riga) -> BasePrezzo | None:
    if r.pre_rig_cfg_cnf_id is None:
        return None
    return BasePrezzo(r.pre_rig_base_prezzo or BasePrezzo.LISTINO)


def _info_invio(i: Invio) -> InvioInfo:
    return InvioInfo(
        id=i.pre_inv_id,
        versione_id=i.pre_inv_pre_ver_id,
        tipo=TipoInvio(i.pre_inv_tipo),
        canale=CanaleInvio(i.pre_inv_canale),
        destinatario=i.pre_inv_destinatario,
        recapito_id=i.pre_inv_ana_rec_id,
        messaggio=i.pre_inv_messaggio,
        stato=StatoInvio(i.pre_inv_stato),
        data_ora=i.pre_inv_data_ora,
        id_esterno=i.pre_inv_id_esterno,
        errore=i.pre_inv_errore,
    )


def _info_firma(f: Firma) -> FirmaInfo:
    return FirmaInfo(
        id=f.pre_fir_id,
        versione_id=f.pre_fir_pre_ver_id,
        metodo=MetodoFirma(f.pre_fir_metodo),
        stato=StatoFirma(f.pre_fir_stato),
        richiesta_il=f.pre_fir_richiesta_il,
        esito_il=f.pre_fir_esito_il,
        firmatario_nome=f.pre_fir_firmatario_nome,
        firmatario_cognome=f.pre_fir_firmatario_cognome,
        firmatario_recapito=f.pre_fir_firmatario_recapito,
        motivo_rifiuto=f.pre_fir_motivo_rifiuto,
        id_esterno=f.pre_fir_id_esterno,
        documento_id=f.pre_fir_cor_doc_id,
        prova_documento_id=f.pre_fir_prova_cor_doc_id,
        contatto_id=f.pre_fir_ana_con_id,
    )


def _layout(sessione: Session, v: Versione) -> Layout:
    """Layout scelto sulla versione, altrimenti dal tipo di cliente in Anagrafiche (23/12/2026)."""
    if v.pre_ver_layout:
        return Layout(v.pre_ver_layout)
    p = repository.preventivo(sessione, v.pre_ver_pre_pre_id)
    s = anagrafiche.get_soggetto(sessione, p.pre_pre_ana_sog_id) if p else None
    return Layout.AZIENDA if s is not None and s.tipo == TipoSoggetto.AZIENDA else Layout.PRIVATO


def _info_versione(sessione: Session, v: Versione, completa: bool = True) -> VersioneInfo:
    documento = core.documenti.get(sessione, v.pre_ver_cor_doc_id) if completa and v.pre_ver_cor_doc_id else None
    return VersioneInfo(
        id=v.pre_ver_id,
        preventivo_id=v.pre_ver_pre_pre_id,
        numero=v.pre_ver_numero,
        stato=StatoVersione(v.pre_ver_stato),
        data_emissione=v.pre_ver_data_emissione,
        valida_fino=v.pre_ver_valida_fino,
        cliente_snapshot=v.pre_ver_cliente_snapshot,
        testo_introduttivo=v.pre_ver_testo_introduttivo,
        condizioni=v.pre_ver_condizioni,
        pagamento=v.pre_ver_pagamento,
        sconto_percentuale=v.pre_ver_sconto_percentuale,
        totale_imponibile=v.pre_ver_totale_imponibile or ZERO,
        totale_iva=v.pre_ver_totale_iva or ZERO,
        riepilogo_iva=[VoceIva(**voce) for voce in v.pre_ver_riepilogo_iva or []],
        totale=v.pre_ver_totale or ZERO,
        documento_id=v.pre_ver_cor_doc_id,
        documento_nome=documento.nome_originale if documento else None,
        bloccata_il=v.pre_ver_bloccata_il,
        promemoria_inviato_il=v.pre_ver_promemoria_inviato_il,
        mostra_iva=v.pre_ver_mostra_iva,
        mostra_uw=v.pre_ver_mostra_uw,
        layout=_layout(sessione, v),
        schema_iva_agevolata=v.pre_ver_schema_iva_agevolata,
        quota_manodopera=v.pre_ver_quota_manodopera,
        detrazione_percentuale=v.pre_ver_detrazione_percentuale,
        righe=_info_righe(sessione, repository.righe_di(sessione, v.pre_ver_id)) if completa else [],
        invii=[_info_invio(i) for i in repository.invii_di(sessione, v.pre_ver_id)] if completa else [],
        firme=[_info_firma(f) for f in repository.firme_di(sessione, v.pre_ver_id)] if completa else [],
        da_allineare=completa and _da_allineare(sessione, v),
    )


def _info_preventivo(sessione: Session, p: Preventivo) -> PreventivoInfo:
    corrente = repository.versione(sessione, p.pre_pre_corrente_pre_ver_id) if p.pre_pre_corrente_pre_ver_id else None
    return PreventivoInfo(
        id=p.pre_pre_id,
        numero=p.pre_pre_numero,
        anno=p.pre_pre_anno,
        progressivo=p.pre_pre_progressivo,
        soggetto_id=p.pre_pre_ana_sog_id,
        referente_id=p.pre_pre_ana_ref_id,
        referenti_id=_referenti_id(p),
        indirizzo_id=p.pre_pre_ana_ind_id,
        agente_id=p.pre_pre_age_age_id,
        responsabile_id=p.pre_pre_cor_ute_id,
        oggetto=p.pre_pre_oggetto,
        stato=StatoPreventivo(p.pre_pre_stato),
        versione_corrente_id=p.pre_pre_corrente_pre_ver_id,
        revisione=corrente.pre_ver_numero if corrente else None,
        totale=corrente.pre_ver_totale if corrente else None,
        note_interne=p.pre_pre_note_interne,
        variante_di_id=p.pre_pre_variante_di_pre_pre_id,
        archiviato_il=p.pre_pre_archiviato_il,
        rifiuto_motivo=MotivoRifiuto(p.pre_pre_rifiuto_motivo) if p.pre_pre_rifiuto_motivo else None,
        rifiuto_nota=p.pre_pre_rifiuto_nota,
        da_richiesta_il=p.pre_pre_da_richiesta_il,
        creato_il=p.pre_pre_creato_il,
        modificato_il=p.pre_pre_modificato_il,
    )


# =====================================================================
# Funzioni pubbliche (lettura)
# =====================================================================


def get_preventivo(sessione: Session, preventivo_id: uuid.UUID) -> PreventivoDettaglio | None:
    """Preventivo con l'elenco delle versioni, le varianti collegate e la versione corrente completa."""
    p = repository.preventivo(sessione, preventivo_id)
    if p is None:
        return None
    versioni = repository.versioni_di(sessione, p.pre_pre_id)
    corrente = next((v for v in versioni if v.pre_ver_id == p.pre_pre_corrente_pre_ver_id), None)
    return PreventivoDettaglio(
        **_info_preventivo(sessione, p).model_dump(),
        versioni=[
            VersioneBreve(
                id=v.pre_ver_id,
                numero=v.pre_ver_numero,
                stato=StatoVersione(v.pre_ver_stato),
                totale=v.pre_ver_totale or ZERO,
                bloccata_il=v.pre_ver_bloccata_il,
            )
            for v in versioni
        ],
        varianti=[x.pre_pre_id for x in repository.varianti_di(sessione, p.pre_pre_id)],
        versione_corrente=_info_versione(sessione, corrente) if corrente else None,
    )


def get_versione(sessione: Session, versione_id: uuid.UUID) -> VersioneInfo | None:
    """Versione con righe (id, tipo, descrizione, quantità, unità, prezzo applicato, imponibile, snapshot),
    totali, riepilogo IVA, invii e firme."""
    v = repository.versione(sessione, versione_id)
    return _info_versione(sessione, v) if v else None


def get_versione_firmata(sessione: Session, preventivo_id: uuid.UUID) -> VersioneFirmata | None:
    """Per Commesse: la versione firmata del preventivo, con metodo e documento di accettazione.
    None se il preventivo non è (ancora) firmato."""
    p = repository.preventivo(sessione, preventivo_id)
    if p is None or p.pre_pre_stato != StatoPreventivo.FIRMATO or not p.pre_pre_corrente_pre_ver_id:
        return None
    v = repository.versione(sessione, p.pre_pre_corrente_pre_ver_id)
    firma = next(
        (f for f in reversed(repository.firme_di(sessione, v.pre_ver_id)) if f.pre_fir_stato == StatoFirma.FIRMATA),
        None,
    )
    if firma is None:
        return None
    return VersioneFirmata(
        **_info_versione(sessione, v).model_dump(),
        soggetto_id=p.pre_pre_ana_sog_id,
        agente_id=p.pre_pre_age_age_id,
        variante_di_id=p.pre_pre_variante_di_pre_pre_id,
        metodo_accettazione=MetodoFirma(firma.pre_fir_metodo),
        documento_accettazione_id=firma.pre_fir_cor_doc_id,
        firmata_il=firma.pre_fir_esito_il,
    )


def foto_preventivo(sessione: Session, preventivo_id: uuid.UUID) -> list[uuid.UUID]:
    """Per Commesse: cor_doc_id delle foto e dei video del preventivo (§4.2-nonies). Vuoto se non ce ne sono."""
    p = repository.preventivo(sessione, preventivo_id)
    if p is None:
        return []
    elenco = foto.elenco(sessione, p)
    return [f.documento_id for f in elenco.foto if elenco.unico or f.spuntata]


def cerca_configurazioni(sessione: Session, filtri: FiltriConfigurazioni) -> list[ConfigurazionePrezzata]:
    """Configurazioni salvate nel Configuratore, per scegliere il prodotto da aggiungere (anche per gli Agenti)."""
    return configuratore.cerca_configurazioni(sessione, filtri)


def leggi_configurazione(sessione: Session, cfg_cnf_id: uuid.UUID) -> ConfigurazionePrezzata:
    """Una configurazione del Configuratore, per aggiungerla come riga al ritorno dal percorso guidato."""
    cfg = configuratore.get_configurazione(sessione, cfg_cnf_id)
    if cfg is None:
        raise NonTrovato("Configurazione non trovata nel Configuratore")
    return cfg


def disegno_finestra(sessione: Session, cfg_cnf_id: uuid.UUID) -> DisegnoFinestra:
    """Anteprima della finestra per la scheda del preventivo: lo stesso disegno del Configuratore."""
    interno = configuratore.disegno_configurazione(sessione, cfg_cnf_id, "interno")
    if interno is None:
        raise NonTrovato("Configurazione non trovata nel Configuratore")
    esterno = configuratore.disegno_configurazione(sessione, cfg_cnf_id, "esterno")
    return DisegnoFinestra(configurazione_id=cfg_cnf_id, interno=interno, esterno=esterno or interno)


def duplica_configurazione(sessione: Session, cfg_cnf_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> ConfigurazionePrezzata:
    """"Duplica prodotto": copia indipendente della configurazione (nuovo codice), da mettere nella riga copiata."""
    try:
        return configuratore.duplica_configurazione(sessione, cfg_cnf_id, utente_id)
    except configuratore.NonTrovato as e:
        raise NonTrovato(str(e)) from e
    except configuratore.ErroreConfiguratore as e:
        raise ErrorePreventivi(str(e)) from e


def _dati_da_configurazione(cfg: ConfigurazionePrezzata) -> DatiConfigurazione:
    """Le scelte di una configurazione salvata, per salvarla di nuovo con altre misure."""
    scelte: dict[str, Scelta] = {}
    for o in cfg.opzioni:
        if not o.opzione_codice:
            continue
        scelta = scelte.setdefault(o.opzione_codice, Scelta(opzione=o.opzione_codice))
        if o.valore_codice:
            scelta.valori.append(o.valore_codice)
        else:
            scelta.testo = o.valore
    return DatiConfigurazione(
        prodotto_id=cfg.prodotto_id,
        quantita=cfg.quantita,
        larghezza_mm=cfg.larghezza_mm,
        altezza_mm=cfg.altezza_mm,
        scelte=list(scelte.values()),
        ante=cfg.ante,
        altezza_sopraluce_mm=cfg.altezza_sopraluce_mm,
        varianti_disegno=cfg.varianti_disegno,
    )


def modifica_misure(
    sessione: Session, cfg_cnf_id: uuid.UUID, misure: NuoveMisure, utente_id: uuid.UUID | None = None
) -> ConfigurazionePrezzata:
    """"Modifica misure" su una riga prodotto (decisione 09/12/2026).

    Bozza: si salva la stessa configurazione. Già usata in un preventivo: nuova versione del Configuratore
    (la vecchia non cambia). Ante con larghezze a mano che non tornano più: diventano uguali.
    """
    cfg = leggi_configurazione(sessione, cfg_cnf_id)
    dati = _dati_da_configurazione(cfg)
    dati.larghezza_mm = misure.larghezza_mm
    dati.altezza_mm = misure.altezza_mm
    if cfg.altezza_sopraluce_mm:
        dati.altezza_sopraluce_mm = misure.altezza_sopraluce_mm or cfg.altezza_sopraluce_mm
    fissate = [a.larghezza_mm for a in dati.ante if a.larghezza_mm]
    tutte = len(fissate) == len(dati.ante)
    if fissate and (sum(fissate) != misure.larghezza_mm if tutte else sum(fissate) >= misure.larghezza_mm):
        dati.ante = [a.model_copy(update={"larghezza_mm": None}) for a in dati.ante]
    try:
        if cfg.stato != StatoConfigurazione.BOZZA:
            cfg = configuratore.nuova_versione(sessione, cfg_cnf_id, utente_id)
        return configuratore.salva_configurazione(sessione, dati, cfg.id, utente_id)
    except configuratore.NonTrovato as e:
        raise NonTrovato(str(e)) from e
    except configuratore.ErroreConfiguratore as e:
        raise ErrorePreventivi(str(e)) from e


def cerca_preventivi(sessione: Session, filtri: FiltriPreventivi | None = None) -> list[PreventivoInfo]:
    f = filtri or FiltriPreventivi()
    trovati = repository.cerca(
        sessione, f.testo, f.stato.value if f.stato else None, f.archiviati, f.soggetto_id, f.agente_id, f.dal, f.al,
        f.limite, f.salta,
    )
    return [_info_preventivo(sessione, p) for p in trovati]


def elenca_preventivi_soggetto(sessione: Session, soggetto_id: uuid.UUID) -> list[PreventivoInfo]:
    """Per la scheda del cliente in Anagrafiche."""
    return cerca_preventivi(sessione, FiltriPreventivi(soggetto_id=soggetto_id, archiviati=None, limite=500))


# =====================================================================
# Preventivi e versioni
# =====================================================================


def _nuova_versione_vuota(sessione: Session, p: Preventivo, numero: int, utente_id) -> Versione:
    v = Versione(
        pre_ver_id=uuid.uuid4(),
        pre_ver_pre_pre_id=p.pre_pre_id,
        pre_ver_numero=numero,
        pre_ver_stato=StatoVersione.BOZZA.value,
        pre_ver_testo_introduttivo=_testo_predefinito(sessione, TipoTesto.INTRODUZIONE),
        pre_ver_condizioni=_testo_predefinito(sessione, TipoTesto.CONDIZIONI),
        pre_ver_pagamento=_testo_predefinito(sessione, TipoTesto.PAGAMENTO),
        pre_ver_totale_imponibile=ZERO,
        pre_ver_totale_iva=ZERO,
        pre_ver_totale=ZERO,
        pre_ver_riepilogo_iva=[],
        pre_ver_creato_da=utente_id,
        pre_ver_modificato_da=utente_id,
    )
    sessione.add(v)
    sessione.flush()
    return v


def crea_preventivo(
    sessione: Session,
    dati: NuovoPreventivo,
    utente_id: uuid.UUID | None = None,
    variante_di: uuid.UUID | None = None,
) -> PreventivoDettaglio:
    referenti = _referenti_scelti(dati)
    _controlla_cliente(sessione, dati.soggetto_id, referenti, dati.indirizzo_id)
    anno = _oggi().year
    progressivo = repository.prossimo_progressivo(sessione, anno)
    manuale = _numero_manuale(sessione, dati.numero)
    automatico = f"{anno}/{progressivo:04d}"
    if manuale is None and repository.numero_usato(sessione, automatico):
        raise ErrorePreventivi(f"Il numero {automatico} è già usato a mano: scrivi un numero")
    p = Preventivo(
        pre_pre_id=uuid.uuid4(),
        pre_pre_numero=manuale or automatico,
        pre_pre_anno=anno,
        pre_pre_progressivo=progressivo,
        pre_pre_ana_sog_id=dati.soggetto_id,
        pre_pre_ana_ind_id=dati.indirizzo_id,
        # Agenti in pausa: l'agente si sceglie a mano, nessuna chiamata ad agenti.service.
        pre_pre_age_age_id=dati.agente_id,
        pre_pre_cor_ute_id=dati.responsabile_id or utente_id,
        pre_pre_oggetto=dati.oggetto,
        pre_pre_stato=StatoPreventivo.BOZZA.value,
        pre_pre_note_interne=dati.note_interne,
        pre_pre_variante_di_pre_pre_id=variante_di,
        pre_pre_creato_da=utente_id,
        pre_pre_modificato_da=utente_id,
    )
    _imposta_referenti(p, referenti)
    sessione.add(p)
    sessione.flush()
    v = _nuova_versione_vuota(sessione, p, 1, utente_id)
    p.pre_pre_corrente_pre_ver_id = v.pre_ver_id
    sessione.flush()
    _audit(sessione, "preventivi", p.pre_pre_id, AzioneAudit.CREA, None, _valori(p), utente_id)
    core.eventi.pubblica(
        sessione,
        events.PREVENTIVO_CREATO,
        {
            "preventivo_id": p.pre_pre_id,
            "soggetto_id": p.pre_pre_ana_sog_id,
            "agente_id": p.pre_pre_age_age_id,
            "variante_di_id": variante_di,
        },
    )
    return get_preventivo(sessione, p.pre_pre_id)


def modifica_preventivo(
    sessione: Session, preventivo_id: uuid.UUID, dati: ModificaPreventivo, utente_id: uuid.UUID | None = None
) -> PreventivoDettaglio:
    p = _preventivo(sessione, preventivo_id, per_modifica=True)
    _controlla_modificabile(p)
    prima = _valori(p)
    cambi = dati.model_dump(exclude_unset=True)
    if "numero" in cambi:
        nuovo = (cambi.pop("numero") or "").strip()
        if nuovo and nuovo != p.pre_pre_numero:
            if p.pre_pre_stato != StatoPreventivo.BOZZA:
                raise ErrorePreventivi("Il numero si cambia solo finché il preventivo è in bozza")
            cambi["numero"] = _numero_manuale(sessione, nuovo, p.pre_pre_id)
    nuovo_cliente = cambi.get("soggetto_id")
    if nuovo_cliente is None:
        cambi.pop("soggetto_id", None)
    elif nuovo_cliente == p.pre_pre_ana_sog_id:
        cambi.pop("soggetto_id")
    else:
        # Cambio cliente (decisione 18/12/2026): solo finché il preventivo non è mai stato inviato.
        if p.pre_pre_stato != StatoPreventivo.BOZZA:
            raise ErrorePreventivi("Il cliente si cambia solo finché il preventivo è in bozza")
        p.pre_pre_foto = None  # le foto spuntate erano del cliente di prima
        cambi.setdefault("referente_id", None)
        cambi.setdefault("indirizzo_id", None)
    referenti = _referenti_scelti(dati) if {"referente_id", "referenti_id"} & cambi.keys() else None
    cambi.pop("referente_id", None)
    cambi.pop("referenti_id", None)
    _controlla_cliente(
        sessione, cambi.get("soggetto_id", p.pre_pre_ana_sog_id), referenti or [], cambi.get("indirizzo_id")
    )
    if referenti is not None and referenti != _referenti_id(p):
        if p.pre_pre_stato != StatoPreventivo.BOZZA:
            raise ErrorePreventivi("I referenti si cambiano solo finché il preventivo è in bozza")
        _imposta_referenti(p, referenti)
    colonne = {
        "numero": "pre_pre_numero",
        "soggetto_id": "pre_pre_ana_sog_id",
        "indirizzo_id": "pre_pre_ana_ind_id",
        "agente_id": "pre_pre_age_age_id",
        "responsabile_id": "pre_pre_cor_ute_id",
        "oggetto": "pre_pre_oggetto",
        "note_interne": "pre_pre_note_interne",
    }
    for campo, valore in cambi.items():
        setattr(p, colonne[campo], valore)
    p.pre_pre_modificato_da = utente_id
    sessione.flush()
    _audit(sessione, "preventivi", p.pre_pre_id, AzioneAudit.MODIFICA, prima, _valori(p), utente_id)
    return get_preventivo(sessione, p.pre_pre_id)


def _recapito_referente(s: SoggettoDettaglio, referente_id: uuid.UUID, *tipi: TipoRecapito) -> RecapitoInfo | None:
    """Il recapito principale del referente, altrimenti il primo nell'ordine dei tipi."""
    suoi = [x for t in tipi for x in s.recapiti if x.tipo == t and x.referente_id == referente_id]
    return next((x for x in suoi if x.principale), None) or next(iter(suoi), None)


_TELEFONI = (TipoRecapito.CELLULARE, TipoRecapito.TELEFONO)


def _dati_referente(s: SoggettoDettaglio, r: ReferenteInfo) -> ReferentePreventivo:
    telefono = _recapito_referente(s, r.id, *_TELEFONI)
    email = _recapito_referente(s, r.id, TipoRecapito.EMAIL)
    return ReferentePreventivo(
        id=r.id, nome=r.nome, cognome=r.cognome, ruolo=r.ruolo,
        telefono=telefono.valore if telefono else None, email=email.valore if email else None,
    )


def referenti_cliente(sessione: Session, preventivo_id: uuid.UUID) -> list[ReferentePreventivo]:
    """Tutti i referenti del cliente con i loro recapiti, per sceglierli nel preventivo (§4.2-duodecies)."""
    s = _controlla_cliente(sessione, _preventivo(sessione, preventivo_id).pre_pre_ana_sog_id, [], None)
    return [_dati_referente(s, r) for r in s.referenti]


def salva_referente(
    sessione: Session,
    preventivo_id: uuid.UUID,
    dati: DatiReferentePreventivo,
    referente_id: uuid.UUID | None = None,
    utente_id: uuid.UUID | None = None,
) -> ReferentePreventivo:
    """Aggiunge (senza `referente_id`) o corregge un referente nella scheda del cliente, con telefono ed email.

    Non lo sceglie nel preventivo: quello lo fa `modifica_preventivo` con `referenti_id`.
    """
    p = _preventivo(sessione, preventivo_id)
    _controlla_modificabile(p)
    if p.pre_pre_stato != StatoPreventivo.BOZZA:
        raise ErrorePreventivi("I referenti si cambiano solo finché il preventivo è in bozza")
    if not (dati.nome or "").strip() and not (dati.cognome or "").strip():
        raise ErrorePreventivi("Scrivi il nome o il cognome del referente")
    soggetto_id = p.pre_pre_ana_sog_id
    s = _controlla_cliente(sessione, soggetto_id, [referente_id] if referente_id else [], None)
    try:
        if referente_id is None:
            r = anagrafiche.aggiungi_referente(
                sessione, soggetto_id, DatiReferente(nome=dati.nome, cognome=dati.cognome, ruolo=dati.ruolo), utente_id
            )
        else:
            attuale = next(x for x in s.referenti if x.id == referente_id)
            nuovi = DatiReferente(nome=dati.nome, cognome=dati.cognome, ruolo=dati.ruolo, note=attuale.note)
            r = anagrafiche.modifica_referente(sessione, referente_id, nuovi, utente_id)
        telefono = anagrafiche.normalizza_telefono(dati.telefono)
        _salva_recapito(sessione, s, r.id, "telefono", telefono, _TELEFONI, utente_id)
        email = anagrafiche.normalizza_email(dati.email)
        _salva_recapito(sessione, s, r.id, "email", email, (TipoRecapito.EMAIL,), utente_id)
    except anagrafiche.ErroreAnagrafiche as e:
        raise ErrorePreventivi(str(e)) from e
    s = anagrafiche.get_soggetto(sessione, soggetto_id)
    return _dati_referente(s, next(x for x in s.referenti if x.id == r.id))


def _salva_recapito(sessione, s: SoggettoDettaglio, referente_id, nome: str, valore: str | None, tipi, utente_id) -> None:
    attuale = _recapito_referente(s, referente_id, *tipi)
    if valore is None:
        if attuale:
            raise ErrorePreventivi(f"Il campo {nome} si può correggere, non svuotare")
        return
    if attuale is None:
        # In Italia i cellulari iniziano per 3.
        tipo = TipoRecapito.TELEFONO if nome == "telefono" and not valore.startswith("+393") else tipi[0]
        nuovo = DatiRecapito(tipo=tipo, valore=valore, referente_id=referente_id)
        anagrafiche.aggiungi_recapito(sessione, s.id, nuovo, utente_id)
    elif attuale.valore != valore:
        corretto = DatiRecapito(**{**attuale.model_dump(include=set(DatiRecapito.model_fields)), "valore": valore})
        anagrafiche.modifica_recapito(sessione, attuale.id, corretto, utente_id)


def nuova_versione(sessione: Session, preventivo_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> PreventivoDettaglio:
    """"Modifica" di un preventivo inviato: nuova versione in bozza con le stesse righe e gli stessi testi."""
    p = _preventivo(sessione, preventivo_id, per_modifica=True)
    _controlla_modificabile(p)
    vecchia = _versione(sessione, p.pre_pre_corrente_pre_ver_id)
    if vecchia.pre_ver_stato == StatoVersione.BOZZA:
        raise ErrorePreventivi("La versione corrente è ancora in bozza: si può modificare direttamente")
    numero = max(v.pre_ver_numero for v in repository.versioni_di(sessione, p.pre_pre_id)) + 1
    nuova = _nuova_versione_vuota(sessione, p, numero, utente_id)
    nuova.pre_ver_testo_introduttivo = vecchia.pre_ver_testo_introduttivo
    nuova.pre_ver_condizioni = vecchia.pre_ver_condizioni
    nuova.pre_ver_pagamento = vecchia.pre_ver_pagamento
    nuova.pre_ver_sconto_percentuale = vecchia.pre_ver_sconto_percentuale
    nuova.pre_ver_mostra_iva = vecchia.pre_ver_mostra_iva
    nuova.pre_ver_mostra_uw = vecchia.pre_ver_mostra_uw
    nuova.pre_ver_layout = vecchia.pre_ver_layout
    nuova.pre_ver_schema_iva_agevolata = vecchia.pre_ver_schema_iva_agevolata
    nuova.pre_ver_quota_manodopera = vecchia.pre_ver_quota_manodopera
    nuova.pre_ver_ore_cantiere = vecchia.pre_ver_ore_cantiere
    nuova.pre_ver_base_prezzi = vecchia.pre_ver_base_prezzi
    nuova.pre_ver_detrazione_percentuale = vecchia.pre_ver_detrazione_percentuale
    vecchie = repository.righe_di(sessione, vecchia.pre_ver_id)
    nuovi_id = {r.pre_rig_id: uuid.uuid4() for r in vecchie}
    for r in vecchie:
        copia = Riga(**{k: v for k, v in _colonne(r).items() if not k.endswith(("_creato_il", "_modificato_il"))})
        copia.pre_rig_id = nuovi_id[r.pre_rig_id]
        copia.pre_rig_compresa_in_pre_rig_id = nuovi_id.get(r.pre_rig_compresa_in_pre_rig_id)
        copia.pre_rig_pre_ver_id = nuova.pre_ver_id
        copia.pre_rig_creato_da = copia.pre_rig_modificato_da = utente_id
        sessione.add(copia)
    sessione.flush()
    _ricalcola(sessione, nuova)

    if vecchia.pre_ver_stato == StatoVersione.INVIATA:
        vecchia.pre_ver_stato = StatoVersione.SUPERATA.value
        vecchia.pre_ver_modificato_da = utente_id
    prima = _valori(p)
    p.pre_pre_corrente_pre_ver_id = nuova.pre_ver_id
    p.pre_pre_stato = StatoPreventivo.BOZZA.value
    p.pre_pre_modificato_da = utente_id
    sessione.flush()
    _audit(sessione, "versioni", nuova.pre_ver_id, AzioneAudit.CREA, None, _valori(nuova), utente_id)
    _audit(sessione, "preventivi", p.pre_pre_id, AzioneAudit.MODIFICA, prima, _valori(p), utente_id)
    return get_preventivo(sessione, p.pre_pre_id)


def _colonne(oggetto) -> dict:
    return {c.key: getattr(oggetto, c.key) for c in oggetto.__table__.columns}


def archivia_preventivo(sessione: Session, preventivo_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> PreventivoDettaglio:
    """Cancellazione logica. Un preventivo firmato non si archivia."""
    p = _preventivo(sessione, preventivo_id, per_modifica=True)
    _controlla_modificabile(p)
    prima = _valori(p)
    p.pre_pre_stato = StatoPreventivo.ARCHIVIATO.value
    p.pre_pre_modificato_da = utente_id
    sessione.flush()
    _audit(sessione, "preventivi", p.pre_pre_id, AzioneAudit.ARCHIVIA, prima, _valori(p), utente_id)
    return get_preventivo(sessione, p.pre_pre_id)


def metti_in_archivio(sessione: Session, preventivo_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> PreventivoDettaglio:
    """Archivio (10/12/2026): il preventivo esce dagli elenchi ma tiene il suo stato, anche firmato; si ripristina."""
    p = _preventivo(sessione, preventivo_id, per_modifica=True)
    if p.pre_pre_stato == StatoPreventivo.ARCHIVIATO:
        raise ErrorePreventivi("Il preventivo è eliminato")
    if p.pre_pre_archiviato_il is not None:
        raise ErrorePreventivi("Il preventivo è già in archivio")
    prima = _valori(p)
    p.pre_pre_archiviato_il = _adesso()
    p.pre_pre_modificato_da = utente_id
    sessione.flush()
    _audit(sessione, "preventivi", p.pre_pre_id, AzioneAudit.MODIFICA, prima, _valori(p), utente_id)
    return get_preventivo(sessione, p.pre_pre_id)


def ripristina_da_archivio(
    sessione: Session, preventivo_id: uuid.UUID, utente_id: uuid.UUID | None = None
) -> PreventivoDettaglio:
    p = _preventivo(sessione, preventivo_id, per_modifica=True)
    if p.pre_pre_archiviato_il is None:
        raise ErrorePreventivi("Il preventivo non è in archivio")
    prima = _valori(p)
    p.pre_pre_archiviato_il = None
    p.pre_pre_modificato_da = utente_id
    sessione.flush()
    _audit(sessione, "preventivi", p.pre_pre_id, AzioneAudit.MODIFICA, prima, _valori(p), utente_id)
    return get_preventivo(sessione, p.pre_pre_id)


def nuova_variante(sessione: Session, preventivo_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> PreventivoDettaglio:
    """Variante in corso d'opera: nuovo preventivo collegato a quello firmato (stesso cliente e luogo)."""
    originale = _preventivo(sessione, preventivo_id)
    if originale.pre_pre_stato != StatoPreventivo.FIRMATO:
        raise ErrorePreventivi("Una variante si crea solo da un preventivo firmato")
    dati = NuovoPreventivo(
        soggetto_id=originale.pre_pre_ana_sog_id,
        referenti_id=_referenti_id(originale),
        indirizzo_id=originale.pre_pre_ana_ind_id,
        agente_id=originale.pre_pre_age_age_id,
        responsabile_id=originale.pre_pre_cor_ute_id,
        oggetto=f"Variante al preventivo {originale.pre_pre_numero}",
    )
    return crea_preventivo(sessione, dati, utente_id, variante_di=originale.pre_pre_id)


# =====================================================================
# Righe, sconti, IVA e totali
# =====================================================================


def _da_calcolare(righe) -> list[calcoli.RigaDaCalcolare]:
    """Il limite di sconto si misura sul prezzo scelto: il consigliato, dove è in uso, altrimenti il listino."""
    risultato = []
    for r in righe:
        if isinstance(r, Riga):
            risultato.append(calcoli.RigaDaCalcolare(
                tipo=TipoRiga(r.pre_rig_tipo),
                quantita=r.pre_rig_quantita,
                prezzo_listino=_primo(r.pre_rig_prezzo_consigliato, r.pre_rig_prezzo_listino),
                prezzo_unitario=r.pre_rig_prezzo_unitario,
                sconto_percentuale=r.pre_rig_sconto_percentuale,
                regime_iva=RegimeIva(r.pre_rig_regime_iva) if r.pre_rig_regime_iva else None,
                bene_significativo=r.pre_rig_bene_significativo,
                valore_bene_significativo=r.pre_rig_valore_bene_significativo,
            ))
        else:
            risultato.append(calcoli.RigaDaCalcolare(
                tipo=r.tipo,
                quantita=r.quantita,
                prezzo_listino=_primo(r.prezzo_consigliato, r.prezzo_listino),
                prezzo_unitario=r.prezzo_unitario,
                sconto_percentuale=r.sconto_percentuale,
                regime_iva=r.regime_iva,
                bene_significativo=r.bene_significativo,
                valore_bene_significativo=r.valore_bene_significativo,
            ))
    return risultato


def _primo(*valori: Decimal | None) -> Decimal | None:
    return next((x for x in valori if x is not None), None)


def _controlla_sconti(
    sessione: Session, versione: Versione, righe, sconto_versione, deroga: bool, utente_id
) -> None:
    problemi = calcoli.sconti_oltre_il_limite(_da_calcolare(righe), sconto_versione)
    if not problemi:
        return
    if not deroga:
        raise ScontoOltreLimite("; ".join(problemi) + ". Oltre il 20% serve l'Amministratore")
    _audit(
        sessione, "versioni", versione.pre_ver_id, "deroga_sconto", None,
        {"motivi": problemi, "sconto_versione": str(sconto_versione) if sconto_versione is not None else None},
        utente_id,
    )


def _ricalcola(sessione: Session, versione: Versione) -> None:
    righe = repository.righe_di(sessione, versione.pre_ver_id)
    try:
        risultato = calcoli.calcola(
            _da_calcolare(righe),
            versione.pre_ver_sconto_percentuale,
            versione.pre_ver_quota_manodopera if versione.pre_ver_schema_iva_agevolata else None,
        )
    except calcoli.ErroreCalcolo as e:
        raise ErrorePreventivi(str(e)) from e
    for r, calcolata in zip(righe, risultato.righe, strict=True):
        r.pre_rig_totale = calcolata.totale
        r.pre_rig_aliquota_iva = calcolata.aliquota
    versione.pre_ver_totale_imponibile = risultato.totale_imponibile
    versione.pre_ver_totale_iva = risultato.totale_iva
    versione.pre_ver_totale = risultato.totale
    versione.pre_ver_riepilogo_iva = [
        {k: str(v) for k, v in voce.items()} for voce in risultato.riepilogo_iva
    ]
    sessione.flush()


def _controlla_compresa(posizione: int, r: DatiRiga, righe: list[DatiRiga]) -> None:
    """Importo compreso in un'altra riga (17/12/2026): una riga con importo, diversa e non compresa a sua volta."""
    if r.compresa_in is None:
        return
    if r.tipo not in calcoli.TIPI_CON_IMPORTO or r.compresa_in == posizione or r.compresa_in > len(righe):
        raise ErrorePreventivi(f"Riga {posizione}: la riga in cui è compreso l'importo non è valida")
    principale = righe[r.compresa_in - 1]
    if principale.tipo not in calcoli.TIPI_CON_IMPORTO or principale.compresa_in is not None:
        raise ErrorePreventivi(f"Riga {posizione}: l'importo va compreso in una riga con prezzo, non compresa a sua volta")


def _controlla_riga(posizione: int, r: DatiRiga) -> None:
    if r.tipo == TipoRiga.VOCE_PRODOTTO and (r.configurazione_id is None or not r.voce):
        raise ErrorePreventivi(f"Riga {posizione}: la voce non è collegata a un prodotto")
    if r.tipo in (TipoRiga.PRODOTTO_CONFIGURATO, TipoRiga.VOCE_PRODOTTO):
        if r.configurazione_id is None:
            raise ErrorePreventivi(f"Riga {posizione}: scegli la configurazione del prodotto")
        if r.regime_iva is None:
            raise ErrorePreventivi(f"Riga {posizione}: manca l'IVA")
    if r.tipo in (TipoRiga.LIBERA, TipoRiga.SCONTO):
        if r.prezzo_unitario is None:
            raise ErrorePreventivi(f"Riga {posizione}: manca il prezzo")
        if r.regime_iva is None:
            raise ErrorePreventivi(f"Riga {posizione}: manca l'IVA")
    if r.bene_significativo and r.regime_iva != RegimeIva.MISTA_10_22:
        raise ErrorePreventivi(f"Riga {posizione}: un bene significativo va con l'IVA mista 10/22")
    if r.regime_iva == RegimeIva.MISTA_10_22 and r.bene_significativo and r.valore_bene_significativo is None:
        raise ErrorePreventivi(f"Riga {posizione}: indica il valore del bene significativo")


def _con_configurazione(
    sessione: Session, posizione: int, r: DatiRiga, letti: dict | None = None
) -> tuple[DatiRiga, dict | None]:
    """Per un prodotto configurato o una sua voce: completa la riga con i dati del Configuratore.

    Il prezzo di listino arriva sempre dal Configuratore (per le voci separate, la parte di quella voce:
    §4.2-quater); il prezzo applicato parte dal listino se non indicato. Costo e ore vuoti: stima di partenza.
    Restituisce la riga e, per il serramento, la copia della configurazione.
    """
    if r.tipo not in (TipoRiga.PRODOTTO_CONFIGURATO, TipoRiga.VOCE_PRODOTTO):
        return r.model_copy(update={"configurazione_id": None, "voce": None}), None
    letti = {} if letti is None else letti
    if r.configurazione_id not in letti:
        letti[r.configurazione_id] = configuratore.get_configurazione(sessione, r.configurazione_id)
    cfg = letti[r.configurazione_id]
    if cfg is None:
        raise ErrorePreventivi(f"Riga {posizione}: configurazione non trovata nel Configuratore")
    if cfg.stato in (StatoConfigurazione.SOSTITUITA, StatoConfigurazione.ARCHIVIATA):
        raise ErrorePreventivi(
            f"Riga {posizione}: la configurazione {cfg.codice} v{cfg.versione} è {cfg.stato.value}: usa la versione attuale"
        )
    if cfg.prezzo_unitario_listino is None:
        raise ErrorePreventivi(f"Riga {posizione}: la configurazione {cfg.codice} non ha un prezzo di listino")
    voce = r.voce if r.tipo == TipoRiga.VOCE_PRODOTTO or r.voce in stime.RIGHE_PRODOTTO else None
    listino = stime.listino_voce(cfg, voce)
    if listino is None:
        raise ErrorePreventivi(f"Riga {posizione}: la voce {r.voce} non è più nella configurazione {cfg.codice}")
    copia = cfg.model_dump(mode="json") if r.tipo == TipoRiga.PRODOTTO_CONFIGURATO else None
    if copia is not None:
        # Codice, descrizione e unità di misura si possono scrivere a mano (decisione 09/12/2026); vuoti, partono
        # dal Configuratore e la descrizione dal testo breve.
        descrizione = r.descrizione or descrizioni.essenziale(copia) or cfg.descrizione
    else:
        descrizione = r.descrizione or stime.testo_di(cfg, voce) or voce
    aggiorna = {
        "voce": voce,
        "codice": r.codice or cfg.codice,
        "descrizione": descrizione,
        "unita_misura": r.unita_misura or cfg.unita_misura,
        "quantita": r.quantita if r.quantita is not None else cfg.quantita,
        "prezzo_listino": listino,
        "prezzo_unitario": r.prezzo_unitario if r.prezzo_unitario is not None else listino,
    }
    # Stima di partenza: righe senza costi, o con la stima non corretta a mano (si aggiorna alle regole attuali).
    if r.costi_stimati or (r.costo_materiale is None and r.ore_officina is None and r.ore_montaggio is None):
        aggiorna |= stime.stima_voce(cfg, voce, listino, _dal_listino(sessione, cfg.prodotto_id, letti))
    return r.model_copy(update=aggiorna), copia


def _dal_listino(sessione: Session, prodotto_id: uuid.UUID, letti: dict) -> bool:
    """Vero per gli articoli del listino Tomellini (.LST) e per quelli creati in "Articoli": niente ore né costo
    automatici (Mattia, 22/12/2026)."""
    chiave = ("dal_listino", prodotto_id)
    if chiave not in letti:
        prodotto = configuratore.get_prodotto(sessione, prodotto_id)
        letti[chiave] = bool(prodotto and prodotto.codice_esterno)
    return letti[chiave]


def _prodotto(sessione: Session, prodotto_id: uuid.UUID, letti: dict | None) -> ProdottoDettaglio | None:
    """Articolo del Configuratore. letti: quelli già letti nella stessa operazione, perché ogni lettura prende tutti
    i prezzi dell'articolo."""
    if letti is None:
        return configuratore.get_prodotto(sessione, prodotto_id)
    if prodotto_id not in letti:
        letti[prodotto_id] = configuratore.get_prodotto(sessione, prodotto_id)
    return letti[prodotto_id]


def voci_configurazione(sessione: Session, cfg_cnf_id: uuid.UUID, letti: dict | None = None) -> list[DatiRiga]:
    """Righe di un prodotto da aggiungere al preventivo: serramento e voci separate, con prezzi e stime (§4.2-quater)."""
    cfg = leggi_configurazione(sessione, cfg_cnf_id)
    if cfg.prezzo_unitario_listino is None:
        raise ErrorePreventivi(f"La configurazione {cfg.codice} non ha un prezzo di listino")
    prodotto = _prodotto(sessione, cfg.prodotto_id, letti)
    ordine = [o.codice for o in prodotto.opzioni] if prodotto else None
    righe = stime.voci_prodotto(cfg, descrizioni.essenziale(cfg.model_dump(mode="json")) or cfg.descrizione, ordine,
                                bool(prodotto and prodotto.codice_esterno))
    # Articolo da non stampare (spec 03 R.5, 17/12/2026): valore proposto per tutte le sue righe, modificabile.
    return [r.model_copy(update={"nascondi_pdf": cfg.nascondi_pdf}) for r in righe]


def _chiave_costi(tipo, configurazione_id, voce, codice, descrizione) -> tuple:
    if configurazione_id is not None:
        return ("prodotto", str(configurazione_id), voce)
    return (str(tipo), codice, descrizione)


def _con_costi_precedenti(righe: list[DatiRiga], vecchie: list[Riga]) -> list[DatiRiga]:
    """Per chi non vede i costi (Agenti): costo e ore restano quelli già salvati sulla stessa riga."""
    salvati = {
        _chiave_costi(v.pre_rig_tipo, v.pre_rig_cfg_cnf_id, v.pre_rig_voce, v.pre_rig_codice, v.pre_rig_descrizione): v
        for v in vecchie
    }
    risultato = []
    for r in righe:
        v = salvati.get(_chiave_costi(r.tipo.value, r.configurazione_id, r.voce, r.codice, r.descrizione))
        risultato.append(r.model_copy(update={
            "costo_materiale": v.pre_rig_costo_materiale if v else None,
            "ore_officina": v.pre_rig_ore_officina if v else None,
            "ore_montaggio": v.pre_rig_ore_montaggio if v else None,
            "costi_stimati": v.pre_rig_costi_stimati if v else False,
        }))
    return risultato


def _senza_trasporto(righe: list[DatiRiga]) -> list[DatiRiga]:
    """La voce Trasporto del Configuratore non esiste più nei preventivi (§4.2-decies). compresa_in è una posizione:
    si ricalcola su quelle rimaste."""
    if not any(stime.e_trasporto(r.voce) for r in righe):
        return righe
    nuove_posizioni: dict[int, int] = {}
    rimaste = []
    for posizione, r in enumerate(righe, start=1):
        if not stime.e_trasporto(r.voce):
            rimaste.append(r)
            nuove_posizioni[posizione] = len(rimaste)
    return [r.model_copy(update={"compresa_in": nuove_posizioni.get(r.compresa_in)}) for r in rimaste]


def togli_trasporto(sessione: Session, versione_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> VersioneInfo:
    """All'apertura di una bozza di prima del 29/12/2026: via la voce Trasporto, tutto il resto non cambia.

    La deroga sullo sconto è ammessa perché gli sconti sono quelli già salvati: scende solo il totale di listino.
    """
    v, p = _versione_e_preventivo(sessione, versione_id)
    _controlla_modificabile(p)
    _controlla_bozza(v)
    if not any(stime.e_trasporto(r.pre_rig_voce) for r in repository.righe_di(sessione, v.pre_ver_id)):
        return get_versione(sessione, versione_id)
    return imposta_righe(
        sessione, versione_id, righe_da_modificare(get_versione(sessione, versione_id)), utente_id, deroga_sconto=True
    )


# =====================================================================
# Ore di cantiere (§4.2-decies, 29/12/2026)
# =====================================================================

ALTRO_LAVORO = "altro_lavoro"  # ore delle righe scritte a mano: nessuna stima


def _ore_cantiere(
    sessione: Session, v: Versione, righe: list[tuple[uuid.UUID, Decimal]] | None = None
) -> OreCantiere:
    """righe: (configurazione, quantità) da contare al posto di quelle salvate nella versione."""
    if righe is None:
        righe = [
            (r.pre_rig_cfg_cnf_id, Decimal("1") if r.pre_rig_quantita is None else r.pre_rig_quantita)
            for r in _prodotti_di(repository.righe_di(sessione, v.pre_ver_id))
        ]
    correzioni = v.pre_ver_ore_cantiere or {}
    stimati = [
        (x.gruppo, x.nome, x.pezzi, x.operatori, x.ore, x.stimata)
        for x in configuratore.ore_cantiere(sessione, righe).voci
    ]
    gruppi = []
    for gruppo, nome, pezzi, operatori_stima, ore_stima, stimata in [
        *stimati, (ALTRO_LAVORO, "Altro lavoro", None, 1, ZERO, False),
    ]:
        c = correzioni.get(gruppo)
        operatori = c["operatori"] if c else operatori_stima
        ore = Decimal(c["ore"]) if c else ore_stima
        gruppi.append(GruppoOreCantiere(
            gruppo=gruppo, nome=nome, pezzi=pezzi, operatori=operatori, ore=ore, ore_lavoro=operatori * ore,
            operatori_stima=operatori_stima, ore_stima=ore_stima, stimata=stimata, corretto=c is not None,
        ))
    totale = sum((g.ore_lavoro for g in gruppi), ZERO)
    return OreCantiere(gruppi=gruppi, ore_totali=totale, importo_consigliato=stime.importo_montaggio(totale))


def ore_cantiere(sessione: Session, versione_id: uuid.UUID) -> OreCantiere:
    """Ore di cantiere di tutto il preventivo: stima del Configuratore con le correzioni dell'ufficio."""
    return _ore_cantiere(sessione, _versione(sessione, versione_id))


def correggi_ore_cantiere(
    sessione: Session, versione_id: uuid.UUID, dati: CorrezioneOreCantiere, utente_id: uuid.UUID | None = None
) -> OreCantiere:
    """Cambia operatori e ore di un gruppo, o lo riporta alla stima. Cambiano solo i prezzi delle
    posizioni a consigliato, che comprendono la loro quota di montaggio."""
    v, p = _versione_e_preventivo(sessione, versione_id)
    _controlla_modificabile(p)
    _controlla_bozza(v)
    if dati.gruppo not in {g.gruppo for g in _ore_cantiere(sessione, v).gruppi}:
        raise ErrorePreventivi("Questo lavoro non è più nel preventivo: ricarica la pagina")
    if (dati.operatori is None) != (dati.ore is None):
        raise ErrorePreventivi("Indica sia gli operatori sia le ore")
    prima = v.pre_ver_ore_cantiere
    correzioni = {k: x for k, x in (prima or {}).items() if k != dati.gruppo}
    if dati.operatori is not None:
        correzioni[dati.gruppo] = {"operatori": dati.operatori, "ore": str(dati.ore)}
    v.pre_ver_ore_cantiere = correzioni or None
    v.pre_ver_modificato_da = utente_id
    sessione.flush()
    _audit(sessione, "versioni", v.pre_ver_id, AzioneAudit.MODIFICA, {"pre_ver_ore_cantiere": prima},
           {"pre_ver_ore_cantiere": v.pre_ver_ore_cantiere}, utente_id)
    righe = righe_da_modificare(get_versione(sessione, versione_id))
    if any(r.base_prezzo == BasePrezzo.CONSIGLIATO for r in righe):
        salvate = repository.righe_di(sessione, v.pre_ver_id)
        _salva_prezzi(sessione, v, _con_base_prezzi(sessione, v, righe, _cambiate(sessione, salvate)), utente_id)
    return _ore_cantiere(sessione, v)


# =====================================================================
# Listino o consigliato (§4.2-terdecies, 29/12/2026)
# =====================================================================


def _prezzo_a_mano(r: DatiRiga) -> bool:
    return r.prezzo_unitario is not None and r.prezzo_unitario != _primo(r.prezzo_consigliato, r.prezzo_listino)


def _con_scelta_precedente(
    righe: list[DatiRiga], vecchie: list[Riga], rifatte: frozenset[uuid.UUID]
) -> list[DatiRiga]:
    """Riprende dalle righe salvate la scelta tra listino e consigliato quando chi salva non la manda: gli Agenti,
    che non la vedono, e le posizioni rifatte."""
    basi = {r.pre_rig_cfg_cnf_id: r.pre_rig_base_prezzo for r in _prodotti_di(vecchie)}
    consigliati = {(r.pre_rig_cfg_cnf_id, r.pre_rig_voce): r.pre_rig_prezzo_consigliato for r in vecchie}
    risultato = []
    for r in righe:
        aggiorna: dict = {}
        if r.tipo == TipoRiga.PRODOTTO_CONFIGURATO and r.base_prezzo is None and basi.get(r.configurazione_id):
            aggiorna["base_prezzo"] = BasePrezzo(basi[r.configurazione_id])
        if r.prezzo_consigliato is None and r.configurazione_id not in rifatte and r.prezzo_unitario is not None:
            salvato = consigliati.get((r.configurazione_id, r.voce))
            if salvato == r.prezzo_unitario:
                aggiorna["prezzo_consigliato"] = salvato
        risultato.append(r.model_copy(update=aggiorna) if aggiorna else r)
    return risultato


def _cambiate(sessione: Session, righe: list[Riga]) -> frozenset[uuid.UUID]:
    """Posizioni cambiate nel Configuratore e non ancora aggiornate: i consigliati di oggi non sono i loro."""
    return frozenset(
        r.pre_rig_cfg_cnf_id for r in _prodotti_di(righe)
        if _cambiata(r.pre_rig_configurazione_snapshot, configuratore.get_configurazione(sessione, r.pre_rig_cfg_cnf_id))
    )


# Leggere i consigliati costa circa 0,2 s a posizione, perché il Configuratore rilegge tutto il listino: si tengono per
# poco, così scegliere, cambiare le ore e salvare di seguito non li rilegge ogni volta.
DURATA_FONTI = 120  # secondi
_fonti_lette: dict[tuple, tuple[float, list]] = {}


def _fonti_consigliate(sessione: Session, cfg: ConfigurazionePrezzata) -> list:
    adesso = time.monotonic()
    chiave = (cfg.id, _oggi(), repr(_forma(cfg.model_dump(mode="json"))))
    if chiave not in _fonti_lette or adesso - _fonti_lette[chiave][0] > DURATA_FONTI:
        for vecchia in [k for k, (letta, _) in list(_fonti_lette.items()) if adesso - letta > DURATA_FONTI]:
            _fonti_lette.pop(vecchia, None)
        _fonti_lette[chiave] = (adesso, configuratore.fonti_consigliate(sessione, cfg.id))
    return _fonti_lette[chiave][1]


def _posizioni_base(
    sessione: Session, v: Versione, righe: list[DatiRiga], quali: set[uuid.UUID], letti: dict, tutte_le_voci: bool = False
) -> tuple[dict[uuid.UUID, base_prezzi.PosizioneBase], Decimal]:
    """Le posizioni indicate con i consigliati di oggi e le loro ore di cantiere, e le ore di "Altro lavoro".

    Le ore si contano sempre su tutto il preventivo e si dividono per i pezzi, così lo scaglione dei serramenti resta
    giusto anche se solo una parte è a consigliato. tutte_le_voci: anche quelle con il prezzo scritto a mano.
    """
    if not quali:
        return {}, ZERO
    prodotti = [
        (r.configurazione_id, Decimal("1") if r.quantita is None else r.quantita)
        for r in righe if r.tipo == TipoRiga.PRODOTTO_CONFIGURATO
    ]
    ore = {g.gruppo: g for g in _ore_cantiere(sessione, v, prodotti).gruppi}
    posizioni = {}
    for id_cfg, quantita in prodotti:
        if id_cfg not in quali:
            continue
        if id_cfg not in letti:
            letta = configuratore.get_configurazione(sessione, id_cfg)
            letti[id_cfg] = (letta, _fonti_consigliate(sessione, letta) if letta else [])
        cfg, fonti = letti[id_cfg]
        voci = [
            base_prezzi.VoceBase(
                quantita=Decimal("1") if r.quantita is None else r.quantita,
                listino=r.prezzo_listino or ZERO,
                consigliato=pdf_interno.consigliato_da(_fonti_voce(cfg, r.voce, fonti)).importo if cfg else None,
                a_mano=not tutte_le_voci and _prezzo_a_mano(r),
            )
            for r in _gruppo(righe, id_cfg)
        ]
        sue = sum(
            (ore[x.gruppo].ore_lavoro * x.pezzi / ore[x.gruppo].pezzi
             for x in configuratore.ore_cantiere(sessione, [(id_cfg, quantita)]).voci if ore[x.gruppo].pezzi),
            ZERO,
        )
        posizioni[id_cfg] = base_prezzi.PosizioneBase(voci=voci, ore=sue)
    return posizioni, ore[ALTRO_LAVORO].ore_lavoro


def _con_base_prezzi(
    sessione: Session, v: Versione, righe: list[DatiRiga], tenute: frozenset[uuid.UUID] = frozenset(),
    forzate: dict[uuid.UUID, BasePrezzo] | None = None, letti: dict | None = None,
) -> list[DatiRiga]:
    """Prezzo di ogni voce secondo la scelta della sua posizione. I prezzi scritti a mano non cambiano mai.

    tenute: posizioni ancora da aggiornare dal Configuratore, a consigliato restano con i prezzi che hanno.
    forzate: scelta nuova di alcune posizioni.
    """
    letti = {} if letti is None else letti
    basi: dict[uuid.UUID, BasePrezzo] = {}
    ferme: set[uuid.UUID] = set()
    for r in righe:
        if r.tipo != TipoRiga.PRODOTTO_CONFIGURATO:
            continue
        attuale = r.base_prezzo or BasePrezzo(v.pre_ver_base_prezzi or BasePrezzo.LISTINO)
        basi[r.configurazione_id] = (forzate or {}).get(r.configurazione_id, attuale)
        if r.configurazione_id in tenute and basi[r.configurazione_id] == BasePrezzo.CONSIGLIATO:
            ferme.add(r.configurazione_id)
            basi[r.configurazione_id] = attuale
    quali = {c for c, base in basi.items() if base == BasePrezzo.CONSIGLIATO and c not in ferme}
    posizioni, altro = _posizioni_base(sessione, v, righe, quali, letti)
    for c in list(posizioni):
        # Prezzo di oggi non calcolabile (es. articolo archiviato): restano i prezzi già scelti.
        if not letti[c][1] and any(r.prezzo_consigliato is not None for r in _gruppo(righe, c)):
            ferme.add(c)
            del posizioni[c]
        elif all(x.consigliato is None for x in posizioni[c].voci):
            basi[c] = BasePrezzo.LISTINO
            del posizioni[c]
    nuovi = {
        c: iter(base_prezzi.prezzi(p, montaggio))
        for (c, p), montaggio in zip(posizioni.items(), base_prezzi.montaggi(list(posizioni.values()), altro), strict=True)
    }
    risultato = []
    for r in righe:
        c = r.configurazione_id
        if c not in basi:
            risultato.append(r.model_copy(update={"base_prezzo": None, "prezzo_consigliato": None}))
        elif c in ferme:
            risultato.append(r.model_copy(update={"base_prezzo": basi[c]}))
        else:
            consigliato = next(nuovi[c]) if c in nuovi else None
            aggiorna = {"base_prezzo": basi[c], "prezzo_consigliato": consigliato}
            if not _prezzo_a_mano(r):
                aggiorna["prezzo_unitario"] = _primo(consigliato, r.prezzo_listino)
            risultato.append(r.model_copy(update=aggiorna))
    return risultato


def _salva_prezzi(sessione: Session, v: Versione, nuove: list[DatiRiga], utente_id: uuid.UUID | None) -> None:
    """Scrive sulle righe salvate, nello stesso ordine, solo la scelta e i prezzi."""
    righe = repository.righe_di(sessione, v.pre_ver_id)
    prima = [_valori(r) for r in righe]
    for r, n in zip(righe, nuove, strict=True):
        r.pre_rig_base_prezzo = n.base_prezzo.value if n.base_prezzo else None
        r.pre_rig_prezzo_consigliato = n.prezzo_consigliato
        r.pre_rig_prezzo_unitario = n.prezzo_unitario
        r.pre_rig_modificato_da = utente_id
    v.pre_ver_modificato_da = utente_id
    _ricalcola(sessione, v)
    _audit(sessione, "righe", v.pre_ver_id, AzioneAudit.MODIFICA, {"righe": prima},
           {"righe": [_valori(r) for r in righe]}, utente_id)


def scegli_prezzi(
    sessione: Session, versione_id: uuid.UUID, dati: SceltaBasePrezzi, utente_id: uuid.UUID | None = None,
    deroga_sconto: bool = False,
) -> VersioneInfo:
    """Passa al listino o al consigliato tutto il preventivo, o una sola posizione."""
    v, p = _versione_e_preventivo(sessione, versione_id)
    _controlla_modificabile(p)
    _controlla_bozza(v)
    righe = righe_da_modificare(get_versione(sessione, versione_id))
    presenti = {r.configurazione_id for r in righe if r.tipo == TipoRiga.PRODOTTO_CONFIGURATO}
    una = dati.configurazione_id
    if una is not None and una not in presenti:
        raise ErrorePreventivi("Questa posizione non è più nel preventivo: ricarica la pagina")
    cambiate = _cambiate(sessione, repository.righe_di(sessione, v.pre_ver_id))
    if una in cambiate and dati.base == BasePrezzo.CONSIGLIATO:
        raise ErrorePreventivi("La posizione è cambiata nel Configuratore: aprila con Modifica e salvala, poi scegli il prezzo")
    quali = presenti if una is None else {una}
    nuove = _con_base_prezzi(sessione, v, righe, cambiate, dict.fromkeys(quali, dati.base))
    if una is not None and all(r.base_prezzo != dati.base for r in _gruppo(nuove, una)):
        raise ErrorePreventivi("Nessuna voce di questa posizione ha un prezzo consigliato")
    _controlla_sconti(sessione, v, nuove, v.pre_ver_sconto_percentuale, deroga_sconto, utente_id)
    if una is None and v.pre_ver_base_prezzi != dati.base:
        prima = v.pre_ver_base_prezzi
        v.pre_ver_base_prezzi = dati.base.value
        _audit(sessione, "versioni", v.pre_ver_id, AzioneAudit.MODIFICA, {"pre_ver_base_prezzi": prima},
               {"pre_ver_base_prezzi": dati.base.value}, utente_id)
    _salva_prezzi(sessione, v, nuove, utente_id)
    return get_versione(sessione, v.pre_ver_id)


def _imponibile(v: Versione, righe: list[DatiRiga]) -> Decimal | None:
    try:
        return calcoli.calcola(_da_calcolare(righe), v.pre_ver_sconto_percentuale).totale_imponibile
    except calcoli.ErroreCalcolo:
        return None


# Oltre questo sconto il consigliato non copre più i costi con le spese generali: l'utile è il 20% (1 − 1/1,20).
SCONTO_SENZA_UTILE = Decimal(1) / Decimal(6)


def _sotto_i_costi(v: Versione, righe: list[DatiRiga]) -> bool:
    totale = 1 - (v.pre_ver_sconto_percentuale or ZERO) / 100
    return any(
        r.prezzo_consigliato
        and 1 - (r.prezzo_unitario or ZERO) * (1 - (r.sconto_percentuale or ZERO) / 100) * totale / r.prezzo_consigliato
        > SCONTO_SENZA_UTILE
        for r in righe
    )


def prezzi_versione(sessione: Session, versione_id: uuid.UUID) -> PrezziVersione:
    """Scelta di ogni posizione e, in bozza, l'imponibile che si avrebbe tutto a listino e tutto a consigliato."""
    v = _versione(sessione, versione_id)
    salvate = repository.righe_di(sessione, v.pre_ver_id)
    righe = righe_da_modificare(get_versione(sessione, versione_id))
    basi = {r.configurazione_id: r.base_prezzo for r in righe if r.tipo == TipoRiga.PRODOTTO_CONFIGURATO}
    scelte = set(basi.values())
    esito = PrezziVersione(
        base=scelte.pop() if len(scelte) == 1 else (None if scelte else v.pre_ver_base_prezzi or BasePrezzo.LISTINO),
        imponibile_listino=None, imponibile_consigliato=None, sconto_sotto_i_costi=_sotto_i_costi(v, righe),
    )
    if v.pre_ver_stato != StatoVersione.BOZZA:
        esito.posizioni = [PosizionePrezzi(configurazione_id=c, base=b, ha_consigliato=True) for c, b in basi.items()]
        return esito
    letti: dict = {}
    cambiate = _cambiate(sessione, salvate)
    listino, consigliato = (
        _con_base_prezzi(sessione, v, righe, cambiate, dict.fromkeys(basi, base), letti) for base in BasePrezzo
    )
    esito.imponibile_listino, esito.imponibile_consigliato = _imponibile(v, listino), _imponibile(v, consigliato)
    if BasePrezzo.CONSIGLIATO in basi.values():
        oggi = _imponibile(v, _con_base_prezzi(sessione, v, righe, cambiate, None, letti))
        if oggi != _imponibile(v, righe):
            esito.imponibile_aggiornato = oggi
    a_consigliato = {c for c, b in basi.items() if b == BasePrezzo.CONSIGLIATO}
    posizioni, altro = _posizioni_base(sessione, v, righe, a_consigliato, letti)
    montaggi = dict(zip(posizioni, base_prezzi.montaggi(list(posizioni.values()), altro), strict=True))
    for c, base in basi.items():
        gruppo = _gruppo(consigliato, c)
        esito.posizioni.append(PosizionePrezzi(
            configurazione_id=c, base=base,
            ha_consigliato=any(r.prezzo_consigliato is not None for r in gruppo),
            senza_consigliato=sum(1 for r in gruppo if r.prezzo_consigliato is None and r.prezzo_listino),
            a_mano=sum(1 for r in _gruppo(righe, c) if _prezzo_a_mano(r)),
            montaggio=montaggi.get(c, ZERO),
        ))
    return esito


def _montaggio_consigliato(sessione: Session, v: Versione, righe: list[DatiRiga], letti: dict) -> Decimal:
    """Montaggio da aggiungere se tutto il preventivo fosse a consigliato: le voci senza consigliato, contate a
    listino, lo comprendono già."""
    quali = {r.configurazione_id for r in righe if r.tipo == TipoRiga.PRODOTTO_CONFIGURATO}
    posizioni, altro = _posizioni_base(sessione, v, righe, quali, letti, tutte_le_voci=True)
    return sum(base_prezzi.montaggi(list(posizioni.values()), altro), ZERO)


def imposta_righe(
    sessione: Session,
    versione_id: uuid.UUID,
    righe: list[DatiRiga],
    utente_id: uuid.UUID | None = None,
    deroga_sconto: bool = False,
    vede_costi: bool = True,
    rifatte: frozenset[uuid.UUID] = frozenset(),
) -> VersioneInfo:
    """Sostituisce tutte le righe di una versione in bozza, nell'ordine dato, e ricalcola i totali.

    Le righe precedenti restano nello storico di core.audit. Senza vede_costi (Agenti) costo e ore inviati si
    ignorano: restano quelli già salvati, o la stima per le righe nuove (§4.2-quater).
    rifatte: configurazioni le cui righe sono appena state ricavate dal Configuratore.
    """
    v, p = _versione_e_preventivo(sessione, versione_id)
    _controlla_modificabile(p)
    _controlla_bozza(v)
    righe = _senza_trasporto(righe)
    for posizione, r in enumerate(righe, start=1):
        _controlla_riga(posizione, r)
        _controlla_compresa(posizione, r, righe)
    serramenti = {r.configurazione_id for r in righe if r.tipo == TipoRiga.PRODOTTO_CONFIGURATO}
    for posizione, r in enumerate(righe, start=1):
        if r.tipo == TipoRiga.VOCE_PRODOTTO and r.configurazione_id not in serramenti:
            raise ErrorePreventivi(f"Riga {posizione}: la voce non ha più il suo prodotto nel preventivo")
    if not vede_costi:
        righe = _con_costi_precedenti(righe, repository.righe_di(sessione, v.pre_ver_id))
    salvate = repository.righe_di(sessione, v.pre_ver_id)
    righe = _con_scelta_precedente(righe, salvate, rifatte)
    letti: dict = _copie_da_tenere(sessione, righe, salvate, rifatte)
    tenute = frozenset(letti)
    complete = [_con_configurazione(sessione, posizione, r, letti) for posizione, r in enumerate(righe, start=1)]
    righe = _con_base_prezzi(sessione, v, [r for r, _ in complete], tenute)
    complete = [(r, copia) for r, (_, copia) in zip(righe, complete, strict=True)]
    _controlla_sconti(sessione, v, righe, v.pre_ver_sconto_percentuale, deroga_sconto, utente_id)

    prima = [_valori(r) for r in repository.righe_di(sessione, v.pre_ver_id)]
    for vecchia in repository.righe_di(sessione, v.pre_ver_id):
        sessione.delete(vecchia)
    sessione.flush()
    nuovi_id = [uuid.uuid4() for _ in complete]
    for ordine, (r, snapshot) in enumerate(complete, start=1):
        sessione.add(Riga(
            pre_rig_id=nuovi_id[ordine - 1],
            pre_rig_pre_ver_id=v.pre_ver_id,
            pre_rig_ordine=ordine,
            pre_rig_tipo=r.tipo.value,
            pre_rig_codice=r.codice,
            pre_rig_descrizione=r.descrizione,
            pre_rig_unita_misura=r.unita_misura,
            pre_rig_quantita=r.quantita,
            pre_rig_prezzo_listino=r.prezzo_listino,
            pre_rig_prezzo_unitario=r.prezzo_unitario,
            pre_rig_sconto_percentuale=r.sconto_percentuale,
            pre_rig_regime_iva=r.regime_iva.value if r.regime_iva else None,
            pre_rig_bene_significativo=r.bene_significativo,
            pre_rig_valore_bene_significativo=r.valore_bene_significativo,
            pre_rig_cfg_cnf_id=r.configurazione_id,
            pre_rig_configurazione_snapshot=snapshot,
            pre_rig_voce=r.voce,
            pre_rig_costo_materiale=r.costo_materiale,
            pre_rig_ore_officina=r.ore_officina,
            pre_rig_ore_montaggio=r.ore_montaggio,
            pre_rig_costi_stimati=r.costi_stimati,
            pre_rig_locale=(r.locale or "").strip() or None,
            pre_rig_nascondi_pdf=r.nascondi_pdf,
            pre_rig_compresa_in_pre_rig_id=nuovi_id[r.compresa_in - 1] if r.compresa_in else None,
            pre_rig_disegno_cor_doc_id=r.disegno_documento_id,
            pre_rig_base_prezzo=r.base_prezzo.value if r.base_prezzo else None,
            pre_rig_prezzo_consigliato=r.prezzo_consigliato,
            pre_rig_detraibile=r.detraibile,
            pre_rig_creato_da=utente_id,
            pre_rig_modificato_da=utente_id,
        ))
    sessione.flush()
    _ricalcola(sessione, v)
    v.pre_ver_modificato_da = utente_id
    dopo = [_valori(r) for r in repository.righe_di(sessione, v.pre_ver_id)]
    _audit(sessione, "righe", v.pre_ver_id, AzioneAudit.MODIFICA, {"righe": prima}, {"righe": dopo}, utente_id)
    return get_versione(sessione, v.pre_ver_id)


# =====================================================================
# Scelte di base di un articolo e modifica in blocco (§4.2-septies e §4.8, 22/12/2026)
# =====================================================================

# Varianti che dipendono da un'altra: tolta la principale si tolgono anche loro, come nel Configuratore.
VARIANTI_DIPENDENTI = {
    "TOM_PERSIANE_NEW": ("TOM_PROFILO_PERSIAN", "TOM_TINTA_SCURI_NEW"),
    "TOM_TAPPARELLE": ("COLORE_TAPPARELLA", "COLORE_TAPPARELLA_RAL"),
}


def ante_di_base(prodotto: ProdottoDettaglio) -> list[Anta]:
    """Ante di partenza di un serramento del listino, dal nome della voce ("2 ante", "fissa"), come nel
    Configuratore. Vuoto per gli altri articoli: porte, persiane ecc. le ricava il Configuratore."""
    if not prodotto.codice_esterno or prodotto.tipo_disegno != "finestra":
        return []
    trovate = re.search(r"(\d)\s*ant[ae]\b", prodotto.nome, re.IGNORECASE)
    numero = int(trovate.group(1)) if trovate else 0
    if not numero and re.search(r"\bfiss[oa]\b", prodotto.nome, re.IGNORECASE):
        return [Anta(apertura=AperturaAnta.FISSA)]
    numero = numero or 1
    return [
        Anta(apertura=AperturaAnta.BATTENTE,
             lato=LatoCerniere.SINISTRA if i < numero / 2 else LatoCerniere.DESTRA)
        for i in range(numero)
    ]


def scelte_di_base(
    prodotto: ProdottoDettaglio, scelte: dict[str, Scelta], proposte: bool = True, gia_viste: set[str] = frozenset()
) -> tuple[list[tuple], list]:
    """Cosa manca alle scelte di un articolo: (opzione, valore) da mettere di base e opzioni obbligatorie senza un
    valore di base. proposte: anche quelle già spuntate nel Configuratore (es. serratura delle porte), tranne
    le opzioni in gia_viste, dove l'ufficio ha già deciso."""
    aggiunte, mancanti = [], []
    for o in prodotto.opzioni:
        scelta = scelte.get(o.codice)
        if not o.visibile or (scelta is not None and (scelta.valori or scelta.testo)):
            continue
        predefinito = next((v for v in o.valori if v.id == o.predefinito_id), None)
        if o.obbligatoria:
            if predefinito is not None:
                aggiunte.append((o, predefinito))
            else:
                mancanti.append(o)
        elif proposte and o.codice not in gia_viste:
            aggiunte += [(o, v) for v in o.valori if v.codice in o.valori_proposti]
    return aggiunte, mancanti


def righe_da_modificare(versione: VersioneInfo) -> list[DatiRiga]:
    """Le righe di una versione nel formato di imposta_righe."""
    campi = set(DatiRiga.model_fields)
    return [DatiRiga(**r.model_dump(include=campi)) for r in versione.righe]


def _righe_in_bozza(sessione: Session, versione_id: uuid.UUID, richiesta: RichiestaBlocco) -> list[DatiRiga]:
    v, p = _versione_e_preventivo(sessione, versione_id)
    _controlla_modificabile(p)
    _controlla_bozza(v)
    if richiesta.articolo_id is None and not richiesta.varianti:
        raise ErrorePreventivi("Scegli la voce o almeno una variante da cambiare")
    righe = righe_da_modificare(get_versione(sessione, versione_id))
    presenti = {r.configurazione_id for r in righe if r.tipo == TipoRiga.PRODOTTO_CONFIGURATO}
    if set(richiesta.configurazioni) - presenti:
        raise ErrorePreventivi("Una delle posizioni scelte non è più nel preventivo: ricarica la pagina")
    return righe


def _dati_blocco(
    sessione: Session, cfg: ConfigurazionePrezzata, quantita: Decimal | None, richiesta: RichiestaBlocco, letti: dict
) -> tuple[DatiConfigurazione, ProdottoDettaglio, bool, list[str], list[str]]:
    """Dati della configurazione dopo la modifica: (dati, articolo, cambia, problemi, avvisi)."""
    problemi: list[str] = []
    avvisi: list[str] = []
    dati = _dati_da_configurazione(cfg)
    if quantita:  # la quantità può essere stata cambiata nelle Righe dettagliate
        dati.quantita = quantita
    prodotto = _prodotto(sessione, richiesta.articolo_id or cfg.prodotto_id, letti)
    if prodotto is None:
        raise ErrorePreventivi("Articolo non trovato nel Configuratore")
    altro_articolo = prodotto.id != cfg.prodotto_id
    cambia = altro_articolo
    scelte = {s.opzione: s for s in dati.scelte}
    if altro_articolo:
        vecchio = _prodotto(sessione, cfg.prodotto_id, letti)
        opzioni = {o.codice: {v.codice for v in o.valori} for o in prodotto.opzioni}
        nomi = {o.codice: o.nome for o in vecchio.opzioni} if vecchio else {}
        tenute: dict[str, Scelta] = {}
        for codice, s in scelte.items():
            valori = [x for x in s.valori if x in opzioni.get(codice, set())]
            if valori or (s.testo and codice in opzioni):
                tenute[codice] = s.model_copy(update={"valori": valori})
            elif nomi.get(codice):
                avvisi.append(f"{nomi[codice]}: la scelta di prima non c'è nella nuova voce")
        scelte = tenute
        dati.prodotto_id = prodotto.id
        nuove_ante = ante_di_base(prodotto)
        # Stesse ante: restano aperture e lati già scelti.
        fisse = {AperturaAnta.FISSA, AperturaAnta.FISSA_TELAIO}
        stesse = len(nuove_ante) == len(dati.ante) and (
            [a.apertura in fisse for a in nuove_ante] == [a.apertura in fisse for a in dati.ante])
        if not nuove_ante or not stesse:
            dati.ante = nuove_ante
        if prodotto.tipo_disegno != "finestra":
            dati.altezza_sopraluce_mm = None
            dati.varianti_disegno = {}
    else:
        vecchio = prodotto

    per_codice = {o.codice: o for o in prodotto.opzioni if o.visibile}
    toccate: set[str] = set()
    for variante in richiesta.varianti:
        o = per_codice.get(variante.opzione)
        if o is None:
            avvisi.append(f"{variante.nome or variante.opzione}: questa voce non ha la variante, resta com'è")
            continue
        ammessi = {v.codice for v in o.valori}
        if any(x not in ammessi for x in variante.valori):
            avvisi.append(f"{o.nome}: la scelta non c'è in questa voce, resta com'è")
            continue
        if len(variante.valori) > 1 and o.tipo != TipoOpzione.SCELTA_MULTIPLA:
            problemi.append(f"{o.nome}: si può scegliere un solo valore")
            continue
        prima = scelte.get(o.codice)
        if set(prima.valori if prima else []) != set(variante.valori):
            cambia = True
        toccate.add(o.codice)
        if variante.valori:
            scelte[o.codice] = Scelta(opzione=o.codice, valori=variante.valori)
        else:
            scelte.pop(o.codice, None)
            for figlia in VARIANTI_DIPENDENTI.get(o.codice, ()):
                scelte.pop(figlia, None)

    gia_viste = {o.codice for o in vecchio.opzioni} | toccate if vecchio else toccate
    aggiunte, mancanti = scelte_di_base(prodotto, scelte, proposte=altro_articolo, gia_viste=gia_viste)
    for o, v in aggiunte:
        s = scelte.setdefault(o.codice, Scelta(opzione=o.codice))
        s.valori.append(v.codice)
        avvisi.append(f"{o.nome}: messa la scelta di base ({v.nome})")
    problemi += [f"Manca la scelta obbligatoria: {o.nome}" for o in mancanti]
    dati.scelte = list(scelte.values())
    return dati, prodotto, cambia, problemi, list(dict.fromkeys(avvisi))


def _gruppo(righe: list[DatiRiga], configurazione_id: uuid.UUID) -> list[DatiRiga]:
    return [r for r in righe if r.configurazione_id == configurazione_id]


def _importo(righe: list[DatiRiga]) -> Decimal:
    """Imponibile delle righe con i loro sconti, prima dello sconto sul totale."""
    return sum((x.totale for x in calcoli.calcola(_da_calcolare(righe)).righe if x.totale is not None), Decimal(0))


def _rifai_posizione(
    sessione: Session, cfg: ConfigurazionePrezzata, dati: DatiConfigurazione, gruppo: list[DatiRiga], letti: dict,
    utente_id: uuid.UUID | None = None,
) -> list[DatiRiga]:
    """Salva la configurazione modificata e restituisce le sue righe. In bozza si aggiorna; già usata in un
    preventivo inviato: nuova versione, la vecchia non cambia."""
    try:
        if cfg.stato != StatoConfigurazione.BOZZA:
            cfg = configuratore.nuova_versione(sessione, cfg.id, utente_id)
        cfg = configuratore.salva_configurazione(sessione, dati, cfg.id, utente_id)
    except configuratore.ErroreConfiguratore as e:
        raise ErrorePreventivi(str(e)) from e
    return _con_le_scelte_di_prima(voci_configurazione(sessione, cfg.id, letti), gruppo)


def _scritte_a_mano(sessione: Session, righe: list[DatiRiga], cfg_id: uuid.UUID, letti: dict) -> bool:
    """Prezzi, testi o costi cambiati a mano su una posizione: con la modifica tornano a quelli del listino."""
    di_base = {r.voce: r for r in voci_configurazione(sessione, cfg_id, letti)}
    for r in righe:
        base = di_base.get(r.voce)
        if _prezzo_a_mano(r):
            return True
        if base is not None and (r.descrizione or "").strip() != (base.descrizione or "").strip():
            return True
        if not r.costi_stimati and any(x is not None for x in (r.costo_materiale, r.ore_officina, r.ore_montaggio)):
            return True
    return False


def _con_le_scelte_di_prima(nuove: list[DatiRiga], vecchie: list[DatiRiga]) -> list[DatiRiga]:
    """Sulle righe rifatte restano locale, disegno, IVA, sconto, scelta tra listino e consigliato e "nascondi nel PDF" (della stessa voce, altrimenti
    dell'articolo)."""
    capo = next(r for r in vecchie if r.tipo == TipoRiga.PRODOTTO_CONFIGURATO)
    per_voce = {r.voce: r for r in vecchie}
    risultato = []
    for n in nuove:
        prodotto = n.tipo == TipoRiga.PRODOTTO_CONFIGURATO
        prima = capo if prodotto else per_voce.get(n.voce, capo)
        stessa = prodotto or n.voce in per_voce
        risultato.append(n.model_copy(update={
            "regime_iva": prima.regime_iva or n.regime_iva,
            "bene_significativo": prima.bene_significativo if stessa else False,
            "valore_bene_significativo": prima.valore_bene_significativo if stessa else None,
            "sconto_percentuale": prima.sconto_percentuale,
            "nascondi_pdf": prima.nascondi_pdf,
            "base_prezzo": capo.base_prezzo,
            "locale": capo.locale if prodotto else None,
            "detraibile": capo.detraibile if prodotto else None,
            "disegno_documento_id": capo.disegno_documento_id if prodotto else None,
        }))
    return risultato


def anteprima_blocco(sessione: Session, versione_id: uuid.UUID, richiesta: RichiestaBlocco) -> AnteprimaBlocco:
    """Per ogni posizione scelta: importo di ora e nuovo, problemi e avvisi. Non salva nulla."""
    righe = _righe_in_bozza(sessione, versione_id, richiesta)
    return _esamina_blocco(sessione, _versione(sessione, versione_id), righe, richiesta, {})


def _esamina_blocco(
    sessione: Session, v: Versione, righe: list[DatiRiga], richiesta: RichiestaBlocco, letti: dict,
    importi: bool = True,
) -> AnteprimaBlocco:
    """importi=False: solo problemi e avvisi, senza rifare le posizioni per sapere l'importo nuovo."""
    posizioni = []
    for cfg_id in dict.fromkeys(richiesta.configurazioni):
        cfg = leggi_configurazione(sessione, cfg_id)
        gruppo = _gruppo(righe, cfg_id)
        capo = next(r for r in gruppo if r.tipo == TipoRiga.PRODOTTO_CONFIGURATO)
        dati, prodotto, cambia, problemi, avvisi = _dati_blocco(sessione, cfg, capo.quantita, richiesta, letti)
        info = PosizioneBlocco(
            configurazione_id=cfg_id, codice=cfg.codice, articolo=cfg.prodotto_nome, articolo_nuovo=prodotto.nome,
            importo=_importo(gruppo), cambia=cambia, problemi=problemi, avvisi=avvisi,
        )
        posizioni.append(info)
        if not cambia:
            info.importo_nuovo, info.problemi = info.importo, []
            continue
        if importi and _scritte_a_mano(sessione, gruppo, cfg_id, letti):
            info.avvisi.append("Prezzi, testi o costi cambiati a mano tornano a quelli del listino")
        if problemi:
            continue
        try:
            esito = configuratore.valida_configurazione(sessione, dati)
        except configuratore.ErroreConfiguratore as e:
            info.problemi.append(str(e))
            continue
        for p in esito.problemi:
            (info.problemi if p.gravita == Gravita.BLOCCA else info.avvisi).append(p.messaggio)
        if info.problemi or not importi:
            continue
        # Si rifà la posizione davvero e poi si annulla: l'importo mostrato è quello che si avrà applicando.
        prova = sessione.begin_nested()
        try:
            rifatte = _rifai_posizione(sessione, cfg, dati, gruppo, letti)
            if capo.base_prezzo == BasePrezzo.CONSIGLIATO:
                altre = [r for r in righe if r.configurazione_id != cfg_id]
                nuova_id = rifatte[0].configurazione_id
                rifatte = _gruppo(_con_base_prezzi(sessione, v, [*altre, *rifatte]), nuova_id)
            info.importo_nuovo = _importo(rifatte)
        except ErrorePreventivi as e:
            info.problemi.append(str(e))
        finally:
            prova.rollback()
    return AnteprimaBlocco(posizioni=posizioni)


def modifica_in_blocco(
    sessione: Session, versione_id: uuid.UUID, richiesta: RichiestaBlocco, utente_id: uuid.UUID | None = None,
    deroga_sconto: bool = False,
) -> VersioneInfo:
    """Cambia articolo e varianti delle posizioni scelte. Con un problema su una posizione non si salva nulla."""
    righe = _righe_in_bozza(sessione, versione_id, richiesta)
    letti: dict = {}
    esito = _esamina_blocco(sessione, _versione(sessione, versione_id), righe, richiesta, letti, importi=False)
    errori = [f"{p.codice}: {x}" for p in esito.posizioni for x in p.problemi]
    if errori:
        raise ErrorePreventivi("; ".join(errori))
    rifatte: dict[uuid.UUID, list[DatiRiga]] = {}
    for pos in esito.posizioni:
        if not pos.cambia:
            continue
        gruppo = _gruppo(righe, pos.configurazione_id)
        capo = next(r for r in gruppo if r.tipo == TipoRiga.PRODOTTO_CONFIGURATO)
        cfg = leggi_configurazione(sessione, pos.configurazione_id)
        dati = _dati_blocco(sessione, cfg, capo.quantita, richiesta, letti)[0]
        rifatte[pos.configurazione_id] = _rifai_posizione(sessione, cfg, dati, gruppo, letti, utente_id)
    return _salva_rifatte(sessione, versione_id, righe, rifatte, utente_id, deroga_sconto)


def _salva_rifatte(
    sessione: Session, versione_id: uuid.UUID, righe: list[DatiRiga], rifatte: dict[uuid.UUID, list[DatiRiga]],
    utente_id: uuid.UUID | None, deroga_sconto: bool,
) -> VersioneInfo:
    """Mette le righe rifatte al posto di quelle della stessa configurazione e salva la versione."""
    # "Compreso in" si indica con la posizione della riga: si riporta sulle posizioni nuove.
    nuove: list[DatiRiga] = []
    dove: dict[int, int] = {}  # posizione di prima → posizione nuova (da 1)
    compresa: dict[int, int] = {}  # posizione nuova → principale, con la posizione di prima
    inizio = 0
    for vecchia, r in enumerate(righe, start=1):
        gruppo = rifatte.get(r.configurazione_id) if r.configurazione_id else None
        if gruppo is None:
            nuove.append(r)
            dove[vecchia] = len(nuove)
            if r.compresa_in:
                compresa[len(nuove)] = r.compresa_in
        elif r.tipo == TipoRiga.PRODOTTO_CONFIGURATO:
            inizio = len(nuove) + 1
            dove[vecchia] = inizio
            for n in gruppo:
                nuove.append(n)
                if r.compresa_in:
                    compresa[len(nuove)] = r.compresa_in
        else:
            voci = [n.voce for n in gruppo]
            dove[vecchia] = inizio + voci.index(r.voce) if r.voce in voci else inizio
    nuove = [
        r.model_copy(update={"compresa_in": dove.get(compresa[i]) if i in compresa else None})
        for i, r in enumerate(nuove, start=1)
    ]
    ricavate = frozenset(n.configurazione_id for gruppo in rifatte.values() for n in gruppo)
    return imposta_righe(sessione, versione_id, nuove, utente_id, deroga_sconto=deroga_sconto, rifatte=ricavate)


# =====================================================================
# Una configurazione per ogni preventivo e bozze aggiornate dal Configuratore (§4.2-undecies, 29/12/2026)
# =====================================================================


def _forma(copia: dict | None) -> dict | None:
    """Quello che si sceglie nel Configuratore, senza prezzi, nomi ed esiti: dice se una configurazione è cambiata."""
    if not copia:
        return None
    return {
        "prodotto": str(copia.get("prodotto_id")),
        "misure": (copia.get("larghezza_mm"), copia.get("altezza_mm"), copia.get("altezza_sopraluce_mm")),
        "quantita": Decimal(str(copia.get("quantita") or 0)),
        "ante": [Anta(**a).model_dump(mode="json") for a in copia.get("ante") or []],
        "opzioni": sorted(
            (str(o.get("opzione_id")), str(o.get("valore_id") or ""), "" if o.get("valore_id") else str(o.get("valore")))
            for o in copia.get("opzioni") or []
        ),
        "disegno": copia.get("varianti_disegno") or {},
    }


def _cambiata(copia: dict | None, cfg: ConfigurazionePrezzata | None) -> bool:
    return bool(copia) and cfg is not None and _forma(copia) != _forma(cfg.model_dump(mode="json"))


def _prodotti_di(righe: list[Riga]) -> list[Riga]:
    return [r for r in righe if r.pre_rig_tipo == TipoRiga.PRODOTTO_CONFIGURATO and r.pre_rig_cfg_cnf_id]


def _da_allineare(sessione: Session, v: Versione) -> bool:
    if v.pre_ver_stato != StatoVersione.BOZZA:
        return False
    prodotti = _prodotti_di(repository.righe_di(sessione, v.pre_ver_id))
    if repository.configurazioni_in_altri_preventivi(
        sessione, {r.pre_rig_cfg_cnf_id for r in prodotti}, v.pre_ver_pre_pre_id
    ):
        return True
    return any(
        _cambiata(r.pre_rig_configurazione_snapshot, configuratore.get_configurazione(sessione, r.pre_rig_cfg_cnf_id))
        for r in prodotti
    )


def _copie_da_tenere(
    sessione: Session, righe: list[DatiRiga], vecchie: list[Riga], rifatte: frozenset[uuid.UUID]
) -> dict[uuid.UUID, ConfigurazionePrezzata]:
    """Posizioni cambiate nel Configuratore ma salvate con le righe di prima: valgono ancora la copia e il listino di
    prima, così restano riconoscibili come da aggiornare."""
    prima, adesso = {}, {}
    for r in vecchie:
        prima.setdefault(r.pre_rig_cfg_cnf_id, []).append((r.pre_rig_voce, r.pre_rig_descrizione, r.pre_rig_prezzo_unitario))
    for r in righe:
        adesso.setdefault(r.configurazione_id, []).append((r.voce, r.descrizione, r.prezzo_unitario))
    tenute = {}
    for capo in _prodotti_di(vecchie):
        c, copia = capo.pre_rig_cfg_cnf_id, capo.pre_rig_configurazione_snapshot
        if c in rifatte or prima[c] != adesso.get(c):
            continue
        if _cambiata(copia, configuratore.get_configurazione(sessione, c)):
            try:
                tenute[c] = ConfigurazionePrezzata.model_validate(copia)
            except ValueError:
                continue  # copia troppo vecchia: vale la configurazione di oggi
    return tenute


def _scritta_a_mano(capo: Riga, gruppo: list[Riga]) -> bool:
    """Prezzi, testi o costi cambiati a mano su una posizione, rispetto alla copia salvata nella riga."""
    if _descrizione_essenziale(capo) is None:
        return True
    try:
        copia = ConfigurazionePrezzata.model_validate(capo.pre_rig_configurazione_snapshot)
    except ValueError:
        return True
    for r in gruppo:
        if r.pre_rig_prezzo_unitario != _primo(r.pre_rig_prezzo_consigliato, r.pre_rig_prezzo_listino):
            return True
        if r is not capo and r.pre_rig_descrizione != (stime.testo_di(copia, r.pre_rig_voce) or r.pre_rig_voce):
            return True
        costi = (r.pre_rig_costo_materiale, r.pre_rig_ore_officina, r.pre_rig_ore_montaggio)
        if not r.pre_rig_costi_stimati and any(costi):
            return True
    return False


def _copia_propria(
    sessione: Session, capo: Riga, cfg: ConfigurazionePrezzata, cambiata: bool, utente_id: uuid.UUID | None
) -> ConfigurazionePrezzata:
    """Configurazione nuova solo per questo preventivo. Se quella in comune è cambiata si riparte dalla copia della
    riga: il preventivo resta com'era."""
    if not cambiata:
        return configuratore.duplica_configurazione(sessione, cfg.id, utente_id)
    copia = ConfigurazionePrezzata.model_validate(capo.pre_rig_configurazione_snapshot)
    return configuratore.salva_configurazione(sessione, _dati_da_configurazione(copia), None, utente_id)


def _dai_configurazione_propria(
    sessione: Session, capo: Riga, gruppo: list[Riga], cfg: ConfigurazionePrezzata, cambiata: bool,
    utente_id: uuid.UUID | None,
) -> None:
    """La posizione passa alla sua copia: cambia solo il collegamento (e il codice), non testi e prezzi."""
    nuova = _copia_propria(sessione, capo, cfg, cambiata, utente_id)
    for r in gruppo:
        r.pre_rig_cfg_cnf_id = nuova.id
        if r.pre_rig_codice == cfg.codice:
            r.pre_rig_codice = nuova.codice
        r.pre_rig_modificato_da = utente_id
    capo.pre_rig_configurazione_snapshot = nuova.model_dump(mode="json")
    sessione.flush()


def _separa_altre_bozze(sessione: Session, cfg: ConfigurazionePrezzata, p: Preventivo, utente_id) -> None:
    """Configurazione in comune già cambiata: anche le altre bozze prendono la loro copia com'era. Altrimenti
    l'ultima rimasta sembrerebbe l'unica a usarla e prenderebbe la modifica fatta da un altro preventivo."""
    per_versione: dict[uuid.UUID, list[Riga]] = {}
    for r in repository.righe_in_altre_bozze(sessione, cfg.id, p.pre_pre_id):
        per_versione.setdefault(r.pre_rig_pre_ver_id, []).append(r)
    for versione_id, gruppo in per_versione.items():
        capo = next(iter(_prodotti_di(gruppo)), None)
        if capo is None or not _cambiata(capo.pre_rig_configurazione_snapshot, cfg):
            continue
        prima = [_valori(r) for r in gruppo]
        _dai_configurazione_propria(sessione, capo, gruppo, cfg, True, utente_id)
        _audit(sessione, "righe", versione_id, AzioneAudit.MODIFICA, {"righe": prima},
               {"righe": [_valori(r) for r in gruppo]}, utente_id)


def allinea_configurazioni(
    sessione: Session, versione_id: uuid.UUID, utente_id: uuid.UUID | None = None
) -> EsitoAllineamento:
    """All'apertura di una bozza (§4.2-undecies).

    - Configurazione in comune con un altro preventivo: questo riceve la sua copia; testi e prezzi non cambiano.
    - Configurazione solo di questo preventivo, cambiata nel Configuratore: le righe si rifanno, come con "Aggiungi
      al preventivo". Con prezzi, testi o costi scritti a mano non si tocca nulla e si avvisa.
    """
    v, p = _versione_e_preventivo(sessione, versione_id)
    _controlla_modificabile(p)
    _controlla_bozza(v)
    righe = repository.righe_di(sessione, v.pre_ver_id)
    prodotti = _prodotti_di(righe)
    comuni = repository.configurazioni_in_altri_preventivi(
        sessione, {r.pre_rig_cfg_cnf_id for r in prodotti}, p.pre_pre_id
    )
    con_importo = (TipoRiga.PRODOTTO_CONFIGURATO, TipoRiga.LIBERA, TipoRiga.SCONTO)
    numeri = {r.pre_rig_id: n for n, r in enumerate((r for r in righe if r.pre_rig_tipo in con_importo), start=1)}
    prima = [_valori(r) for r in righe]
    aggiornate, copiate, avvisi, da_rifare = [], [], [], []
    for capo in prodotti:
        numero, id_cfg = numeri[capo.pre_rig_id], capo.pre_rig_cfg_cnf_id
        cfg = configuratore.get_configurazione(sessione, id_cfg)
        if cfg is None:
            continue
        gruppo = [r for r in righe if r.pre_rig_cfg_cnf_id == id_cfg]
        cambiata = _cambiata(capo.pre_rig_configurazione_snapshot, cfg)
        if id_cfg in comuni:
            try:
                with sessione.begin_nested():
                    _dai_configurazione_propria(sessione, capo, gruppo, cfg, cambiata, utente_id)
                    if cambiata:
                        _separa_altre_bozze(sessione, cfg, p, utente_id)
            except (configuratore.ErroreConfiguratore, ValueError) as e:
                log.warning("Copia della configurazione %s non riuscita: %s", id_cfg, e)
                avvisi.append(f"Posizione {numero}: è in comune con un altro preventivo e la copia non è riuscita. "
                              "Rifalla dal Configuratore prima di modificarla")
                continue
            copiate.append(numero)
            if cambiata:
                avvisi.append(f"Posizione {numero}: la configurazione era in comune con un altro preventivo ed è stata "
                              "cambiata. Qui è rimasta com'era: se vuoi la modifica, rifalla con Modifica")
        elif cambiata:
            if _scritta_a_mano(capo, gruppo):
                avvisi.append(f"Posizione {numero}: cambiata nel Configuratore, ma qui ci sono prezzi, testi o costi "
                              "scritti a mano. Per aggiornarla aprila con Modifica e salvala: tornano quelli del listino")
            else:
                da_rifare.append((numero, cfg.id))
    sessione.flush()
    if copiate:
        dopo = [_valori(r) for r in repository.righe_di(sessione, v.pre_ver_id)]
        _audit(sessione, "righe", v.pre_ver_id, AzioneAudit.MODIFICA, {"righe": prima}, {"righe": dopo}, utente_id)
    if da_rifare:
        attuali = righe_da_modificare(get_versione(sessione, versione_id))
        letti: dict = {}
        rifatte = {}
        for numero, id_cfg in da_rifare:
            try:
                rifatte[id_cfg] = _con_le_scelte_di_prima(
                    voci_configurazione(sessione, id_cfg, letti), _gruppo(attuali, id_cfg)
                )
                aggiornate.append(numero)
            except ErrorePreventivi as e:
                avvisi.append(f"Posizione {numero}: {e}")
        if rifatte:
            # Gli sconti sono quelli già salvati: la deroga evita di bloccare l'aggiornamento.
            _salva_rifatte(sessione, versione_id, attuali, rifatte, utente_id, deroga_sconto=True)
    return EsitoAllineamento(
        versione=get_versione(sessione, versione_id), aggiornate=aggiornate, copiate=copiate, avvisi=avvisi
    )


def modifica_versione(
    sessione: Session,
    versione_id: uuid.UUID,
    dati: ModificaVersione,
    utente_id: uuid.UUID | None = None,
    deroga_sconto: bool = False,
) -> VersioneInfo:
    v, p = _versione_e_preventivo(sessione, versione_id)
    _controlla_modificabile(p)
    _controlla_bozza(v)
    cambi = dati.model_dump(exclude_unset=True)
    for campo in ("mostra_iva", "mostra_uw", "schema_iva_agevolata", "quota_manodopera"):
        if campo in cambi and cambi[campo] is None:
            del cambi[campo]
    if "sconto_percentuale" in cambi:
        _controlla_sconti(
            sessione, v, repository.righe_di(sessione, v.pre_ver_id), cambi["sconto_percentuale"],
            deroga_sconto, utente_id,
        )
    if cambi.get("valida_fino") and cambi["valida_fino"] < _oggi():
        raise ErrorePreventivi("La data di validità è già passata")
    prima = _valori(v)
    colonne = {
        "testo_introduttivo": "pre_ver_testo_introduttivo",
        "condizioni": "pre_ver_condizioni",
        "pagamento": "pre_ver_pagamento",
        "sconto_percentuale": "pre_ver_sconto_percentuale",
        "valida_fino": "pre_ver_valida_fino",
        "mostra_iva": "pre_ver_mostra_iva",
        "mostra_uw": "pre_ver_mostra_uw",
        "layout": "pre_ver_layout",
        "schema_iva_agevolata": "pre_ver_schema_iva_agevolata",
        "quota_manodopera": "pre_ver_quota_manodopera",
        "detrazione_percentuale": "pre_ver_detrazione_percentuale",
    }
    for campo, valore in cambi.items():
        setattr(v, colonne[campo], valore)
    v.pre_ver_modificato_da = utente_id
    _ricalcola(sessione, v)
    _audit(sessione, "versioni", v.pre_ver_id, AzioneAudit.MODIFICA, prima, _valori(v), utente_id)
    return get_versione(sessione, v.pre_ver_id)


# =====================================================================
# PDF
# =====================================================================


def _nome_referente(r: ReferentePreventivo) -> str:
    return " ".join(x for x in (r.nome, r.cognome) if x) or "(senza nome)"


def _snapshot_cliente(sessione: Session, p: Preventivo) -> dict:
    s = anagrafiche.get_soggetto(sessione, p.pre_pre_ana_sog_id)
    if s is None:
        raise ErrorePreventivi("Cliente non trovato in Anagrafiche")
    per_id = {r.id: r for r in s.referenti}
    referenti = [_dati_referente(s, per_id[i]) for i in _referenti_id(p) if i in per_id]
    indirizzo = next((i for i in s.indirizzi if i.id == p.pre_pre_ana_ind_id), None)
    luogo = None
    if indirizzo:
        parti = [indirizzo.via, " ".join(x for x in (indirizzo.cap, indirizzo.comune) if x), indirizzo.provincia]
        luogo = ", ".join(x for x in parti if x)
    # Indirizzo del cliente per lo "Spett." del PDF (14/12/2026): sede o residenza, altrimenti il primo.
    preferiti = ("sede legale", "residenza", "sede operativa")
    sede = next((i for t in preferiti for i in s.indirizzi if i.tipo == t), None) or next(iter(s.indirizzi), None)
    indirizzo_cliente = None
    if sede:
        citta = " ".join(x for x in (sede.cap, sede.comune) if x) + (f" ({sede.provincia})" if sede.provincia else "")
        indirizzo_cliente = "\n".join(x for x in (sede.via, citta.strip()) if x) or None

    def recapito(*tipi: str) -> str | None:
        # Con i referenti in elenco, qui restano solo i recapiti propri del cliente.
        adatti = [x for x in s.recapiti if x.tipo in tipi and not (referenti and x.referente_id)]
        scelto = next((x for x in adatti if x.principale), None) or next(iter(adatti), None)
        return scelto.valore if scelto else None

    return {
        "soggetto_id": str(s.id),
        "denominazione": s.denominazione,
        "partita_iva": s.partita_iva,
        "codice_fiscale": s.codice_fiscale,
        "referente": _nome_referente(referenti[0]) if referenti else None,
        "referenti": [
            {"nome": _nome_referente(r), "ruolo": r.ruolo, "telefono": r.telefono, "email": r.email} for r in referenti
        ],
        "indirizzo_lavoro": luogo,
        "indirizzo": indirizzo_cliente,
        "telefono": recapito("cellulare", "telefono"),
        "email": recapito("email"),
    }


def _etichetta_iva(r: Riga) -> str:
    if r.pre_rig_regime_iva == RegimeIva.MISTA_10_22:
        return "10/22"
    return f"{r.pre_rig_aliquota_iva.normalize():f}%" if r.pre_rig_aliquota_iva is not None else ""


def _disegno_per_pdf(sessione: Session, r: Riga) -> str | None:
    """Disegno della finestra (vista interna) accanto alla riga prodotto del PDF (decisione 07/12/2026)."""
    if r.pre_rig_tipo != TipoRiga.PRODOTTO_CONFIGURATO or r.pre_rig_cfg_cnf_id is None:
        return None
    return configuratore.disegno_configurazione(sessione, r.pre_rig_cfg_cnf_id, "interno")


def _disegno_allegato_pdf(sessione: Session, r: Riga) -> bytes | None:
    """Disegno ritagliato dall'allegato (§4.8), se la riga ne ha uno e il file c'è ancora."""
    if r.pre_rig_disegno_cor_doc_id is None:
        return None
    try:
        return core.documenti.leggi(sessione, r.pre_rig_disegno_cor_doc_id)
    except Exception:  # noqa: BLE001 - un disegno mancante non deve fermare il PDF
        log.warning("Disegno dall'allegato %s non leggibile", r.pre_rig_disegno_cor_doc_id)
        return None


def _importi_pdf(righe: list[Riga]) -> dict:
    """Prezzo e totale da stampare (17/12/2026): la riga principale comprende gli importi delle righe compresse."""
    compresi: dict = {}
    for r in righe:
        if r.pre_rig_compresa_in_pre_rig_id and r.pre_rig_totale is not None:
            compresi[r.pre_rig_compresa_in_pre_rig_id] = compresi.get(r.pre_rig_compresa_in_pre_rig_id, ZERO) + r.pre_rig_totale
    importi = {}
    for r in righe:
        extra = compresi.get(r.pre_rig_id)
        if extra is None or r.pre_rig_totale is None:
            importi[r.pre_rig_id] = (r.pre_rig_prezzo_unitario, r.pre_rig_sconto_percentuale, r.pre_rig_totale)
            continue
        totale = r.pre_rig_totale + extra
        quantita = r.pre_rig_quantita or Decimal("1")
        importi[r.pre_rig_id] = (calcoli.tondo(totale / quantita) if quantita else totale, None, totale)
    return importi


def _valida_fino(v: Versione) -> date:
    return v.pre_ver_valida_fino or calcoli.scadenza_validita(v.pre_ver_data_emissione or _oggi(), VALIDITA_GIORNI)


def _valori_testi(p: Preventivo, v: Versione, snapshot: dict | None) -> dict[str, str]:
    """Valori delle parti tra graffe nei testi del preventivo e dei messaggi (23/12/2026)."""
    cliente = (snapshot or {}).get("denominazione") or "cliente"
    return {
        "nome": (snapshot or {}).get("referente") or cliente,
        "cliente": cliente,
        "numero": p.pre_pre_numero + (f" rev. {v.pre_ver_numero}" if v.pre_ver_numero > 1 else ""),
        "revisione": str(v.pre_ver_numero),
        "scadenza": f"{_valida_fino(v):%d/%m/%Y}",
        "oggetto": p.pre_pre_oggetto or "",
    }


def _gruppi_articoli(sessione: Session, righe: list[Riga]) -> dict[str, str]:
    """Gruppo del listino di ogni prodotto delle righe, per id del prodotto."""
    prodotti = {i for r in righe if (i := (r.pre_rig_configurazione_snapshot or {}).get("prodotto_id"))}
    if not prodotti:
        return {}
    categorie = {c.id: c.codice for c in configuratore.elenca_categorie(sessione)}
    trovati = {i: configuratore.get_prodotto(sessione, uuid.UUID(i)) for i in prodotti}
    return {i: categorie[t.categoria_id] for i, t in trovati.items() if t and t.categoria_id in categorie}


def _schede_tecniche(sessione: Session, righe: list[Riga]) -> SchedeTecniche:
    """Schede dei materiali delle posizioni stampate (§4.4): una chiamata sola, così ognuna compare una volta."""
    configurazioni = dict.fromkeys(
        r.pre_rig_cfg_cnf_id for r in righe if r.pre_rig_cfg_cnf_id is not None and not r.pre_rig_nascondi_pdf
    )
    return configuratore.schede_tecniche(sessione, list(configurazioni))


def _firma_scheda(codice: str) -> str:
    chiave = impostazioni().chiave_segreta.encode()
    return _codifica(hmac.new(chiave, f"scheda-tecnica:{codice}".encode(), hashlib.sha256).digest()[:16])


def _codifica(byte: bytes) -> str:
    return base64.urlsafe_b64encode(byte).decode().rstrip("=")


def codice_scheda(documento_id: uuid.UUID) -> str:
    """Codice del link pubblico (§4.4): senza la firma del CRM non si apre nessun documento."""
    codice = _codifica(documento_id.bytes)
    return codice + _firma_scheda(codice)


def scheda_pubblica(sessione: Session, codice: str) -> tuple[str, bytes] | None:
    """Nome e contenuto della scheda tecnica di un link; None se il codice non è del CRM."""
    documento, firma = codice[:22], codice[22:]
    if not codice.isascii() or not hmac.compare_digest(firma, _firma_scheda(documento)):
        return None
    documento_id = uuid.UUID(bytes=base64.urlsafe_b64decode(documento + "=="))
    info = core.documenti.get(sessione, documento_id)
    return (info.nome_originale, core.documenti.leggi(sessione, documento_id)) if info else None


def _pagina_schede(sessione: Session, righe: list[Riga]) -> list:
    """Anteprime e link delle schede tecniche. Se l'anteprima non riesce resta il link: il preventivo non si ferma."""
    indirizzo = os.environ.get("PRE_INDIRIZZO_CRM") or INDIRIZZO_CRM
    schede = []
    for s in _schede_tecniche(sessione, righe).schede:
        try:
            anteprima = core.anteprima_documenti().pagina_come_immagine(core.documenti.leggi(sessione, s.documento_id), 1, 90)
        except Exception:  # noqa: BLE001
            log.warning("Anteprima della scheda tecnica %s non riuscita", s.documento_id)
            anteprima = None
        schede.append(pdf_schede.SchedaPdf(
            s.titolo, f"{indirizzo.rstrip('/')}/api/preventivi/schede/{codice_scheda(s.documento_id)}", anteprima,
            [articoli.in_minuscolo(articoli.pulisci(v)) for v in s.voci]))
    return pdf_schede.pagina(schede)


def controllo_pdf(sessione: Session, versione_id: uuid.UUID) -> ControlloPdf:
    """Avvisi per l'ufficio sul PDF di una bozza e posizioni contate nella detrazione (§4.12). Non blocca niente."""
    v = _versione(sessione, versione_id)
    layout = _layout(sessione, v)
    if layout == Layout.AZIENDA or v.pre_ver_stato != StatoVersione.BOZZA:
        return ControlloPdf()
    righe = repository.righe_di(sessione, v.pre_ver_id)
    schede = _schede_tecniche(sessione, righe)
    esito = ControlloPdf(schede=[s.titolo for s in schede.schede])
    if layout == Layout.CASA:
        stampate = _righe_pdf(sessione, v, righe, layout, disegni=False)
        esito.avvisi += pdf_casa.avvisi(stampate)
        id_riga = {id(s): r.pre_rig_id for s, r in zip(stampate, righe, strict=True)}
        esito.detraibili = [
            id_riga[id(p.righe[0])] for tipo, p in pdf_casa.posizioni(stampate)
            if tipo == "posizione" and pdf_casa.detraibile(p)
        ]
    if schede.mancanti:
        esito.avvisi.append("Schede tecniche mancanti: " + ", ".join(m.nome for m in schede.mancanti))
    return esito


def _righe_pdf(sessione: Session, v: Versione, righe: list[Riga], layout: Layout, disegni: bool = True) -> list[pdf.RigaPdf]:
    importi = _importi_pdf(righe)
    fatturate = _fatturate(sessione, righe)
    gruppi = _gruppi_articoli(sessione, righe) if layout == Layout.CASA else {}
    return [
        pdf.RigaPdf(
            tipo=r.pre_rig_tipo,
            codice=r.pre_rig_codice,
            descrizione=_testo_pdf_con_uw(r, v.pre_ver_mostra_uw),
            unita_misura=fatturate[r.pre_rig_id].unita,
            quantita=fatturate[r.pre_rig_id].quantita(r.pre_rig_quantita),
            pezzi=r.pre_rig_quantita if fatturate[r.pre_rig_id].per_pezzo else None,
            prezzo_unitario=fatturate[r.pre_rig_id].prezzo(importi[r.pre_rig_id][0]),
            sconto_percentuale=importi[r.pre_rig_id][1],
            totale=importi[r.pre_rig_id][2],
            iva=_etichetta_iva(r),
            disegno_svg=_disegno_per_pdf(sessione, r) if disegni else None,
            disegno_png=_disegno_allegato_pdf(sessione, r) if disegni else None,
            configurazione_id=str(r.pre_rig_cfg_cnf_id) if r.pre_rig_cfg_cnf_id else None,
            voce=r.pre_rig_voce,
            nascosta=r.pre_rig_nascondi_pdf,
            compresa=r.pre_rig_compresa_in_pre_rig_id is not None,
            locale=r.pre_rig_locale,
            gruppo=gruppi.get((r.pre_rig_configurazione_snapshot or {}).get("prodotto_id")),
            configurazione=r.pre_rig_configurazione_snapshot,
            testo_a_mano=r.pre_rig_tipo == TipoRiga.PRODOTTO_CONFIGURATO and _descrizione_essenziale(r) is None,
            detraibile=r.pre_rig_detraibile,
        )
        for r in righe
    ]


def _genera_pdf(sessione: Session, p: Preventivo, v: Versione, snapshot: dict) -> bytes:
    righe = repository.righe_di(sessione, v.pre_ver_id)
    layout = _layout(sessione, v)
    valori = _valori_testi(p, v, snapshot)
    dati = pdf.DatiPdf(
        numero=p.pre_pre_numero,
        revisione=v.pre_ver_numero,
        data_emissione=v.pre_ver_data_emissione or _oggi(),
        valida_fino=_valida_fino(v),
        layout=layout.value,
        oggetto=p.pre_pre_oggetto,
        cliente=snapshot,
        testo_introduttivo=vendita.riempi(
            v.pre_ver_testo_introduttivo or vendita.INTRODUZIONE[layout.value], valori
        ),
        condizioni=v.pre_ver_condizioni,
        pagamento=v.pre_ver_pagamento,
        righe=_righe_pdf(sessione, v, righe, layout),
        sconto_percentuale=v.pre_ver_sconto_percentuale,
        riepilogo_iva=[{k: Decimal(x) for k, x in voce.items()} for voce in v.pre_ver_riepilogo_iva or []],
        totale_imponibile=v.pre_ver_totale_imponibile or ZERO,
        totale_iva=v.pre_ver_totale_iva or ZERO,
        totale=v.pre_ver_totale or ZERO,
        mostra_iva=v.pre_ver_mostra_iva,
        schema_iva_agevolata=v.pre_ver_schema_iva_agevolata,
        quota_manodopera=v.pre_ver_quota_manodopera,
        nome=valori["nome"],
        detrazione_percentuale=v.pre_ver_detrazione_percentuale,
        allegati=[] if layout == Layout.AZIENDA else _pagina_schede(sessione, righe),
    )
    return pdf_casa.genera(dati) if layout == Layout.CASA else pdf.genera(dati)


def anteprima_pdf(sessione: Session, versione_id: uuid.UUID) -> bytes:
    """PDF di una versione in bozza, generato al momento e non salvato."""
    v = _versione(sessione, versione_id)
    p = _preventivo(sessione, v.pre_ver_pre_pre_id)
    return _genera_pdf(sessione, p, v, v.pre_ver_cliente_snapshot or _snapshot_cliente(sessione, p))


def _fonti_voce(cfg: ConfigurazionePrezzata, voce: str | None, fonti: list) -> list:
    """Prezzi del Configuratore che formano una riga del preventivo, abbinati con il codice di opzione e valore."""
    if voce is None:  # righe di prima del 10/12/2026: tutto il prodotto in una riga
        return fonti
    if voce in stime.RIGHE_PRODOTTO:  # quello che non sta in una voce propria, anche se la voce è stata tolta
        opzioni = [o for _, o in stime.voci_scelte(cfg)] if voce == stime.ARTICOLO else stime.ripartisci(cfg)[1]
        separate = {(o.opzione_codice, o.valore_codice) for o in opzioni}
        return [f for f in fonti if (f.opzione_codice, f.valore_codice) not in separate]
    opzione, _, valore = voce.partition(":")
    return [f for f in fonti if f.opzione_codice == opzione and (not valore or f.valore_codice == valore)]


def _voce_interna(r: Riga, letti: dict, fatturata: Fatturata, sessione: Session) -> pdf_interno.VoceInterna:
    consigliato = pdf_interno.Consigliato()
    fonte = "Riga scritta a mano"
    prezzo, totale = r.pre_rig_prezzo_unitario, r.pre_rig_totale
    if r.pre_rig_cfg_cnf_id is not None:
        if r.pre_rig_cfg_cnf_id not in letti:
            letti[r.pre_rig_cfg_cnf_id] = (
                configuratore.get_configurazione(sessione, r.pre_rig_cfg_cnf_id),
                configuratore.fonti_consigliate(sessione, r.pre_rig_cfg_cnf_id),
            )
        cfg, fonti = letti[r.pre_rig_cfg_cnf_id]
        if cfg is not None:
            consigliato = pdf_interno.consigliato_da(_fonti_voce(cfg, r.pre_rig_voce, fonti))
        fonte = "Listino Tomellini"
        a_consigliato = r.pre_rig_prezzo_consigliato is not None and prezzo == r.pre_rig_prezzo_consigliato
        if a_consigliato:
            # Nel preventivo c'è il consigliato: la riga Listino mostra comunque il listino, per il confronto.
            fonte += f" · nel preventivo c'è il consigliato: {pdf._euro(prezzo)}"
            prezzo = r.pre_rig_prezzo_listino
            quantita = Decimal("1") if r.pre_rig_quantita is None else r.pre_rig_quantita
            totale = calcoli.tondo(quantita * (prezzo or ZERO) * (100 - (r.pre_rig_sconto_percentuale or ZERO)) / 100)
        elif r.pre_rig_prezzo_listino is not None and prezzo != r.pre_rig_prezzo_listino:
            fonte = f"Modificato a mano (listino {pdf._euro(r.pre_rig_prezzo_listino)})"
    nota = "Non stampata al cliente" if r.pre_rig_nascondi_pdf else ""
    if r.pre_rig_compresa_in_pre_rig_id is not None and not nota:
        nota = "Per il cliente: compreso in un'altra riga"
    return pdf_interno.VoceInterna(
        tipo=r.pre_rig_tipo,
        descrizione=_testo_pdf(r),
        unita_misura=fatturata.unita,
        fatturata_per_pezzo=fatturata.per_pezzo,
        quantita=r.pre_rig_quantita,
        prezzo_unitario=prezzo,
        sconto_percentuale=r.pre_rig_sconto_percentuale,
        totale=totale,
        fonte_prezzo=fonte,
        nota=nota,
        configurazione_id=str(r.pre_rig_cfg_cnf_id) if r.pre_rig_cfg_cnf_id else None,
        voce=r.pre_rig_voce,
        consigliato=consigliato,
    )


def _prezzi_scelti(righe: list[Riga]) -> str:
    basi = {_base_di(r) for r in _prodotti_di(righe)}
    if len(basi) > 1:
        return "in parte a listino e in parte a consigliato"
    return "a consigliato" if BasePrezzo.CONSIGLIATO in basi else "a listino"


def stampa_interna(sessione: Session, versione_id: uuid.UUID) -> tuple[str, bytes]:
    """Nome del file e PDF "Interno" (§4.4), con i prezzi consigliati di oggi. Solo per l'ufficio: non si salva, non
    cambia la versione e nessun invio lo usa."""
    v = _versione(sessione, versione_id)
    p = _preventivo(sessione, v.pre_ver_pre_pre_id)
    letti: dict = {}
    righe = repository.righe_di(sessione, v.pre_ver_id)
    fatturate = _fatturate(sessione, righe)
    montaggio = _ore_cantiere(sessione, v)
    contenuto = pdf_interno.genera(pdf_interno.DatiInterno(
        numero=p.pre_pre_numero,
        revisione=v.pre_ver_numero,
        data_emissione=v.pre_ver_data_emissione or _oggi(),
        oggetto=p.pre_pre_oggetto,
        cliente=v.pre_ver_cliente_snapshot or _snapshot_cliente(sessione, p),
        voci=[_voce_interna(r, letti, fatturate[r.pre_rig_id], sessione) for r in righe],
        data_consigliati=_oggi(),
        sconto_percentuale=v.pre_ver_sconto_percentuale,
        totale_imponibile=v.pre_ver_totale_imponibile or ZERO,
        ore_montaggio=montaggio.ore_totali,
        importo_montaggio=_montaggio_consigliato(
            sessione, v, righe_da_modificare(get_versione(sessione, versione_id)), letti),
        prezzi_scelti=_prezzi_scelti(righe),
    ))
    numero = re.sub(r"[^0-9A-Za-z]+", "-", p.pre_pre_numero).strip("-")
    return f"INTERNO-{numero}.pdf", contenuto


def _data_url(contenuto: bytes, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(contenuto).decode('ascii')}"


def _disegno_lavoro(sessione: Session, r: Riga) -> str | None:
    svg = _disegno_per_pdf(sessione, r)
    if svg:
        return _data_url(svg.encode("utf-8"), "image/svg+xml")
    immagine = _disegno_allegato_pdf(sessione, r)
    return _data_url(immagine, "image/png") if immagine else None


def scheda_lavoro(sessione: Session, versione_id: uuid.UUID) -> SchedaLavoro | None:
    """Per Commesse: il lavoro di una versione firmata, senza importi (§4.9). None se non esiste o non è firmata."""
    v = repository.versione(sessione, versione_id)
    if v is None or v.pre_ver_stato != StatoVersione.FIRMATA:
        return None
    p = _preventivo(sessione, v.pre_ver_pre_pre_id)
    firma = next(
        (f for f in reversed(repository.firme_di(sessione, v.pre_ver_id)) if f.pre_fir_stato == StatoFirma.FIRMATA),
        None,
    )
    gruppi = pdf.raggruppa(
        repository.righe_di(sessione, v.pre_ver_id),
        tipo=lambda r: r.pre_rig_tipo, configurazione=lambda r: r.pre_rig_cfg_cnf_id, voce=lambda r: r.pre_rig_voce,
    )
    elementi, numero = [], 0
    for tipo, gruppo in gruppi:
        # Come nel PDF del cliente: le righe nascoste non si vedono e una posizione tutta nascosta non ha numero.
        visibili = [r for r in gruppo if not r.pre_rig_nascondi_pdf]
        if not visibili:
            continue
        prima, *altre = visibili
        if tipo != TipoElementoLavoro.POSIZIONE:
            elementi.append(ElementoLavoro(tipo=tipo, descrizione=_testo_pdf(prima)))
            continue
        numero += 1
        if prima.pre_rig_tipo == TipoRiga.SCONTO:  # conta nella numerazione del PDF del cliente, ma qui non si vede
            continue
        snapshot = gruppo[0].pre_rig_configurazione_snapshot or {}
        # Con le misure la quantità sono i pezzi, anche se l'articolo si vende al mq: "3 mq" ingannerebbe chi monta.
        a_pezzi = bool(snapshot.get("larghezza_mm") and snapshot.get("altezza_mm"))
        elementi.append(ElementoLavoro(
            tipo=tipo,
            numero=numero,
            locale=gruppo[0].pre_rig_locale,
            codice=prima.pre_rig_codice,
            descrizione=_testo_pdf(prima),
            quantita=prima.pre_rig_quantita,
            unita_misura="pz" if a_pezzi else prima.pre_rig_unita_misura,
            larghezza_mm=snapshot.get("larghezza_mm"),
            altezza_mm=snapshot.get("altezza_mm"),
            disegno=_disegno_lavoro(sessione, gruppo[0]),
            voci=[
                VoceLavoro(descrizione=r.pre_rig_descrizione, quantita=r.pre_rig_quantita,
                           unita_misura="pz" if a_pezzi else r.pre_rig_unita_misura)
                for r in altre if r.pre_rig_descrizione
            ],
        ))
    cliente = v.pre_ver_cliente_snapshot or {}
    referenti = [ReferenteLavoro(**{k: r.get(k) for k in ReferenteLavoro.model_fields}) for r in cliente.get("referenti") or []]
    return SchedaLavoro(
        versione_id=v.pre_ver_id,
        preventivo_id=p.pre_pre_id,
        numero=p.pre_pre_numero,
        revisione=v.pre_ver_numero,
        oggetto=p.pre_pre_oggetto,
        firmata_il=firma.pre_fir_esito_il if firma else None,
        cliente=cliente.get("denominazione"),
        referente=cliente.get("referente"),
        telefono=(referenti[0].telefono if referenti else None) or cliente.get("telefono"),
        referenti=referenti,
        elementi=elementi,
    )


def scheda_lavoro_pdf(
    sessione: Session, *versioni_id: uuid.UUID, indirizzo_cantiere: str | None = None
) -> bytes | None:
    """PDF "Scheda lavoro" di una o più versioni firmate (preventivo e varianti), generato al momento e non salvato.

    L'indirizzo del cantiere lo passa Cantieri tramite Commesse; se manca il PDF non ne stampa nessuno.
    """
    schede = [s for s in (scheda_lavoro(sessione, i) for i in versioni_id) if s is not None]
    return pdf_lavoro.genera(schede, indirizzo_cantiere) if schede else None


def _nome_file(p: Preventivo, v: Versione) -> str:
    """Numero, cliente, cantiere e data del preventivo (Mattia, 01/01/2027)."""
    cliente = v.pre_ver_cliente_snapshot or {}
    # "Via Roma 1, 37100 Verona, VR" -> "Via Roma 1, Verona"
    cantiere = re.sub(r", [A-Z]{2}$", "", re.sub(r"\b\d{5} ", "", cliente.get("indirizzo_lavoro") or ""))
    parti = [
        p.pre_pre_numero + (f" rev {v.pre_ver_numero}" if v.pre_ver_numero > 1 else ""),
        cliente.get("denominazione") or "",
        cantiere,
        f"{v.pre_ver_data_emissione:%d-%m-%Y}",
    ]
    puliti = (" ".join(re.sub(r'[\\/:*?"<>|\x00-\x1f]', "-", x).split())[:60].strip(" .,") for x in parti)
    return " - ".join(x for x in puliti if x) + ".pdf"


def _scadenza_con(v: Versione, data: date) -> date:
    """Scadenza se il preventivo porta questa data: 30 giorni, oppure quella messa a mano."""
    scadenza = v.pre_ver_valida_fino
    if scadenza is None or (
        v.pre_ver_data_emissione and scadenza == calcoli.scadenza_validita(v.pre_ver_data_emissione, VALIDITA_GIORNI)
    ):
        scadenza = calcoli.scadenza_validita(data, VALIDITA_GIORNI)
    return scadenza


def _salva_pdf(sessione: Session, p: Preventivo, v: Versione, utente_id) -> None:
    v.pre_ver_cor_doc_id = core.documenti.salva(
        sessione, _genera_pdf(sessione, p, v, v.pre_ver_cliente_snapshot), MODULO, _nome_file(p, v),
        riferimento_id=v.pre_ver_id, utente_id=utente_id, mime="application/pdf",
    )


def _segna_configurazioni_in_uso(sessione: Session, v: Versione, utente_id) -> None:
    """Da qui le configurazioni non si modificano più nel Configuratore (specifica 04, §4.2)."""
    for r in repository.righe_di(sessione, v.pre_ver_id):
        if r.pre_rig_tipo != TipoRiga.PRODOTTO_CONFIGURATO or r.pre_rig_cfg_cnf_id is None:
            continue
        try:
            configuratore.segna_in_uso(sessione, r.pre_rig_cfg_cnf_id, utente_id)
        except configuratore.ErroreConfiguratore as e:
            raise ErrorePreventivi(f"Riga {r.pre_rig_ordine} ({r.pre_rig_codice or 'prodotto'}): {e}") from e


def _blocca(sessione: Session, p: Preventivo, v: Versione, utente_id, data: date | None = None) -> None:
    """Primo invio: copia del cliente, date, PDF definitivo della versione, blocco."""
    if not any(r.pre_rig_tipo in calcoli.TIPI_CON_IMPORTO for r in repository.righe_di(sessione, v.pre_ver_id)):
        raise ErrorePreventivi("Il preventivo non ha righe con un importo")
    if any((r.pre_rig_descrizione or "").startswith(DA_COMPLETARE) for r in repository.righe_di(sessione, v.pre_ver_id)):
        raise ErrorePreventivi("Ci sono posizioni ancora da completare: completale o toglile prima di inviare")
    _segna_configurazioni_in_uso(sessione, v, utente_id)
    prima = _valori(v)
    data = data or _oggi()
    v.pre_ver_valida_fino = _scadenza_con(v, data)
    v.pre_ver_data_emissione = data
    v.pre_ver_cliente_snapshot = _snapshot_cliente(sessione, p)
    v.pre_ver_layout = _layout(sessione, v).value  # da qui non segue più il tipo di cliente
    _salva_pdf(sessione, p, v, utente_id)
    v.pre_ver_bloccata_il = _adesso()
    v.pre_ver_stato = StatoVersione.INVIATA.value
    v.pre_ver_modificato_da = utente_id
    sessione.flush()
    _audit(sessione, "versioni", v.pre_ver_id, AzioneAudit.MODIFICA, prima, _valori(v), utente_id)


def _cambia_data(sessione: Session, p: Preventivo, v: Versione, data: date, utente_id) -> None:
    """Reinvio con un'altra data: PDF nuovo con gli stessi prezzi, quello di prima resta tra i documenti."""
    prima = _valori(v)
    scadenza = _scadenza_con(v, data)
    if scadenza != v.pre_ver_valida_fino:
        v.pre_ver_promemoria_inviato_il = None  # la scadenza nuova ha il suo promemoria
    v.pre_ver_valida_fino = scadenza
    v.pre_ver_data_emissione = data
    _salva_pdf(sessione, p, v, utente_id)
    v.pre_ver_modificato_da = utente_id
    sessione.flush()
    _audit(sessione, "versioni", v.pre_ver_id, AzioneAudit.MODIFICA, prima, _valori(v), utente_id)


# =====================================================================
# Invio
# =====================================================================


def _destinatario_normalizzato(canale: CanaleInvio, valore: str | None) -> str | None:
    try:
        if canale == CanaleInvio.WHATSAPP:
            numero = anagrafiche.normalizza_telefono(valore)
            if not numero:
                raise ErrorePreventivi("Manca il numero WhatsApp")
            return numero
        if canale == CanaleInvio.EMAIL:
            email = anagrafiche.normalizza_email(valore)
            if not email:
                raise ErrorePreventivi("Manca l'indirizzo email")
            return email
    except anagrafiche.ErroreAnagrafiche as e:
        raise ErrorePreventivi(str(e)) from e
    return valore


def _messaggio(
    sessione: Session, p: Preventivo, v: Versione, tipo: TipoInvio, canale: CanaleInvio, scritto: str | None = None
) -> tuple[str, str]:
    """Oggetto e testo: il messaggio scritto a mano, il testo modello predefinito o quello del layout (23/12/2026)."""
    valori = _valori_testi(p, v, v.pre_ver_cliente_snapshot)
    if tipo.value in vendita.TESTI_SEQUENZA:
        return vendita.riempi(vendita.OGGETTI_SEQUENZA[tipo.value], valori), vendita.riempi(vendita.TESTI_SEQUENZA[tipo.value], valori)
    promemoria = tipo == TipoInvio.PROMEMORIA_SCADENZA
    layout = _layout(sessione, v).value
    if canale == CanaleInvio.WHATSAPP:
        del_layout = vendita.WHATSAPP_PROMEMORIA if promemoria else vendita.WHATSAPP_INVIO
    else:
        del_layout = (vendita.EMAIL_PROMEMORIA if promemoria else vendita.EMAIL_INVIO)[layout]
    oggetto = (vendita.OGGETTO_PROMEMORIA if promemoria else vendita.OGGETTO_INVIO)[layout]
    modello = _testo_predefinito(
        sessione, TipoTesto.MESSAGGIO_PROMEMORIA if promemoria else TipoTesto.MESSAGGIO_INVIO
    )
    return vendita.riempi(oggetto, valori), vendita.riempi(scritto or modello or del_layout, valori)


def _spedisci(
    sessione: Session,
    p: Preventivo,
    v: Versione,
    tipo: TipoInvio,
    canale: CanaleInvio,
    destinatario: str | None,
    recapito_id,
    messaggio: str | None,
    utente_id,
) -> Invio:
    oggetto, testo = _messaggio(sessione, p, v, tipo, canale, messaggio)
    invio = Invio(
        pre_inv_id=uuid.uuid4(),
        pre_inv_pre_ver_id=v.pre_ver_id,
        pre_inv_tipo=tipo.value,
        pre_inv_canale=canale.value,
        pre_inv_destinatario=destinatario,
        pre_inv_ana_rec_id=recapito_id,
        pre_inv_messaggio=testo,
        pre_inv_stato=StatoInvio.IN_CODA.value,
        pre_inv_data_ora=_adesso(),
        pre_inv_creato_da=utente_id,
        pre_inv_modificato_da=utente_id,
    )
    sessione.add(invio)
    sessione.flush()
    if canale == CanaleInvio.A_MANO:
        invio.pre_inv_stato = StatoInvio.CONSEGNATO.value
    else:
        richiesta = RichiestaMessaggio(
            canale=CanaleMessaggio(canale.value),
            destinatario=destinatario,
            oggetto=oggetto,
            testo=testo,
            allegati=[v.pre_ver_cor_doc_id] if v.pre_ver_cor_doc_id else [],
            modello_meta=MODELLO_META_INVIO if canale == CanaleInvio.WHATSAPP else None,
            parametri_modello=[p.pre_pre_numero, str(v.pre_ver_numero), f"{v.pre_ver_valida_fino:%d/%m/%Y}"],
            modulo_origine=MODULO,
            # Lo stato arriva con core.messaggio_aggiornato: riferimento = il singolo invio (decisione 05/12/2026).
            riferimento_id=invio.pre_inv_id,
            chiave_idempotenza=str(invio.pre_inv_id),
        )
        invio.pre_inv_id_esterno = core.messaggi().invia_messaggio(richiesta)
    sessione.flush()
    _audit(sessione, "invii", invio.pre_inv_id, AzioneAudit.CREA, None, _valori(invio), utente_id)
    return invio


def invia(
    sessione: Session, versione_id: uuid.UUID, richiesta: RichiestaInvio, utente_id: uuid.UUID | None = None
) -> VersioneInfo:
    """Invia la versione corrente per email, WhatsApp o "a mano". Il primo invio blocca la versione e crea il PDF;
    i successivi rimandano lo stesso PDF, salvo che si cambi la data."""
    v, p = _versione_e_preventivo(sessione, versione_id)
    _controlla_modificabile(p)
    if v.pre_ver_id != p.pre_pre_corrente_pre_ver_id:
        raise ErrorePreventivi("Si invia solo la versione corrente")
    if v.pre_ver_stato not in (StatoVersione.BOZZA, StatoVersione.INVIATA):
        raise ErrorePreventivi("Questa versione non si può più inviare: crea una nuova versione")
    if v.pre_ver_valida_fino and v.pre_ver_valida_fino < _oggi():
        raise ErrorePreventivi("La versione è scaduta: crea una nuova versione")
    if richiesta.data_emissione:
        scadenza = _scadenza_con(v, richiesta.data_emissione)
        if scadenza < max(richiesta.data_emissione, _oggi()):
            raise ErrorePreventivi(
                f"Con questa data il preventivo scadrebbe il {scadenza:%d/%m/%Y}: cambia la data o la scadenza"
            )

    destinatari = [
        (d.canale, _destinatario_normalizzato(d.canale, d.destinatario), d.recapito_id)
        for d in richiesta.destinatari
    ]
    # Prima di bloccare la versione si controlla che i servizi esterni ci siano.
    if any(c != CanaleInvio.A_MANO for c, _, _ in destinatari):
        core.messaggi()

    if v.pre_ver_bloccata_il is None:
        _blocca(sessione, p, v, utente_id, richiesta.data_emissione)
        p.pre_pre_messaggi_fermati_il = None  # una versione nuova fa ripartire i messaggi
    elif richiesta.data_emissione and richiesta.data_emissione != v.pre_ver_data_emissione:
        _cambia_data(sessione, p, v, richiesta.data_emissione, utente_id)
    for canale, destinatario, recapito_id in destinatari:
        _spedisci(sessione, p, v, TipoInvio.PREVENTIVO, canale, destinatario, recapito_id, richiesta.messaggio, utente_id)

    if p.pre_pre_stato != StatoPreventivo.INVIATO:
        prima = _valori(p)
        p.pre_pre_stato = StatoPreventivo.INVIATO.value
        p.pre_pre_modificato_da = utente_id
        sessione.flush()
        _audit(sessione, "preventivi", p.pre_pre_id, AzioneAudit.MODIFICA, prima, _valori(p), utente_id)
    core.eventi.pubblica(
        sessione,
        events.PREVENTIVO_INVIATO,
        {
            "preventivo_id": p.pre_pre_id,
            "versione_id": v.pre_ver_id,
            "canali": sorted({c.value for c, _, _ in destinatari}),
            "totale": str(v.pre_ver_totale),
        },
    )
    return get_versione(sessione, v.pre_ver_id)


# =====================================================================
# Accettazione registrata dall'ufficio
# =====================================================================


def _segna_firmata(sessione: Session, p: Preventivo, v: Versione, f: Firma, utente_id) -> None:
    prima_p, prima_v = _valori(p), _valori(v)
    corrente = repository.versione(sessione, p.pre_pre_corrente_pre_ver_id)
    if corrente and corrente.pre_ver_id != v.pre_ver_id and corrente.pre_ver_stato in (
        StatoVersione.BOZZA, StatoVersione.INVIATA
    ):
        corrente.pre_ver_stato = StatoVersione.SUPERATA.value
    v.pre_ver_stato = StatoVersione.FIRMATA.value
    v.pre_ver_modificato_da = utente_id
    p.pre_pre_corrente_pre_ver_id = v.pre_ver_id
    p.pre_pre_stato = StatoPreventivo.FIRMATO.value
    p.pre_pre_modificato_da = utente_id
    sessione.flush()
    _audit(sessione, "versioni", v.pre_ver_id, AzioneAudit.MODIFICA, prima_v, _valori(v), utente_id)
    _audit(sessione, "preventivi", p.pre_pre_id, AzioneAudit.MODIFICA, prima_p, _valori(p), utente_id)
    core.eventi.pubblica(
        sessione,
        events.PREVENTIVO_FIRMATO,
        {
            "preventivo_id": p.pre_pre_id,
            "versione_id": v.pre_ver_id,
            "soggetto_id": p.pre_pre_ana_sog_id,
            "agente_id": p.pre_pre_age_age_id,
            "variante_di_id": p.pre_pre_variante_di_pre_pre_id,
            "metodo": f.pre_fir_metodo,
            "totale_imponibile": str(v.pre_ver_totale_imponibile),
            "totale": str(v.pre_ver_totale),
            "documento_id": f.pre_fir_cor_doc_id,
            "titolo": p.pre_pre_oggetto,
            "indirizzo_id": p.pre_pre_ana_ind_id,
        },
    )


def _controlla_validita(p: Preventivo, v: Versione, confermato: bool) -> None:
    fuori_validita = (
        v.pre_ver_id != p.pre_pre_corrente_pre_ver_id
        or v.pre_ver_stato in (StatoVersione.SUPERATA, StatoVersione.SCADUTA, StatoVersione.RIFIUTATA)
        or (v.pre_ver_valida_fino is not None and v.pre_ver_valida_fino < _oggi())
    )
    if fuori_validita and not confermato:
        raise ConfermaNecessaria(
            "Il cliente ha accettato una versione superata, rifiutata o scaduta: conferma per registrarla"
        )


def trasforma_in_commessa(
    sessione: Session,
    versione_id: uuid.UUID,
    dati: DatiTrasformaInCommessa,
    utente_id: uuid.UUID | None = None,
) -> VersioneInfo:
    """"Trasforma in commessa" (Mattia, 28/12/2026): l'ufficio conferma il preventivo senza firma né file.

    Una versione mai inviata si blocca come al primo invio; poi parte preventivo_firmato come per le altre accettazioni.
    """
    v, p = _versione_e_preventivo(sessione, versione_id)
    _controlla_modificabile(p)
    if v.pre_ver_bloccata_il is None:
        if v.pre_ver_id != p.pre_pre_corrente_pre_ver_id:
            raise ErrorePreventivi("Si trasforma in commessa solo la versione corrente")
        _blocca(sessione, p, v, utente_id)
    _controlla_validita(p, v, dati.conferma_fuori_validita)
    f = Firma(
        pre_fir_id=uuid.uuid4(),
        pre_fir_pre_ver_id=v.pre_ver_id,
        pre_fir_metodo=MetodoFirma.CONFERMA_UFFICIO.value,
        pre_fir_stato=StatoFirma.FIRMATA.value,
        pre_fir_richiesta_il=_adesso(),
        pre_fir_esito_il=_adesso(),
        pre_fir_creato_da=utente_id,
        pre_fir_modificato_da=utente_id,
    )
    sessione.add(f)
    sessione.flush()
    _audit(sessione, "firme", f.pre_fir_id, AzioneAudit.CREA, None, _valori(f), utente_id)
    _segna_firmata(sessione, p, v, f, utente_id)
    return get_versione(sessione, v.pre_ver_id)


def registra_accettazione(
    sessione: Session,
    versione_id: uuid.UUID,
    dati: DatiAccettazione,
    file: bytes | None = None,
    nome_file: str | None = None,
    utente_id: uuid.UUID | None = None,
) -> VersioneInfo:
    """"Registra accettazione": il cliente ha accettato con un'email scritta da lui o rimandando il PDF firmato."""
    if dati.metodo == MetodoFirma.CODICE_WHATSAPP:
        raise ErrorePreventivi("La firma con codice WhatsApp non è più prevista: usa l'email o il PDF firmato")
    if dati.metodo == MetodoFirma.CONFERMA_UFFICIO:
        raise ErrorePreventivi("Per confermare senza documento usa \"Trasforma in commessa\"")
    v, p = _versione_e_preventivo(sessione, versione_id)
    _controlla_modificabile(p)
    if v.pre_ver_bloccata_il is None:
        raise ErrorePreventivi("La versione non è ancora stata inviata al cliente")
    _controlla_validita(p, v, dati.conferma_fuori_validita)
    if dati.contatto_id is None and not file:
        raise ErrorePreventivi("Collega il messaggio del cliente dalla timeline oppure carica il file")

    documento_id = None
    if dati.contatto_id:
        contatto = anagrafiche.get_contatto(sessione, dati.contatto_id)
        if contatto is None:
            raise ErrorePreventivi("Messaggio della timeline non trovato")
        if contatto.soggetto_id != p.pre_pre_ana_sog_id:
            raise ErrorePreventivi("Il messaggio non è del cliente del preventivo")
        if contatto.allegati:
            preferito = next((a for a in contatto.allegati if a.estensione.lower() == "pdf"), contatto.allegati[0])
            documento_id = preferito.documento_id
    if file:
        documento_id = core.documenti.salva(
            sessione, file, MODULO, nome_file or "accettazione cliente", riferimento_id=v.pre_ver_id,
            utente_id=utente_id,
        )
    if dati.metodo == MetodoFirma.PDF_FIRMATO_CLIENTE and documento_id is None:
        raise ErrorePreventivi("Per il PDF firmato serve il file: caricalo o scegli un messaggio con allegato")

    f = Firma(
        pre_fir_id=uuid.uuid4(),
        pre_fir_pre_ver_id=v.pre_ver_id,
        pre_fir_metodo=dati.metodo.value,
        pre_fir_stato=StatoFirma.FIRMATA.value,
        pre_fir_richiesta_il=_adesso(),
        pre_fir_esito_il=_adesso(),
        pre_fir_firmatario_nome=dati.firmatario_nome,
        pre_fir_firmatario_cognome=dati.firmatario_cognome,
        pre_fir_firmatario_recapito=dati.firmatario_recapito,
        pre_fir_cor_doc_id=documento_id,
        pre_fir_ana_con_id=dati.contatto_id,
        pre_fir_creato_da=utente_id,
        pre_fir_modificato_da=utente_id,
    )
    sessione.add(f)
    sessione.flush()
    _audit(sessione, "firme", f.pre_fir_id, AzioneAudit.CREA, None, _valori(f), utente_id)
    _segna_firmata(sessione, p, v, f, utente_id)
    return get_versione(sessione, v.pre_ver_id)


def bozza_da_richiesta(
    sessione: Session, soggetto_id: uuid.UUID, testo: str, documenti_id: list[uuid.UUID] | None = None
) -> PreventivoInfo:
    """Preventivo in bozza dai messaggi e dalle foto del cliente (§4.11), da controllare e inviare a mano.

    PUBBLICA, per Agenti IA: va chiamata in sottofondo perché aspetta il modello IA. ErrorePreventivi se non riesce.
    """
    from app.modules.preventivi import bozza  # allegati.py importa questo file

    return bozza.crea_da_richiesta(sessione, soggetto_id, testo, documenti_id or [])


def segna_rifiutato(
    sessione: Session, preventivo_id: uuid.UUID, dati: DatiRifiuto, utente_id: uuid.UUID | None = None
) -> PreventivoDettaglio:
    """Il cliente ha detto di no: l'ufficio registra il motivo e i messaggi si fermano (§4.10)."""
    p = _preventivo(sessione, preventivo_id, per_modifica=True)
    _controlla_modificabile(p)
    v = _versione(sessione, p.pre_pre_corrente_pre_ver_id)
    if p.pre_pre_stato not in (StatoPreventivo.INVIATO, StatoPreventivo.SCADUTO):
        raise ErrorePreventivi("Si segna come rifiutato solo un preventivo inviato o scaduto")
    prima_p, prima_v = _valori(p), _valori(v)
    p.pre_pre_stato = StatoPreventivo.RIFIUTATO.value
    p.pre_pre_rifiuto_motivo = dati.motivo.value
    p.pre_pre_rifiuto_nota = (dati.nota or "").strip() or None
    v.pre_ver_stato = StatoVersione.RIFIUTATA.value
    p.pre_pre_modificato_da = v.pre_ver_modificato_da = utente_id
    sessione.flush()
    _audit(sessione, "preventivi", p.pre_pre_id, AzioneAudit.MODIFICA, prima_p, _valori(p), utente_id)
    _audit(sessione, "versioni", v.pre_ver_id, AzioneAudit.MODIFICA, prima_v, _valori(v), utente_id)
    core.eventi.pubblica(
        sessione, events.PREVENTIVO_RIFIUTATO,
        {"preventivo_id": p.pre_pre_id, "versione_id": v.pre_ver_id, "motivo": dati.motivo.value},
    )
    return get_preventivo(sessione, p.pre_pre_id)


def ferma_messaggi(
    sessione: Session, preventivo_id: uuid.UUID, fermi: bool, utente_id: uuid.UUID | None = None
) -> None:
    """"Ferma i messaggi" e "Riprendi" nella scheda del preventivo."""
    p = _preventivo(sessione, preventivo_id, per_modifica=True)
    prima = _valori(p)
    p.pre_pre_messaggi_fermati_il = _adesso() if fermi else None
    p.pre_pre_modificato_da = utente_id
    sessione.flush()
    _audit(sessione, "preventivi", p.pre_pre_id, AzioneAudit.MODIFICA, prima, _valori(p), utente_id)


def messaggio_aggiornato(sessione: Session, dati: dict) -> None:
    """Ascoltatore di core.messaggio_aggiornato: aggiorna lo stato del singolo invio."""
    if dati.get("modulo_origine") != MODULO or not dati.get("riferimento_id"):
        return
    invio = repository.invio(sessione, _id(dati["riferimento_id"]))
    if invio is None:
        return
    stato = dati.get("stato")
    if stato not in {s.value for s in StatoMessaggio}:
        return
    invio.pre_inv_stato = stato
    invio.pre_inv_errore = dati.get("errore") if stato == StatoMessaggio.ERRORE else None
    if dati.get("id_esterno"):
        invio.pre_inv_id_esterno = str(dati["id_esterno"])
    sessione.flush()


# =====================================================================
# Lavoro notturno: scadenze (ogni notte alle 02:00). I messaggi delle 10:00 stanno in sequenza.py
# =====================================================================


def controlla_scadenze(sessione: Session) -> None:
    """Segna come scadute le versioni oltre la validità. Si può ripetere senza danni."""
    oggi = _oggi()
    for v in repository.versioni_da_far_scadere(sessione, oggi):
        p = _preventivo(sessione, v.pre_ver_pre_pre_id, per_modifica=True)
        v.pre_ver_stato = StatoVersione.SCADUTA.value
        if p.pre_pre_corrente_pre_ver_id == v.pre_ver_id and p.pre_pre_stato == StatoPreventivo.INVIATO:
            prima = _valori(p)
            p.pre_pre_stato = StatoPreventivo.SCADUTO.value
            sessione.flush()
            _audit(sessione, "preventivi", p.pre_pre_id, AzioneAudit.MODIFICA, prima, _valori(p), None)
            core.eventi.pubblica(
                sessione, events.PREVENTIVO_SCADUTO, {"preventivo_id": p.pre_pre_id, "versione_id": v.pre_ver_id}
            )
    sessione.flush()


# =====================================================================
# Testi modello
# =====================================================================


def _info_testo(t: TestoModello) -> TestoModelloInfo:
    return TestoModelloInfo(
        id=t.pre_tmo_id,
        nome=t.pre_tmo_nome,
        tipo=TipoTesto(t.pre_tmo_tipo),
        testo=t.pre_tmo_testo,
        predefinito=t.pre_tmo_predefinito,
        stato=t.pre_tmo_stato,
    )


def _togli_predefinito(sessione: Session, tipo: str, tranne: uuid.UUID) -> None:
    for altro in repository.testi_modello(sessione, tipo):
        if altro.pre_tmo_id != tranne and altro.pre_tmo_predefinito:
            altro.pre_tmo_predefinito = False


def elenco_testi_modello(sessione: Session, tipo: TipoTesto | None = None) -> list[TestoModelloInfo]:
    return [_info_testo(t) for t in repository.testi_modello(sessione, tipo.value if tipo else None)]


def crea_testo_modello(sessione: Session, dati: DatiTestoModello, utente_id: uuid.UUID | None = None) -> TestoModelloInfo:
    t = TestoModello(
        pre_tmo_id=uuid.uuid4(),
        pre_tmo_nome=dati.nome,
        pre_tmo_tipo=dati.tipo.value,
        pre_tmo_testo=dati.testo,
        pre_tmo_predefinito=dati.predefinito,
        pre_tmo_stato="attivo",
        pre_tmo_creato_da=utente_id,
        pre_tmo_modificato_da=utente_id,
    )
    sessione.add(t)
    sessione.flush()
    if dati.predefinito:
        _togli_predefinito(sessione, t.pre_tmo_tipo, t.pre_tmo_id)
    sessione.flush()
    _audit(sessione, "testi_modello", t.pre_tmo_id, AzioneAudit.CREA, None, _valori(t), utente_id)
    return _info_testo(t)


def modifica_testo_modello(
    sessione: Session, testo_id: uuid.UUID, dati: ModificaTestoModello, utente_id: uuid.UUID | None = None
) -> TestoModelloInfo:
    """Cambiare un modello non tocca i preventivi già fatti: il testo è stato copiato nella versione."""
    t = repository.testo_modello(sessione, testo_id)
    if t is None:
        raise NonTrovato("Testo modello non trovato")
    prima = _valori(t)
    cambi = dati.model_dump(exclude_unset=True)
    if "nome" in cambi:
        t.pre_tmo_nome = cambi["nome"]
    if "testo" in cambi:
        t.pre_tmo_testo = cambi["testo"]
    if "predefinito" in cambi:
        t.pre_tmo_predefinito = bool(cambi["predefinito"])
        if t.pre_tmo_predefinito:
            _togli_predefinito(sessione, t.pre_tmo_tipo, t.pre_tmo_id)
    t.pre_tmo_modificato_da = utente_id
    sessione.flush()
    _audit(sessione, "testi_modello", t.pre_tmo_id, AzioneAudit.MODIFICA, prima, _valori(t), utente_id)
    return _info_testo(t)


def archivia_testo_modello(sessione: Session, testo_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> TestoModelloInfo:
    t = repository.testo_modello(sessione, testo_id)
    if t is None:
        raise NonTrovato("Testo modello non trovato")
    prima = _valori(t)
    t.pre_tmo_stato = "archiviato"
    t.pre_tmo_predefinito = False
    t.pre_tmo_modificato_da = utente_id
    sessione.flush()
    _audit(sessione, "testi_modello", t.pre_tmo_id, AzioneAudit.ARCHIVIA, prima, _valori(t), utente_id)
    return _info_testo(t)
