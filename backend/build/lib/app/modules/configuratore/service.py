"""Funzioni del modulo Configuratore usabili dagli altri moduli e dalle API (PUBBLICO).

Uso tipico da un altro modulo:

    from app.modules.configuratore import service as configuratore
    c = configuratore.get_configurazione(sessione, cfg_cnf_id)   # snapshot prezzato per la riga del preventivo
    configuratore.segna_in_uso(sessione, cfg_cnf_id)              # all'invio del preventivo: da qui è bloccata

Tutte le funzioni ricevono come primo argomento la `sessione` SQLAlchemy: il commit lo fa chi chiama.
Ogni modifica viene registrata in core.audit. Il prezzo che passa al preventivo è sempre quello di listino;
il prezzo consigliato dall'agente tecnico è solo un suggerimento.
Specifica: docs/specifiche/03-configuratore.md, sezioni 4 e 6.
"""

import dataclasses
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import BinaryIO
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.schemas import AzioneAudit
from app.core.service import anteprima_documenti, audit, documenti, eventi
from app.modules.configuratore import (
    consigliato, disegno, events, inferriate, parapetti, persiane, porte, portoni, prezzi, regole, repository, tapparelle,
    trasmittanza, zanzariere,
)
from app.modules.configuratore.models import (
    Configurazione,
    Opzione,
    Prezzo,
    Prodotto,
    RigaConfigurazione,
    RigaDistintaConfigurazione,
    SchedaTecnica,
    Valore,
    VoceSchedaTecnica,
)
from app.modules.configuratore.schemas import (
    APERTURE_CON_LATO,
    APERTURE_FISSE,
    APERTURE_SCORREVOLI,
    TIPI_CALCOLO_ARTICOLO,
    Anta,
    ArticoloDettaglio,
    ArticoloInfo,
    CopiaArticolo,
    DatiArticolo,
    FiltriArticoli,
    NuovoArticolo,
    NuovoPrezzo,
    InferriataInfo,
    PersianaInfo,
    ZanzarieraInfo,
    ParapettoInfo,
    PortoneInfo,
    TapparellaInfo,
    LatoCerniere,
    PortaInfo,
    VarianteDisegno,
    PrezzoArticolo,
    AnteprimaConfigurazione,
    AperturaAnta,
    CategoriaInfo,
    ConfigurazionePrezzata,
    DatiConfigurazione,
    DettaglioPrezzo,
    DistintaConfigurazione,
    EsitoTecnico,
    EsitoValidazione,
    FiltriConfigurazioni,
    Gravita,
    ListinoInfo,
    MaterialeInfo,
    MontaggioCantiere,
    OpzioneInfo,
    OpzioneScelta,
    OrigineDistinta,
    PassoPercorso,
    ProdottoDettaglio,
    ProdottoInfo,
    QuantitaFatturate,
    QuantitaVoce,
    RigaDistintaInfo,
    Scelta,
    StatoConfigurazione,
    TipoOpzione,
    ValoreInfo,
    ArticoloDelGruppo,
    DatiVariante,
    FiltriVarianti,
    FonteConsigliata,
    GruppoVarianti,
    NuovaVariante,
    NuovoPrezzoVariante,
    UsoVariante,
    VarianteDettaglio,
    VarianteListino,
    VoceMontaggio,
    DatiScheda,
    NonServe,
    RifVoce,
    SchedaDaStampare,
    SchedaTecnicaInfo,
    SchedeTecniche,
    TipoScheda,
    VoceListino,
    VoceSchedabile,
)

MODULO = "configuratore"
FUSO_ITALIA = ZoneInfo("Europe/Rome")


class ErroreConfiguratore(Exception):
    """Dato non valido o operazione non permessa."""


class NonTrovato(ErroreConfiguratore):
    pass


class ConfigurazioneBloccata(ErroreConfiguratore):
    """La configurazione è già usata in un preventivo: si crea una nuova versione."""


def _oggi() -> date:
    return datetime.now(FUSO_ITALIA).date()


def _adesso() -> datetime:
    return datetime.now(UTC)


def _riga(oggetto) -> dict:
    valori = {}
    for colonna in oggetto.__table__.columns:
        v = getattr(oggetto, colonna.key)
        valori[colonna.key] = str(v) if isinstance(v, Decimal) else v
    return valori


def _audit(sessione: Session, tabella: str, record_id: uuid.UUID, azione: AzioneAudit, prima, dopo, utente_id):
    audit.registra(sessione, MODULO, tabella, record_id, azione, prima, dopo, utente_id)


# =====================================================================
# Catalogo
# =====================================================================


# Gruppi del listino Tomellini con il disegno della finestra (Allegato S, S.1).
GRUPPI_SERRAMENTI = consigliato.GRUPPI_SERRAMENTI


def ha_disegno_finestra(codice_categoria: str | None) -> bool:
    """Vero per i serramenti del listino e per le categorie SERRAMENTI* create prima nel CRM (C77K, D77...)."""
    return bool(codice_categoria) and (
        codice_categoria in GRUPPI_SERRAMENTI or codice_categoria.startswith("SERRAMENTI")
    )


def tipo_disegno(codice_categoria: str | None, nome: str | None) -> tuple[str | None, object]:
    """("finestra", None) per i serramenti (Allegato S), ("porta", porta) per le porte (Allegato T),
    ("inferriata", inferriata) per le inferriate (Allegato U), ("parapetto" o "cancello", parapetto) per il gruppo
    parapetti, recinzioni e cancelli (Allegato X), ("tapparella", telo) per i teli delle tapparelle (Allegato Z),
    ("zanzariera", zanzariera) per le zanzariere (Allegato Y), ("persiana", persiana) per le persiane vendute da
    sole (Allegato AB), ("portone", portone) per portoni e serrande e per il portone scorrevole REI (Allegato AD),
    altrimenti (None, None): niente disegno né ante."""
    if portoni.e_portone(codice_categoria, nome) and (
        codice_categoria in portoni.GRUPPI or codice_categoria in porte.GRUPPI_PORTE
    ):
        return ("portone", portoni.leggi_portone(nome))
    if codice_categoria == persiane.GRUPPO_PERSIANE:
        persiana = persiane.leggi_persiana(nome)
        return ("persiana", persiana) if persiana else (None, None)
    if codice_categoria == zanzariere.GRUPPO_ZANZARIERE:
        zanzariera = zanzariere.leggi_zanzariera(nome)
        return ("zanzariera", zanzariera) if zanzariera else (None, None)
    if codice_categoria == tapparelle.GRUPPO_TAPPARELLE:
        telo = tapparelle.leggi_tapparella(nome)
        return ("tapparella", telo) if telo else (None, None)
    if codice_categoria == parapetti.GRUPPO_PARAPETTI:
        par = parapetti.leggi_parapetto(nome)
        if par is None:
            return (None, None)
        return ("cancello" if par.cancello else "parapetto", par)
    if codice_categoria == inferriate.GRUPPO_INFERRIATE:
        inferriata = inferriate.leggi_inferriata(nome)
        return ("inferriata", inferriata) if inferriata else (None, None)
    if codice_categoria in porte.GRUPPI_PORTE:
        porta = porte.leggi_porta(nome)
        return ("porta", porta) if porta else (None, None)
    return ("finestra", None) if ha_disegno_finestra(codice_categoria) else (None, None)


def _tipo_disegno_prodotto(sessione: Session, p: Prodotto, codici: dict | None = None):
    codici = codici if codici is not None else repository.codici_categorie(sessione)
    return tipo_disegno(codici.get(p.cfg_prd_cfg_cat_id), p.cfg_prd_nome)


def _info_prodotto(p: Prodotto, codici_categorie: dict[uuid.UUID, str]) -> ProdottoInfo:
    tipo, forma = tipo_disegno(codici_categorie.get(p.cfg_prd_cfg_cat_id), p.cfg_prd_nome)
    porta = forma if tipo == "porta" else None
    inferriata = forma if tipo == "inferriata" else None
    zanzariera = forma if tipo == "zanzariera" else None
    persiana = forma if tipo == "persiana" else None
    telo = forma if tipo == "tapparella" else None
    par = forma if tipo in ("parapetto", "cancello") else None
    portone = forma if tipo == "portone" else None
    return ProdottoInfo(
        id=p.cfg_prd_id,
        categoria_id=p.cfg_prd_cfg_cat_id,
        codice=p.cfg_prd_codice,
        nome=p.cfg_prd_nome,
        descrizione=p.cfg_prd_descrizione,
        materiale=p.cfg_prd_materiale,
        sistema=p.cfg_prd_sistema,
        unita_misura=p.cfg_prd_unita_misura,
        larghezza_min_mm=p.cfg_prd_larghezza_min_mm,
        larghezza_max_mm=p.cfg_prd_larghezza_max_mm,
        altezza_min_mm=p.cfg_prd_altezza_min_mm,
        altezza_max_mm=p.cfg_prd_altezza_max_mm,
        tipi=list(p.cfg_prd_tipi or []),
        codice_esterno=p.cfg_prd_codice_esterno,
        peso_anta_max_kg=p.cfg_prd_peso_anta_max_kg,
        documento_id=p.cfg_prd_cor_doc_id,
        descrizione_interna=p.cfg_prd_descrizione_interna,
        nascondi_pdf=bool(p.cfg_prd_nascondi_pdf),
        importo_compreso=bool(p.cfg_prd_importo_compreso),
        con_disegno=tipo is not None,
        tipo_disegno=tipo,
        porta=PortaInfo(**dataclasses.asdict(porta)) if porta else None,
        inferriata=InferriataInfo(**dataclasses.asdict(inferriata)) if inferriata else None,
        zanzariera=ZanzarieraInfo(**dataclasses.asdict(zanzariera)) if zanzariera else None,
        persiana=PersianaInfo(**dataclasses.asdict(persiana), con_lato=persiana.con_lato) if persiana else None,
        tapparella=TapparellaInfo(**dataclasses.asdict(telo)) if telo else None,
        parapetto=ParapettoInfo(**dataclasses.asdict(par)) if par else None,
        portone=PortoneInfo(**dataclasses.asdict(portone), scelta=portone.scelta) if portone else None,
    )


def elenca_categorie(sessione: Session) -> list[CategoriaInfo]:
    return [
        CategoriaInfo(id=c.cfg_cat_id, padre_id=c.cfg_cat_padre_cfg_cat_id, codice=c.cfg_cat_codice,
                      nome=c.cfg_cat_nome, ordine=c.cfg_cat_ordine)
        for c in repository.categorie_attive(sessione)
    ]


def elenca_prodotti(sessione: Session, cfg_cat_id: uuid.UUID | None = None) -> list[ProdottoInfo]:
    codici = repository.codici_categorie(sessione)
    return [_info_prodotto(p, codici) for p in repository.prodotti(sessione, cfg_cat_id)]


def _maggiorazioni(sessione: Session, cfg_prd_id: uuid.UUID) -> dict[uuid.UUID, str]:
    """Maggiorazione in parole di ogni valore che ha un prezzo nel listino in vigore oggi."""
    listino = repository.listino_in_vigore(sessione, cfg_prd_id, _oggi())
    if listino is None:
        return {}
    per_valore: dict[uuid.UUID, list[prezzi.RigaPrezzo]] = {}
    for r in repository.prezzi(sessione, listino.cfg_lis_id, cfg_prd_id, _oggi()):
        if r.cfg_prz_cfg_val_id is not None:
            per_valore.setdefault(r.cfg_prz_cfg_val_id, []).append(
                prezzi.RigaPrezzo(valore_id=r.cfg_prz_cfg_val_id, tipo=r.cfg_prz_tipo, importo=r.cfg_prz_importo,
                                  larghezza_da_mm=r.cfg_prz_larghezza_da_mm, formula_quantita=r.cfg_prz_formula_quantita)
            )
    # Le righe che valgono solo oltre una larghezza (rinforzo) vanno in fondo al testo.
    testi = {
        v: prezzi.testo_maggiorazione(sorted(righe, key=lambda r: r.larghezza_da_mm is not None))
        for v, righe in per_valore.items()
    }
    return {v: t for v, t in testi.items() if t}


# Allegato V (Mattia, 17/12/2026): nelle porte dei serramenti la serratura di sicurezza a 3 punti è già scelta
# in ogni configurazione nuova, ma si può togliere ("dai però la possibilità di toglierlo").
OPZIONE_ACCESSORI_FERRAMENTA = "TOM_ACCES_FERR"
SERRATURA_PORTE = "SERR_SIC_ALL_D77"  # "Serratura sicurezza per profilo D77 porta ingresso", a 3 punti
PORTE_SERRAMENTI = frozenset({
    "SERR ALL INGRESSO", "SERR ALL INGR 2 ANTE",  # alluminio
    "SERR PVC INGRESSO", "SERR PVC INGR 2 ANTE", "PORTA US PVC",  # PVC
    "SERR INGRESSO", "SERR LEGN ING 2 ANTE",  # legno
    "SERR ACC INGRESSO",  # acciaio
    "SERR PORTA REI 1 ANT", "SERR REI INGR 2 ANTE", "SERR REI 3 ANTE",  # REI
})


def valori_proposti(p: Prodotto) -> dict[str, list[str]]:
    """Valori già scelti nelle configurazioni nuove dell'articolo, per codice dell'opzione (Allegato V).
    Le opzioni che l'articolo non ha si ignorano. Lo smaltimento si spunta a mano (Mattia, 18/12/2026)."""
    proposti: dict[str, list[str]] = {}
    if p.cfg_prd_codice_esterno in PORTE_SERRAMENTI:
        proposti[OPZIONE_ACCESSORI_FERRAMENTA] = [SERRATURA_PORTE]
    return proposti


def get_prodotto(sessione: Session, cfg_prd_id: uuid.UUID) -> ProdottoDettaglio | None:
    p = repository.prodotto(sessione, cfg_prd_id)
    if p is None:
        return None
    opzioni = repository.opzioni_attive(sessione, p.cfg_prd_id)
    valori = repository.valori_attivi(sessione, [o.cfg_opz_id for o in opzioni])
    maggiorazioni = _maggiorazioni(sessione, p.cfg_prd_id)
    proposti = valori_proposti(p)
    codici = repository.codici_categorie(sessione)
    categoria = codici.get(p.cfg_prd_cfg_cat_id)
    return ProdottoDettaglio(
        **_info_prodotto(p, codici).model_dump(),
        opzioni=[
            OpzioneInfo(
                id=o.cfg_opz_id,
                codice=o.cfg_opz_codice,
                nome=o.cfg_opz_nome,
                tipo=TipoOpzione(o.cfg_opz_tipo),
                obbligatoria=regole.opzione_obbligatoria(categoria, o.cfg_opz_codice, o.cfg_opz_obbligatoria),
                predefinito_id=o.cfg_opz_predefinito_cfg_val_id,
                passo=_passo(o),
                aiuto=o.cfg_opz_aiuto,
                visibile=o.cfg_opz_visibile,
                valori_proposti=proposti.get(o.cfg_opz_codice, []),
                valori=[
                    ValoreInfo(id=v.cfg_val_id, codice=v.cfg_val_codice, nome=v.cfg_val_nome, documento_id=v.cfg_val_cor_doc_id,
                               colore_hex=v.cfg_val_colore_hex, descrizione=v.cfg_val_descrizione,
                               maggiorazione=maggiorazioni.get(v.cfg_val_id))
                    for v in valori
                    if v.cfg_val_cfg_opz_id == o.cfg_opz_id
                ],
            )
            for o in opzioni
        ],
    )


def elenca_listini(sessione: Session) -> list[ListinoInfo]:
    return [
        ListinoInfo(id=x.cfg_lis_id, codice=x.cfg_lis_codice, nome=x.cfg_lis_nome, valido_dal=x.cfg_lis_valido_dal,
                    valido_al=x.cfg_lis_valido_al, stato=x.cfg_lis_stato)
        for x in repository.listini(sessione)
    ]


def elenca_materiali(sessione: Session, filtro: str | None = None) -> list[MaterialeInfo]:
    """Codici materiale esistenti: l'agente tecnico usa solo questi (specifica 03, §4.3)."""
    oggi = _oggi()
    risultato = []
    for m in repository.materiali(sessione, filtro):
        prezzo = repository.prezzo_materiale(sessione, m.cfg_mat_id, oggi)
        risultato.append(MaterialeInfo(
            id=m.cfg_mat_id, codice=m.cfg_mat_codice, descrizione=m.cfg_mat_descrizione,
            unita_misura=m.cfg_mat_unita_misura, prezzo_unitario=prezzo.cfg_pma_prezzo_unitario if prezzo else None,
        ))
    return risultato


# =====================================================================
# Controllo e prezzo
# =====================================================================


NOMI_APERTURE = {
    AperturaAnta.FISSA: "fissa",
    AperturaAnta.BATTENTE: "battente",
    AperturaAnta.RIBALTA: "a ribalta",
    AperturaAnta.ANTA_RIBALTA: "anta-ribalta",
    AperturaAnta.FISSA_TELAIO: "fissa nel telaio",
    AperturaAnta.BATTENTE_ESTERNA: "a spingere",
    AperturaAnta.RIBALTA_MANIGLIA_BASSO: "a ribalta con maniglia in basso",
    AperturaAnta.RIBALTA_MANIGLIA_DESTRA: "a ribalta con maniglia a destra",
    AperturaAnta.RIBALTA_MANIGLIA_SINISTRA: "a ribalta con maniglia a sinistra",
    AperturaAnta.SCORREVOLE: "scorrevole",
    AperturaAnta.ALZANTE_SCORREVOLE: "alzante scorrevole",
    AperturaAnta.TRASLANTE: "traslante",
    AperturaAnta.BILICO_ORIZZONTALE: "a bilico orizzontale",
    AperturaAnta.BILICO_VERTICALE: "a bilico verticale",
    AperturaAnta.LIBRO: "a libro",
    AperturaAnta.ROTOTRASLANTE: "rototraslante",
}
APERTURE_VASISTAS = frozenset({
    AperturaAnta.RIBALTA, AperturaAnta.RIBALTA_MANIGLIA_BASSO, AperturaAnta.RIBALTA_MANIGLIA_DESTRA,
    AperturaAnta.RIBALTA_MANIGLIA_SINISTRA,
})
SOPRALUCE_DISEGNO = {"SOPRALUCE_FISSO": "sopra_fisso", "SOPRALUCE_VASISTAS": "sopra_vasistas", "SOTTOLUCE_FISSO": "sotto_fisso"}


def _ante_risolte(dati: DatiConfigurazione) -> tuple[list[Anta], list[regole.Problema]]:
    """Ante con la larghezza in mm (uguali se non indicata) e i problemi trovati (Allegato C, C.3)."""
    if not dati.ante:
        return [], []
    problemi: list[regole.Problema] = []
    n = len(dati.ante)
    indicate = [a.larghezza_mm for a in dati.ante]
    if all(x is None for x in indicate):
        base, resto = divmod(dati.larghezza_mm, n)
        larghezze = [base + (1 if i < resto else 0) for i in range(n)]
    elif any(x is None for x in indicate):
        # Le ante senza larghezza si dividono quello che resta.
        libere = [i for i, x in enumerate(indicate) if x is None]
        resto_totale = dati.larghezza_mm - sum(x for x in indicate if x is not None)
        base, resto = divmod(max(resto_totale, 0), len(libere))
        larghezze = list(indicate)
        for k, i in enumerate(libere):
            larghezze[i] = base + (1 if k < resto else 0)
    else:
        larghezze = list(indicate)
    if sum(larghezze) != dati.larghezza_mm or min(larghezze) <= 0:
        problemi.append(regole.Problema(
            gravita=Gravita.BLOCCA,
            messaggio=f"La somma delle ante ({sum(larghezze):,} mm) deve essere uguale alla larghezza "
                      f"({dati.larghezza_mm:,} mm)".replace(",", "."),
            passo=PassoPercorso.MISURE,
        ))
    ante = []
    altezza_ante = dati.altezza_mm - (dati.altezza_sopraluce_mm or 0)
    for i, (a, larghezza) in enumerate(zip(dati.ante, larghezze, strict=True), start=1):
        lato = a.lato
        if a.apertura in APERTURE_CON_LATO:
            if lato is None:
                cosa = "il verso di scorrimento" if a.apertura in APERTURE_SCORREVOLI else "il lato delle cerniere"
                problemi.append(regole.Problema(
                    gravita=Gravita.BLOCCA, messaggio=f"Anta {i}: indica {cosa}", passo=PassoPercorso.APERTURA,
                ))
        else:
            lato = None
        # Traversi e inglesine si disegnano soltanto (Allegato Q): un traverso fuori dall'anta non si accetta.
        traversi = sorted(a.traversi_mm)
        if any(t <= 0 or t >= altezza_ante for t in traversi):
            problemi.append(regole.Problema(
                gravita=Gravita.BLOCCA, passo=PassoPercorso.MISURE,
                messaggio=f"Anta {i}: il traverso deve stare dentro l'anta (tra 0 e {altezza_ante:,} mm)".replace(",", "."),
            ))
        antipanico = a.antipanico and a.apertura in (AperturaAnta.BATTENTE, AperturaAnta.BATTENTE_ESTERNA)
        ante.append(Anta(
            larghezza_mm=larghezza, apertura=a.apertura, lato=lato, traversi_mm=traversi,
            inglesine_righe=a.inglesine_righe, inglesine_colonne=a.inglesine_colonne, antipanico=antipanico,
        ))
    return ante, problemi


def _senza_archiviate(sessione: Session, prodotto_id: uuid.UUID, scelte: list[Scelta]) -> list[Scelta]:
    """Toglie le scelte di opzioni e valori archiviati (es. spessore vetro, kit peso: 14/12/2026), così una
    configurazione salvata prima si può ancora modificare o salvare con altre misure."""
    opzioni, valori = repository.scelte_archiviate(sessione, prodotto_id)
    if not opzioni and not valori:
        return scelte
    risultato = []
    for x in scelte:
        if x.opzione in opzioni:
            continue
        tenuti = [v for v in x.valori if (x.opzione, v) not in valori]
        risultato.append(x.model_copy(update={"valori": tenuti}) if tenuti != x.valori else x)
    return risultato


# Gruppi del listino Tomellini con i profili, che portano i nodi per la Uw (Allegato AA; legno e REI dal 19/12/2026).
GRUPPI_PROFILI = frozenset({
    "TOM_PROFILI_NEW", "TOM_PROFILI_PVC_NEW", "TOM_PROFILI_ACCIAIO", "TOM_PROFI_LEGNO_NEW", "TOM_PROFILO_REI",
})

# Un fisso non ha cerniere, maniglia, ferramenta, zanzariera né tapparella (Mattia, 14/12/2026).
OPZIONI_SOLO_APRIBILI = frozenset({
    "CERNIERE", "MANIGLIA", "ZANZARIERA", "TAPPARELLA", "CASSONETTO", "COLORE_CASSONETTO", "POSA_MONOBLOCCO",
    "SCURO", "ANTE_SCURO", "TIPO_SCURO",  # niente scuro: sul fisso resta solo la veneziana interna
})
VALORI_SOLO_APRIBILI = {"ACCESSORI": frozenset({"RC2"})}  # ferramenta antieffrazione


def _tutto_fisso(ante: list[Anta], scelte: list[Scelta]) -> bool:
    """Vero se la finestra non ha ante apribili (tutte fisse o tipologia FISSO)."""
    if ante:
        return all(a.apertura in APERTURE_FISSE for a in ante)
    tipologia = next((s.valori for s in scelte if s.opzione == "TIPOLOGIA"), [])
    return list(tipologia) == ["FISSO"]


def _scelte_dalle_ante(scelte: list[Scelta], ante: list[Anta]) -> list[Scelta]:
    """TIPOLOGIA e APERTURA si ricavano dalle ante, così regole e listino restano quelli di prima."""
    if not ante:
        return scelte
    # Le aperture dell'Allegato Q valgono come quelle di prima per regole e listino dei prodotti CRM.
    aperture = [
        AperturaAnta.FISSA if a.apertura in APERTURE_FISSE
        else AperturaAnta.RIBALTA if a.apertura in APERTURE_VASISTAS
        else a.apertura if a.apertura == AperturaAnta.ANTA_RIBALTA
        else AperturaAnta.BATTENTE
        for a in ante
    ]
    if all(x == AperturaAnta.FISSA for x in aperture):
        tipologia, apertura = "FISSO", "NESSUNA"
    elif len(ante) == 1 and aperture[0] == AperturaAnta.RIBALTA:
        tipologia, apertura = "VASISTAS", "VASISTAS"
    else:
        tipologia = f"ANTE_{len(ante)}"
        if AperturaAnta.ANTA_RIBALTA in aperture:
            apertura = "ANTA_RIBALTA"
        elif all(x in (AperturaAnta.RIBALTA, AperturaAnta.FISSA) for x in aperture):
            apertura = "VASISTAS"
        else:
            apertura = "BATTENTE"
    altre = [x for x in scelte if x.opzione not in ("TIPOLOGIA", "APERTURA")]
    return [*altre, Scelta(opzione="TIPOLOGIA", valori=[tipologia]), Scelta(opzione="APERTURA", valori=[apertura])]


def _righe_prezzo(sessione: Session, listino, prodotto_id: uuid.UUID, giorno: date,
                  valori: list[uuid.UUID] | None = None) -> list[prezzi.RigaPrezzo]:
    return [
        prezzi.RigaPrezzo(
            valore_id=r.cfg_prz_cfg_val_id, tipo=r.cfg_prz_tipo, importo=r.cfg_prz_importo,
            larghezza_fino_mm=r.cfg_prz_larghezza_fino_mm, altezza_fino_mm=r.cfg_prz_altezza_fino_mm,
            minimo_mq=r.cfg_prz_minimo_mq, minimo_ml=r.cfg_prz_minimo_ml,
            larghezza_da_mm=r.cfg_prz_larghezza_da_mm,
            importo_consigliato=r.cfg_prz_importo_consigliato,
            formula_quantita=r.cfg_prz_formula_quantita, minimo_quantita=r.cfg_prz_minimo_quantita,
            fonte=r.cfg_prz_fonte_consigliato, tipo_fonte=r.cfg_prz_tipo_fonte_consigliato,
            fonte_breve=r.cfg_prz_fonte_breve_consigliato, ore_officina=r.cfg_prz_ore_officina_consigliato,
            ore_montaggio=r.cfg_prz_ore_montaggio_consigliato, composizione=r.cfg_prz_composizione_consigliato,
            costo_materiale=r.cfg_prz_costo_materiale_consigliato,
        )
        for r in repository.prezzi(sessione, listino.cfg_lis_id, prodotto_id, giorno, valori=valori)
    ]


class _Lavoro:
    """Catalogo di un prodotto e scelte già lette, per controllo, prezzo e salvataggio."""

    def __init__(self, sessione: Session, dati: DatiConfigurazione, giorno: date | None = None):
        p = repository.prodotto(sessione, dati.prodotto_id)
        if p is None or p.cfg_prd_stato != "attivo":
            raise NonTrovato("Prodotto non trovato")
        self.prodotto = p
        self.dati = dati
        opzioni = repository.opzioni_attive(sessione, p.cfg_prd_id)
        valori = repository.valori_attivi(sessione, [o.cfg_opz_id for o in opzioni])
        self.opzioni = {o.cfg_opz_codice: o for o in opzioni}
        categoria = self.codice_categoria = repository.codici_categorie(sessione).get(p.cfg_prd_cfg_cat_id)
        self.catalogo = {
            o.cfg_opz_codice: regole.OpzioneCatalogo(
                id=o.cfg_opz_id, codice=o.cfg_opz_codice, nome=o.cfg_opz_nome, tipo=o.cfg_opz_tipo,
                # Allegato AC: sui serramenti il profilo del materiale è sempre obbligatorio.
                obbligatoria=regole.opzione_obbligatoria(categoria, o.cfg_opz_codice, o.cfg_opz_obbligatoria),
                valori={v.cfg_val_codice: v.cfg_val_id for v in valori if v.cfg_val_cfg_opz_id == o.cfg_opz_id},
                nomi_valori={v.cfg_val_codice: v.cfg_val_nome for v in valori if v.cfg_val_cfg_opz_id == o.cfg_opz_id},
            )
            for o in opzioni
        }
        # Testo completo di ogni variante, per la descrizione degli articoli del listino Tomellini (Allegato P).
        codici_opzione = {o.cfg_opz_id: o.cfg_opz_codice for o in opzioni}
        self.testi_valori = {
            (codici_opzione[v.cfg_val_cfg_opz_id], v.cfg_val_codice): v.cfg_val_descrizione or v.cfg_val_nome for v in valori
        }
        # Fuori dai serramenti niente disegno della finestra né ante (Allegato S, S.1): le ante inviate si ignorano.
        # Porte (Allegato T): ante e aperture ammesse dal nome della voce.
        # Inferriate (Allegato U): fissa o apribile dal nome, 1 o 2 ante.
        self.tipo_disegno, forma = _tipo_disegno_prodotto(sessione, p)
        self.porta = forma if self.tipo_disegno == "porta" else None
        self.inferriata = forma if self.tipo_disegno == "inferriata" else None
        # Zanzariere (Allegato Y): tipo dal nome; le orizzontali a 1 o 2 ante con il lato del cassonetto.
        self.zanzariera = forma if self.tipo_disegno == "zanzariera" else None
        # Persiane da sole (Allegato AB): ante e tipo dal nome, un'"anta" fissa con il lato persiana.
        self.persiana = forma if self.tipo_disegno == "persiana" else None
        # Tapparelle (Allegato Z): telo dal nome, un'"anta" fissa con il lato del comando visto dall'interno.
        self.tapparella = forma if self.tipo_disegno == "tapparella" else None
        # Parapetti, recinzione e cancelli (Allegato X): scelte solo per inclinati e cancello carraio.
        self.parapetto = forma if self.tipo_disegno in ("parapetto", "cancello") else None
        # Portoni e serrande (Allegato AD): tipo dal nome; porta pedonale, verso, lato motore o ante nelle ante.
        self.portone = forma if self.tipo_disegno == "portone" else None
        self.con_disegno = self.tipo_disegno is not None
        if self.porta:
            self.ante, problemi_ante = _ante_porta(self.porta, dati), []
        elif self.inferriata:
            self.ante, problemi_ante = _ante_inferriata(self.inferriata, dati), []
        elif self.zanzariera:
            self.ante, problemi_ante = _ante_zanzariera(self.zanzariera, dati), []
        elif self.tapparella:
            self.ante, problemi_ante = _ante_tapparella(dati), []
        elif self.persiana:
            self.ante, problemi_ante = _ante_persiana(self.persiana, dati), []
        elif self.parapetto:
            self.ante, problemi_ante = _ante_parapetto(self.parapetto, dati), []
        elif self.portone:
            self.ante, problemi_ante = _ante_portone(self.portone, dati), []
        else:
            self.ante, problemi_ante = _ante_risolte(dati) if self.con_disegno else ([], [])
        scelte = _scelte_dalle_ante(_senza_archiviate(sessione, p.cfg_prd_id, dati.scelte), self.ante)
        # Gli articoli del listino Tomellini (Allegato P) non hanno TIPOLOGIA e APERTURA: le ante bastano.
        scelte = [x for x in scelte if x.opzione in self.catalogo or x.opzione not in ("TIPOLOGIA", "APERTURA")]
        if _tutto_fisso(self.ante, scelte):
            # Un fisso non ha parti apribili né complementi (Mattia, 14/12/2026): non si chiedono e non si pagano.
            scelte = [
                s.model_copy(update={"valori": [v for v in s.valori if v not in VALORI_SOLO_APRIBILI[s.opzione]]})
                if s.opzione in VALORI_SOLO_APRIBILI else s
                for s in scelte if s.opzione not in OPZIONI_SOLO_APRIBILI
            ]
            self.catalogo = {
                c: dataclasses.replace(o, obbligatoria=False) if c in OPZIONI_SOLO_APRIBILI else o
                for c, o in self.catalogo.items()
            }
        self.scelte, self.problemi_scelte = regole.leggi_scelte(self.catalogo, scelte)
        self.problemi_scelte = problemi_ante + self.problemi_scelte + self._sopraluce()
        # Allegato AA: dati di trasmittanza delle varianti (nodi del profilo, Ug del vetro).
        self.trasmittanza_valori = {
            (o.cfg_opz_codice, v.cfg_val_codice): (v.cfg_val_trasmittanza, v.cfg_val_ug)
            for o in opzioni for v in valori if v.cfg_val_cfg_opz_id == o.cfg_opz_id
        }
        self.valori_hex = {
            (o.cfg_opz_codice, v.cfg_val_codice): v.cfg_val_colore_hex
            for o in opzioni for v in valori if v.cfg_val_cfg_opz_id == o.cfg_opz_id
        }
        self.contesto = regole.Contesto(
            scelte=self.scelte,
            grandezze=regole.grandezze(
                dati.larghezza_mm, dati.altezza_mm, self.scelte, [a.larghezza_mm for a in self.ante] or None,
                [a.apertura.value for a in self.ante] if self.ante else None, dati.altezza_sopraluce_mm,
            ),
        )
        self.regole = [
            regole.RegolaCatalogo(
                codice=str(r.cfg_reg_id), condizione=r.cfg_reg_condizione,
                effetto=r.cfg_reg_effetto, gravita=r.cfg_reg_gravita, messaggio=r.cfg_reg_messaggio,
            )
            for r in repository.regole_attive(sessione, p.cfg_prd_id)
        ]
        self.giorno = giorno or _oggi()
        self.listino = repository.listino_in_vigore(sessione, p.cfg_prd_id, self.giorno)
        self._sessione = sessione

    def _sopraluce(self) -> list[regole.Problema]:
        h = self.dati.altezza_sopraluce_mm
        scelta = next((x for x in self.dati.scelte if x.opzione == "SOPRALUCE"), None)
        con_luce = bool(scelta and scelta.valori and scelta.valori[0] != "NESSUNO")
        if con_luce and h is None and self.dati.ante:
            return [regole.Problema(gravita=Gravita.BLOCCA, messaggio="Indica l'altezza del sopraluce o sottoluce")]
        if h is not None and h >= self.dati.altezza_mm:
            return [regole.Problema(
                gravita=Gravita.BLOCCA, messaggio="Il sopraluce deve essere più basso dell'altezza totale"
            )]
        return []

    # ---- disegno ----

    def disegno(self, lato_vista: str = "interno") -> str:
        if not self.con_disegno:
            return ""
        if self.portone:
            return disegno.svg_portone(self.dati.larghezza_mm, self.dati.altezza_mm, self.portone,
                                       _scelta_portone(self.portone, self.ante), lato_vista)
        if self.porta:
            return disegno.svg_porta(self.dati.larghezza_mm, self.dati.altezza_mm, self.porta,
                                     _ante_disegno(self.ante), None, lato_vista)
        if self.inferriata:
            return _disegna_inferriata(self.dati.larghezza_mm, self.dati.altezza_mm, self.inferriata, self.ante,
                                       lato_vista)
        colore_telo = self.valori_hex.get(("COLORE_TAPPARELLA", _scelta_unica(self.scelte.get("COLORE_TAPPARELLA"))))
        if self.tapparella:
            return disegno.svg_tapparella(
                self.dati.larghezza_mm, self.dati.altezza_mm, self.tapparella.passo_mm, colore_telo,
                tapparelle.motorizzata(self.nomi_scelti(tapparelle.GRUPPO_TAPPARELLE)),
                self.ante[0].lato.value if self.ante and self.ante[0].lato else None, lato_vista,
            )
        if self.zanzariera:
            return _disegna_zanzariera(self.dati.larghezza_mm, self.dati.altezza_mm, self.zanzariera, self.ante,
                                       lato_vista)
        if self.parapetto:
            return _disegna_parapetto(self.dati.larghezza_mm, self.dati.altezza_mm, self.parapetto, self.ante,
                                      lato_vista)
        if self.persiana:
            return _disegna_persiana(self.dati.larghezza_mm, self.dati.altezza_mm, self.persiana, self.ante,
                                     lato_vista)
        int_ = self.scelte.get("COLORE_INTERNO")
        est = self.scelte.get("COLORE_ESTERNO") or int_
        codice = int_ if lato_vista == "interno" else est
        colore = self.valori_hex.get(("COLORE_INTERNO" if lato_vista == "interno" else "COLORE_ESTERNO", codice))
        esterno = self.valori_hex.get(("COLORE_ESTERNO", est)) or self.valori_hex.get(("COLORE_INTERNO", est))
        cassonetto = self.valori_hex.get(("COLORE_CASSONETTO", _scelta_unica(self.scelte.get("COLORE_CASSONETTO"))))
        return _disegna(self.dati.larghezza_mm, self.dati.altezza_mm, self.ante, self.scelte, colore,
                        self.dati.altezza_sopraluce_mm, lato_vista, esterno, cassonetto,
                        _inferriata_sopra(self.inferriata_variante(), self.varianti_disegno().get(
                            inferriate.GRUPPO_INFERRIATE)), self._persiana_disegno(),
                        self._tapparella_disegno(colore_telo),
                        zanzariera=_zanzariera_sopra(self.zanzariera_variante(), self.varianti_disegno().get(
                            zanzariere.GRUPPO_ZANZARIERE)))

    def inferriata_variante(self) -> "inferriate.Inferriata | None":
        """Inferriata scelta come variante del serramento (Allegato U), dal nome del valore scelto."""
        if self.tipo_disegno != "finestra":
            return None
        codice = _scelta_unica(self.scelte.get(inferriate.GRUPPO_INFERRIATE))
        opzione = self.catalogo.get(inferriate.GRUPPO_INFERRIATE)
        if not codice or opzione is None:
            return None
        return inferriate.leggi_inferriata(opzione.nomi_valori.get(codice))

    def persiana_variante(self) -> "persiane.Persiana | None":
        """Persiana scelta come variante del serramento (Allegato W), dal nome del valore scelto."""
        if self.tipo_disegno != "finestra":
            return None
        codice = _scelta_unica(self.scelte.get(persiane.GRUPPO_PERSIANE))
        opzione = self.catalogo.get(persiane.GRUPPO_PERSIANE)
        if not codice or opzione is None:
            return None
        return persiane.leggi_persiana(opzione.nomi_valori.get(codice), len(self.ante) or 2)

    def zanzariera_variante(self) -> "zanzariere.Zanzariera | None":
        """Zanzariera scelta come variante del serramento (Allegato Y): la prima scelta, dal nome del valore."""
        if self.tipo_disegno != "finestra":
            return None
        opzione = self.catalogo.get(zanzariere.GRUPPO_ZANZARIERE)
        scelte = self.scelte.get(zanzariere.GRUPPO_ZANZARIERE)
        if opzione is None or not scelte:
            return None
        primo = scelte if isinstance(scelte, str) else next(
            (c for c in opzione.valori if c in _scelte_multiple(scelte)), None)
        return zanzariere.leggi_zanzariera(opzione.nomi_valori.get(primo)) if primo else None

    def _persiana_disegno(self):
        per = self.persiana_variante()
        if per is None:
            return None
        v = self.varianti_disegno().get(persiane.GRUPPO_PERSIANE)
        return per, v.lato.value if v and v.lato else None

    def nomi_scelti(self, codice: str) -> list[str]:
        """Nomi dei valori scelti per un'opzione, nell'ordine del catalogo."""
        scelta, opzione = self.scelte.get(codice), self.catalogo.get(codice)
        if scelta is None or opzione is None:
            return []
        codici = scelta if isinstance(scelta, set) else {scelta}
        return [nome for cod, nome in opzione.nomi_valori.items() if cod in codici]

    def tapparella_variante(self) -> "tapparelle.Tapparella | None":
        """Telo scelto nella variante Tapparelle del serramento (Allegato Z): il primo, se sono più di uno."""
        if self.tipo_disegno != "finestra":
            return None
        return next(iter(tapparelle.teli(self.nomi_scelti(tapparelle.GRUPPO_TAPPARELLE))), None)

    def _tapparella_disegno(self, colore_telo: str | None):
        telo = self.tapparella_variante()
        if telo is None:
            return None
        v = self.varianti_disegno().get(tapparelle.GRUPPO_TAPPARELLE)
        return (telo, tapparelle.motorizzata(self.nomi_scelti(tapparelle.GRUPPO_TAPPARELLE)),
                v.lato.value if v and v.lato else None, colore_telo)

    def varianti_disegno(self) -> dict[str, VarianteDisegno]:
        """Scelte di disegno delle varianti, completate con le proposte (Allegati U, U.3, W e Z)."""
        varianti: dict[str, VarianteDisegno] = {}
        inf = self.inferriata_variante()
        if inf is not None:
            v = self.dati.varianti_disegno.get(inferriate.GRUPPO_INFERRIATE) or VarianteDisegno()
            ante = (v.ante or inferriate.ante_proposte(self.dati.larghezza_mm)) if inf.apribile else 1
            lato = (v.lato or LatoCerniere.SINISTRA) if inf.apribile and ante == 1 else None
            varianti[inferriate.GRUPPO_INFERRIATE] = VarianteDisegno(ante=ante, lato=lato)
        per = self.persiana_variante()
        if per is not None and per.con_lato:
            v = self.dati.varianti_disegno.get(persiane.GRUPPO_PERSIANE) or VarianteDisegno()
            varianti[persiane.GRUPPO_PERSIANE] = VarianteDisegno(lato=v.lato or LatoCerniere.SINISTRA)
        zan = self.zanzariera_variante()
        if zan is not None and zan.con_ante:
            v = self.dati.varianti_disegno.get(zanzariere.GRUPPO_ZANZARIERE) or VarianteDisegno()
            ante = v.ante or zanzariere.ante_proposte(self.dati.larghezza_mm)
            lato = (v.lato or LatoCerniere.SINISTRA) if ante == 1 else None
            varianti[zanzariere.GRUPPO_ZANZARIERE] = VarianteDisegno(ante=ante, lato=lato)
        if self.tapparella_variante() is not None:
            v = self.dati.varianti_disegno.get(tapparelle.GRUPPO_TAPPARELLE) or VarianteDisegno()
            varianti[tapparelle.GRUPPO_TAPPARELLE] = VarianteDisegno(lato=v.lato or LatoCerniere.DESTRA)
        return varianti

    def _profilo_persiana(self) -> list[regole.Problema]:
        """Avviso, che non blocca, se il profilo è scritto per un altro tipo di persiana (Allegato AB, AB.7)."""
        if self.persiana:
            nome_persiana = self.prodotto.cfg_prd_nome
        elif self.persiana_variante() is not None:
            nome_persiana = self.nomi_scelti(persiane.GRUPPO_PERSIANE)[0]
        else:
            return []
        profili = [n for n in self.nomi_scelti(persiane.GRUPPO_PROFILO) if persiane.profilo_non_adatto(nome_persiana, n)]
        return [regole.Problema(
            gravita=Gravita.AVVISO, opzione=persiane.GRUPPO_PROFILO,
            messaggio=f"Profilo per persiane: \"{n}\" non corrisponde al tipo di persiana scelto",
        ) for n in profili]

    def _due_teli(self) -> list[regole.Problema]:
        """Avviso se nella variante Tapparelle del serramento ci sono due teli (Allegato Z, Z.3)."""
        if self.tipo_disegno != "finestra" or len(tapparelle.teli(self.nomi_scelti(tapparelle.GRUPPO_TAPPARELLE))) < 2:
            return []
        return [regole.Problema(
            gravita=Gravita.AVVISO, opzione=tapparelle.GRUPPO_TAPPARELLE,
            messaggio="Tapparelle: scelti due teli diversi, nel disegno compare solo il primo",
        )]

    # ---- controllo ----

    def _limiti_prodotto(self) -> list[regole.Problema]:
        p, d = self.prodotto, self.dati
        problemi = []
        for misura, valore, minimo, massimo in (
            ("Larghezza", d.larghezza_mm, p.cfg_prd_larghezza_min_mm, p.cfg_prd_larghezza_max_mm),
            ("Altezza", d.altezza_mm, p.cfg_prd_altezza_min_mm, p.cfg_prd_altezza_max_mm),
        ):
            if massimo is not None and valore > massimo:
                problemi.append(regole.Problema(
                    gravita=Gravita.FUORI_STANDARD,
                    messaggio=f"{misura} {valore} mm oltre il massimo di {massimo} mm del prodotto",
                ))
            if minimo is not None and valore < minimo:
                problemi.append(regole.Problema(
                    gravita=Gravita.FUORI_STANDARD,
                    messaggio=f"{misura} {valore} mm sotto il minimo di {minimo} mm del prodotto",
                ))
        return problemi

    def _peso_ante_listino(self) -> list[regole.Problema]:
        """Avviso sul peso di ogni anta per gli articoli del listino Tomellini (Allegato Q, Q.2)."""
        p, d = self.prodotto, self.dati
        if not p.cfg_prd_codice_esterno or not self.ante or self.tipo_disegno != "finestra":
            return []
        materiale = regole.materiale_listino(set(self.catalogo))
        if materiale is None:
            return []
        scelti = set()
        for codice, scelta in self.scelte.items():
            if self.catalogo[codice].tipo in (TipoOpzione.NUMERO, TipoOpzione.TESTO):
                continue
            scelti |= scelta if isinstance(scelta, set) else {scelta}
        vetro_mm = max((regole.spessore_vetro_mm(v) for v in self.scelte_vetro()), default=0)
        if not vetro_mm:
            return []
        nome = (p.cfg_prd_nome or "").lower()
        porta = ("porta" in nome and "finestra" not in nome) or "ingresso" in nome
        altezza = d.altezza_mm - (d.altezza_sopraluce_mm or 0)
        problemi = []
        for i, a in enumerate(self.ante, start=1):
            if a.apertura in APERTURE_FISSE:
                continue
            tipo = "scorrevole" if a.apertura in APERTURE_SCORREVOLI else "porta" if porta else "battente"
            limite = regole.limite_peso_anta(materiale, tipo, scelti)
            peso = regole.peso_anta_stimato(a.larghezza_mm, altezza, vetro_mm, materiale)
            if limite and peso > limite:
                problemi.append(regole.Problema(
                    gravita=Gravita.AVVISO, passo=PassoPercorso.MISURE,
                    messaggio=f"Anta {i}: peso stimato {peso} kg, oltre il limite di {limite} kg del profilo "
                              "(stima, da verificare con il fornitore)",
                ))
        return problemi

    def scelte_vetro(self) -> list[str]:
        """Nomi dei vetri scelti negli articoli del listino Tomellini."""
        scelta = self.scelte.get("TOM_VETRI")
        opzione = self.catalogo.get("TOM_VETRI")
        if scelta is None or opzione is None:
            return []
        codici = sorted(scelta) if isinstance(scelta, set) else [scelta]
        return [opzione.nomi_valori.get(c, c) for c in codici]

    def trasmittanza(self) -> "trasmittanza.Risultato | None":
        """Uw del serramento (Allegato AA). None se l'articolo non è un serramento con profilo."""
        if self.tipo_disegno != "finestra":
            return None
        scelti = []
        for codice, scelta in self.scelte.items():
            if self.catalogo[codice].tipo in (TipoOpzione.NUMERO, TipoOpzione.TESTO):
                continue
            for cod_val in (sorted(scelta) if isinstance(scelta, set) else [scelta]):
                scelti.append((codice, cod_val))
        profili = [k for k in scelti if k[0] in GRUPPI_PROFILI]
        if not profili and not any(c in GRUPPI_PROFILI for c in self.catalogo):
            return None
        nodi = next((self.trasmittanza_valori[k][0] for k in profili
                     if k in self.trasmittanza_valori and self.trasmittanza_valori[k][0]), None)
        vetri = [(self.trasmittanza_valori[k][1], self.catalogo[k[0]].nomi_valori.get(k[1], ""))
                 for k in scelti if k[0] == "TOM_VETRI" and k in self.trasmittanza_valori
                 and self.trasmittanza_valori[k][1] is not None]
        # Con più vetri si prende il peggiore (Ug più alta).
        ug, nome_vetro = max(vetri, key=lambda x: x[0]) if vetri else (None, "")
        d = self.dati
        sopraluce = next((x.valori for x in d.scelte if x.opzione == "SOPRALUCE"), [])
        celle = trasmittanza.celle_serramento(
            [(a.larghezza_mm or 0, a.apertura in APERTURE_FISSE, len(a.traversi_mm)) for a in self.ante],
            d.larghezza_mm, d.altezza_mm, d.altezza_sopraluce_mm, sopraluce_sotto="SOTTOLUCE_FISSO" in sopraluce,
        )
        return trasmittanza.calcola_uw(celle, nodi, ug, trasmittanza.vetro_triplo(nome_vetro))

    def validazione(self) -> EsitoValidazione:
        problemi = list(self.problemi_scelte)
        problemi += self._limiti_prodotto()
        problemi += self._peso_ante_listino()
        problemi += self._due_teli()
        problemi += self._profilo_persiana()
        if not any(p.gravita == Gravita.BLOCCA for p in self.problemi_scelte):
            problemi += regole.applica_regole(self.regole, self.contesto)
        # Il limite di altezza del prodotto e una regola sulla stessa misura danno lo stesso avviso: uno basta.
        regole_per_codice = {r.codice: r for r in self.regole}
        for p in problemi:
            if p.passo is None:
                p.passo = self._passo_problema(p, regole_per_codice)
        visti, unici = set(), []
        for p in problemi:
            chiave = (p.gravita, p.messaggio)
            if chiave not in visti:
                visti.add(chiave)
                unici.append(p)
        esito, bloccante = regole.esito(unici)
        return EsitoValidazione(problemi=unici, esito=esito, bloccante=bloccante)

    def _passo_problema(self, p: regole.Problema, regole_per_codice: dict) -> PassoPercorso:
        """Passaggio dove si corregge il problema: quello dell'opzione interessata, altrimenti le misure."""
        codici = [p.opzione] if p.opzione else []
        if p.regola in regole_per_codice:
            r = regole_per_codice[p.regola]
            codici += regole.opzioni_da_correggere(r.condizione, r.effetto)
        for codice in codici:
            o = self.opzioni.get(codice)
            if o is not None:
                return _passo(o) or PassoPercorso.MISURE
        return PassoPercorso.MISURE

    # ---- prezzo ----

    def valori_scelti(self) -> dict[uuid.UUID, prezzi.ValoreScelto]:
        scelti = {}
        for codice, scelta in self.scelte.items():
            opzione = self.catalogo[codice]
            if opzione.tipo in (TipoOpzione.NUMERO, TipoOpzione.TESTO):
                continue
            for cod_val in (scelta if isinstance(scelta, set) else {scelta}):
                if cod_val in opzione.valori:
                    scelti[opzione.valori[cod_val]] = prezzi.ValoreScelto(
                        opzione_codice=codice, opzione_nome=opzione.nome, valore_nome=opzione.nomi_valori[cod_val],
                        valore_codice=cod_val,
                    )
        return scelti

    def prezzo(self) -> tuple[DettaglioPrezzo, dict]:
        righe = []
        if self.listino is not None:
            righe = _righe_prezzo(self._sessione, self.listino, self.prodotto.cfg_prd_id, self.giorno)
        return prezzi.calcola(
            righe,
            self.valori_scelti(),
            self.dati.larghezza_mm,
            self.dati.altezza_mm,
            int(self.contesto.grandezze["numero_ante"]),
            self.dati.quantita,
            listino_id=self.listino.cfg_lis_id if self.listino else None,
            listino_codice=self.listino.cfg_lis_codice if self.listino else None,
            serramento=self.serramento(),
            ore_cantiere_medie=self.ore_cantiere_medie(),
        )

    def serramento(self) -> consigliato.Serramento | None:
        """Tipo di serramento per il prezzo consigliato (Allegato P.17). None per gli altri articoli."""
        if self.codice_categoria not in GRUPPI_SERRAMENTI:
            return None
        return consigliato.leggi_serramento(
            self.prodotto.cfg_prd_nome, [a.apertura.value for a in self.ante], [a.value for a in APERTURE_FISSE],
            [a.value for a in APERTURE_SCORREVOLI], self.dati.altezza_mm,
        )

    def ore_cantiere_medie(self) -> Decimal:
        """Ore di lavoro in cantiere per un pezzo: per i serramenti la media del foglio (Allegato P.17)."""
        varianti = [(s.opzione_codice, s.valore_codice, s.valore_nome) for s in self.valori_scelti().values()]
        famiglie = _famiglie_cantiere(self.codice_categoria, self.prodotto.cfg_prd_nome, varianti)
        larghezza = Decimal(self.dati.larghezza_mm) / 1000
        return sum((
            consigliato.ORE_MEDIE_SERRAMENTO if f is consigliato.SERRAMENTI
            else f.operatori * f.ore * (larghezza if f.al_metro else 1) for f in famiglie
        ), Decimal(0))

    # ---- descrizione ----

    def righe_scelte(self) -> list[tuple[regole.OpzioneCatalogo, str | None, str]]:
        """(opzione, codice valore o None, testo mostrato) nell'ordine del catalogo."""
        righe = []
        for codice in self.opzioni:
            scelta = self.scelte.get(codice)
            opzione = self.catalogo[codice]
            if scelta is None or scelta == set() or scelta == "":
                continue
            if isinstance(scelta, set):
                for cod_val in sorted(scelta, key=lambda c: list(opzione.valori).index(c)):
                    righe.append((opzione, cod_val, opzione.nomi_valori[cod_val]))
            elif opzione.tipo in (TipoOpzione.NUMERO, TipoOpzione.TESTO):
                testo = f"{scelta}".replace(".", ",") if opzione.tipo == TipoOpzione.NUMERO else str(scelta)
                righe.append((opzione, None, testo))
            else:
                righe.append((opzione, scelta, opzione.nomi_valori[scelta]))
        return righe

    def descrizione(self) -> str:
        p, d = self.prodotto, self.dati
        if p.cfg_prd_codice_esterno:
            # Articolo del listino Tomellini: come nel programma preventivi, il testo dell'articolo e poi
            # il testo completo di ogni variante scelta, una per riga (Allegato P).
            righe = [p.cfg_prd_descrizione or p.cfg_prd_nome, f"Misure mm {d.larghezza_mm} x {d.altezza_mm}"]
            if self.porta:
                righe.append(_descrizione_ante_porta(self.ante))  # verso della porta (Allegato T, T.4)
            if self.inferriata and self.inferriata.apribile:
                righe.append(_descrizione_inferriata(len(self.ante), self.ante[0].lato if len(self.ante) == 1 else None))
            if self.parapetto:
                righe.append(_descrizione_parapetto(self.parapetto, self.ante))
            if self.portone:
                righe.append(_descrizione_portone(self.portone, self.ante))
            variante = self.varianti_disegno().get(inferriate.GRUPPO_INFERRIATE)
            if variante and self.inferriata_variante().apribile:
                righe.append("Inferriata: " + _descrizione_inferriata(variante.ante, variante.lato).removeprefix("Ante: "))
            if self.zanzariera and self.zanzariera.con_ante:
                righe.append("Apertura: " + _descrizione_zanzariera(
                    len(self.ante), self.ante[0].lato if len(self.ante) == 1 else None))
            variante = self.varianti_disegno().get(zanzariere.GRUPPO_ZANZARIERE)
            if variante:
                righe.append("Zanzariera: " + _descrizione_zanzariera(variante.ante, variante.lato))
            riga_persiana = _descrizione_persiana(self.persiana_variante(),
                                                  self.varianti_disegno().get(persiane.GRUPPO_PERSIANE))
            if self.persiana and self.ante:
                riga_persiana = _descrizione_persiana(self.persiana, VarianteDisegno(lato=self.ante[0].lato))
            if riga_persiana:
                righe.append(riga_persiana)
            if self.tapparella and self.ante and self.ante[0].lato:
                righe.append(_descrizione_comando(self.ante[0].lato))
            variante_tap = self.varianti_disegno().get(tapparelle.GRUPPO_TAPPARELLE)
            if variante_tap and variante_tap.lato:
                righe.append("Tapparella: " + _descrizione_comando(variante_tap.lato).lower())
            for opzione, cod, testo in self.righe_scelte():
                if opzione.codice in prezzi.OPZIONI_TRASPORTO_SMALTIMENTO:
                    continue  # voci a sé nel preventivo, non nel testo dell'articolo (Allegato P.12)
                righe.append(self.testi_valori.get((opzione.codice, cod), testo) if cod else f"{opzione.nome}: {testo}")
            return "\n".join(r for r in righe if r)
        parti: dict[str, list[str]] = {}
        for opzione, cod, testo in self.righe_scelte():
            if opzione.codice in prezzi.OPZIONI_COMPLEMENTI and cod in ("NESSUNA", "NESSUNO"):
                continue  # un complemento non scelto non va nella descrizione del preventivo
            parti.setdefault(opzione.nome, []).append(testo)
        dettagli = " · ".join(f"{nome}: {', '.join(valori)}" for nome, valori in parti.items())
        misure = f"Misure: L {d.larghezza_mm:,} × H {d.altezza_mm:,} mm".replace(",", ".")
        if d.altezza_sopraluce_mm:
            misure += f", sopraluce/sottoluce H {d.altezza_sopraluce_mm:,} mm".replace(",", ".")
        ante = ""
        if self.ante:
            ante = "Ante (vista interna, da sinistra): " + " · ".join(
                f"{i}) {a.larghezza_mm:,} mm {NOMI_APERTURE[a.apertura]}".replace(",", ".")
                + ((f", si apre verso {a.lato.value}" if a.apertura in APERTURE_SCORREVOLI
                    else f", cerniere a {a.lato.value}") if a.lato else "")
                + (", maniglione antipanico" if a.antipanico else "")
                + (f", {len(a.traversi_mm)} travers{'o' if len(a.traversi_mm) == 1 else 'i'}" if a.traversi_mm else "")
                + (f", inglesine {max(a.inglesine_righe, 1)}×{max(a.inglesine_colonne, 1)}"
                   if a.inglesine_righe or a.inglesine_colonne else "")
                for i, a in enumerate(self.ante, start=1)
            )
        testo = p.cfg_prd_descrizione or p.cfg_prd_nome
        return "\n".join(x for x in (testo, dettagli, ante, misure) if x)


def valida_configurazione(sessione: Session, dati: DatiConfigurazione) -> EsitoValidazione:
    """Controlla scelte e regole del prodotto. Restituisce errori (bloccano) e avvisi."""
    return _Lavoro(sessione, dati).validazione()


def calcola_prezzo(sessione: Session, dati: DatiConfigurazione, data: date | None = None) -> DettaglioPrezzo:
    """Prezzo di listino con il dettaglio delle voci, dal listino in vigore nel giorno indicato (oggi se vuoto)."""
    return _Lavoro(sessione, dati, data).prezzo()[0]


def anteprima(sessione: Session, dati: DatiConfigurazione) -> AnteprimaConfigurazione:
    """Controllo, prezzo e descrizione insieme, per la schermata che si aggiorna a ogni scelta."""
    lavoro = _Lavoro(sessione, dati)
    uw = lavoro.trasmittanza()
    return AnteprimaConfigurazione(
        validazione=lavoro.validazione(), prezzo=lavoro.prezzo()[0], descrizione=lavoro.descrizione(),
        disegno_interno=lavoro.disegno("interno"), disegno_esterno=lavoro.disegno("esterno"),
        uw=uw.uw if uw else None, uw_nota=uw.nota if uw else None,
    )


def _ante_disegno(ante: list[Anta]) -> list[disegno.AntaDisegno]:
    return [
        disegno.AntaDisegno(
            a.larghezza_mm or 0, a.apertura.value, a.lato.value if a.lato else None, a.traversi_mm,
            a.inglesine_righe, a.inglesine_colonne, a.antipanico, a.semifissa,
        )
        for a in ante
    ]


# Aperture ammesse per ogni tipo di porta (Allegato T, T.3); la prima è quella proposta.
APERTURE_PORTA = {
    porte.BATTENTE: (AperturaAnta.BATTENTE, AperturaAnta.BATTENTE_ESTERNA),
    porte.SCOMPARSA: (AperturaAnta.SCORREVOLE,),
    porte.RIDOSSO: (AperturaAnta.SCORREVOLE,),
    porte.LIBRO: (AperturaAnta.LIBRO,),
    porte.SOFFIETTO: (AperturaAnta.LIBRO,),
    porte.ROTOTRASLANTE: (AperturaAnta.ROTOTRASLANTE,),
}


def _ante_porta(porta: "porte.Porta", dati: DatiConfigurazione) -> list[Anta]:
    """Ante della porta: numero e tipo dal nome della voce; dalle ante inviate si tengono verso e lato.

    Con 2 ante la prima ha le cerniere (o scorre) a sinistra e la seconda a destra; una sola è semifissa
    (proposta: la seconda). Traversi, inglesine e antipanico non valgono per le porte.
    """
    ammesse = APERTURE_PORTA[porta.tipo]
    inviate = list(dati.ante or [])
    base, resto = divmod(dati.larghezza_mm, porta.ante)
    ante = []
    for i in range(porta.ante):
        a = inviate[i] if i < len(inviate) else None
        apertura = a.apertura if a and a.apertura in ammesse else ammesse[0]
        if porta.ante == 2:
            lato = LatoCerniere.SINISTRA if i == 0 else LatoCerniere.DESTRA
        else:
            lato = (a.lato if a and a.lato else None) or LatoCerniere.SINISTRA
        ante.append(Anta(larghezza_mm=base + (1 if i < resto else 0), apertura=apertura, lato=lato,
                         semifissa=bool(a and a.semifissa)))
    if porta.ante == 2 and porta.tipo == porte.BATTENTE and sum(a.semifissa for a in ante) != 1:
        ante = [a.model_copy(update={"semifissa": i == 1}) for i, a in enumerate(ante)]
    if porta.ante == 2 and porta.tipo != porte.BATTENTE:
        ante = [a.model_copy(update={"semifissa": False}) for a in ante]
    return ante


def _ante_inferriata(inf: "inferriate.Inferriata", dati: DatiConfigurazione) -> list[Anta]:
    """Ante dell'inferriata da sola (Allegato U): una fissa, oppure 1 o 2 ante (proposta dalla larghezza);
    con 1 anta il lato delle cerniere visto dall'esterno."""
    if not inf.apribile:
        return [Anta(larghezza_mm=dati.larghezza_mm, apertura=AperturaAnta.FISSA)]
    n = len(dati.ante) if len(dati.ante) in (1, 2) else inferriate.ante_proposte(dati.larghezza_mm)
    if n == 1:
        lato = (dati.ante[0].lato if dati.ante else None) or LatoCerniere.SINISTRA
        return [Anta(larghezza_mm=dati.larghezza_mm, apertura=AperturaAnta.BATTENTE, lato=lato)]
    base, resto = divmod(dati.larghezza_mm, 2)
    return [Anta(larghezza_mm=base + resto, apertura=AperturaAnta.BATTENTE, lato=LatoCerniere.SINISTRA),
            Anta(larghezza_mm=base, apertura=AperturaAnta.BATTENTE, lato=LatoCerniere.DESTRA)]


def _ante_tapparella(dati: DatiConfigurazione) -> list[Anta]:
    """Tapparella da sola (Allegato Z): una sola "anta" fissa con il lato del comando visto dall'interno."""
    lato = (dati.ante[0].lato if dati.ante else None) or LatoCerniere.DESTRA
    return [Anta(larghezza_mm=dati.larghezza_mm, apertura=AperturaAnta.FISSA, lato=lato)]


def _descrizione_comando(lato) -> str:
    return f"Comando a {getattr(lato, 'value', lato)} (vista interna)"


def _descrizione_inferriata(ante: int, lato) -> str:
    if ante == 2:
        return "Ante: 2 ante apribili"
    return "Ante: 1 anta apribile" + (f", cerniere a {getattr(lato, 'value', lato)} (vista esterna)" if lato else "")


def _disegna_inferriata(larghezza_mm, altezza_mm, inf: "inferriate.Inferriata", ante: list[Anta], lato_vista):
    lato = ante[0].lato.value if len(ante) == 1 and ante[0].lato else None
    return disegno.svg_inferriata(larghezza_mm, altezza_mm, inf.apribile, inf.snodo, len(ante) or 1, lato,
                                  lato_vista)


def _ante_zanzariera(zan: "zanzariere.Zanzariera", dati: DatiConfigurazione) -> list[Anta]:
    """Ante della zanzariera da sola (Allegato Y): verticali e fissa una sola parte; orizzontali 1 o 2 ante
    (proposta dalla larghezza), con 1 anta il lato del cassonetto visto dall'esterno."""
    if not zan.con_ante:
        return [Anta(larghezza_mm=dati.larghezza_mm, apertura=AperturaAnta.FISSA)]
    n = len(dati.ante) if len(dati.ante) in (1, 2) else zanzariere.ante_proposte(dati.larghezza_mm)
    if n == 1:
        lato = (dati.ante[0].lato if dati.ante else None) or LatoCerniere.SINISTRA
        return [Anta(larghezza_mm=dati.larghezza_mm, apertura=AperturaAnta.SCORREVOLE, lato=lato)]
    base, resto = divmod(dati.larghezza_mm, 2)
    return [Anta(larghezza_mm=base + resto, apertura=AperturaAnta.SCORREVOLE, lato=LatoCerniere.SINISTRA),
            Anta(larghezza_mm=base, apertura=AperturaAnta.SCORREVOLE, lato=LatoCerniere.DESTRA)]


def _descrizione_zanzariera(ante: int | None, lato) -> str:
    if ante == 2:
        return "2 ante, chiusura al centro"
    return "1 anta" + (f", cassonetto a {getattr(lato, 'value', lato)} (vista esterna)" if lato else "")


def _disegna_zanzariera(larghezza_mm, altezza_mm, zan: "zanzariere.Zanzariera", ante: list[Anta], lato_vista):
    lato = ante[0].lato.value if len(ante) == 1 and ante[0].lato else None
    n = len(ante) if zan.con_ante and len(ante) in (1, 2) else 1
    return disegno.svg_zanzariera(larghezza_mm, altezza_mm, zan.tipo, zan.motorizzata, n, lato, lato_vista)


def _zanzariera_sopra(zan, variante: VarianteDisegno | None):
    """Parametro `zanzariera` di _disegna: (zanzariera, ante, lato del cassonetto visto dall'esterno)."""
    if zan is None:
        return None
    if not zan.con_ante:
        return zan, 1, None
    v = variante or VarianteDisegno()
    return zan, v.ante or 1, v.lato.value if v.lato else None


def _ante_parapetto(par: "parapetti.Parapetto", dati: DatiConfigurazione) -> list[Anta]:
    """Scelte dei parapetti (Allegato X, X.5) nelle ante: inclinato = una voce con il lato verso cui sale;
    cancello pedonale = 2 ante battenti; carraio = 2 ante battenti oppure 1 scorrevole con il verso di apertura.
    Gli altri parapetti e la recinzione non hanno ante."""
    inviata = dati.ante[0] if dati.ante else None
    if par.inclinato:
        lato = (inviata.lato if inviata else None) or LatoCerniere.DESTRA
        return [Anta(larghezza_mm=dati.larghezza_mm, apertura=AperturaAnta.FISSA, lato=lato)]
    if not par.cancello:
        return []
    if par.tipo == parapetti.CANCELLO_CARRAIO and inviata and inviata.apertura == AperturaAnta.SCORREVOLE:
        return [Anta(larghezza_mm=dati.larghezza_mm, apertura=AperturaAnta.SCORREVOLE,
                     lato=inviata.lato or LatoCerniere.DESTRA)]
    base, resto = divmod(dati.larghezza_mm, 2)
    return [Anta(larghezza_mm=base + resto, apertura=AperturaAnta.BATTENTE, lato=LatoCerniere.SINISTRA),
            Anta(larghezza_mm=base, apertura=AperturaAnta.BATTENTE, lato=LatoCerniere.DESTRA)]


def _ante_portone(portone: "portoni.Portone", dati: DatiConfigurazione) -> list[Anta]:
    """Scelte dei portoni (Allegato AD, AD.3 e AD.8) nelle ante, con i lati visti dall'esterno:
    sezionale con porta = una voce fissa con il lato della porta pedonale (vuoto = al centro);
    scorrevole = una voce scorrevole con il verso; porta rapida = una voce fissa con il lato del motore;
    battente = 1 o 2 ante a tirare (verso l'interno) o a spingere, con 2 ante la principale a destra.
    Gli altri portoni e le serrande non hanno scelte."""
    inviate = list(dati.ante or [])
    prima = inviate[0] if inviate else None
    scelta = portone.scelta
    if scelta == "porta_pedonale":
        lato = (prima.lato if prima else LatoCerniere(portoni.PORTA_PEDONALE_PROPOSTA))
        return [Anta(larghezza_mm=dati.larghezza_mm, apertura=AperturaAnta.FISSA, lato=lato)]
    if scelta == "verso":
        lato = (prima.lato if prima else None) or LatoCerniere(portoni.VERSO_SCORREVOLE_PROPOSTO)
        return [Anta(larghezza_mm=dati.larghezza_mm, apertura=AperturaAnta.SCORREVOLE, lato=lato)]
    if scelta == "lato_motore":
        lato = (prima.lato if prima else None) or LatoCerniere(portoni.LATO_MOTORE_PROPOSTO)
        return [Anta(larghezza_mm=dati.larghezza_mm, apertura=AperturaAnta.FISSA, lato=lato)]
    if scelta == "battente":
        apertura = AperturaAnta.BATTENTE_ESTERNA if prima and prima.apertura == AperturaAnta.BATTENTE_ESTERNA \
            else AperturaAnta.BATTENTE
        if portone.ante == 2:
            base, resto = divmod(dati.larghezza_mm, 2)
            return [Anta(larghezza_mm=base + resto, apertura=apertura, lato=LatoCerniere.SINISTRA, semifissa=True),
                    Anta(larghezza_mm=base, apertura=apertura, lato=LatoCerniere.DESTRA)]
        lato = (prima.lato if prima else None) or LatoCerniere(portoni.CERNIERE_PROPOSTE)
        return [Anta(larghezza_mm=dati.larghezza_mm, apertura=apertura, lato=lato)]
    return []


def _scelta_portone(portone: "portoni.Portone", ante: list[Anta]) -> dict:
    """Parametro `scelta` di disegno.svg_portone dalle ante."""
    if not ante:
        return {}
    lato = ante[0].lato.value if ante[0].lato else None
    if portone.scelta == "porta_pedonale":
        return {"porta_pedonale": lato or "centro"}
    if portone.scelta == "verso":
        return {"verso": lato}
    if portone.scelta == "lato_motore":
        return {"lato_motore": lato}
    if portone.scelta == "battente":
        verso = "esterno" if ante[0].apertura == AperturaAnta.BATTENTE_ESTERNA else "interno"
        return {"cerniere": lato, "verso_apertura": verso}
    return {}


def _descrizione_portone(portone: "portoni.Portone", ante: list[Anta]) -> str:
    s = _scelta_portone(portone, ante)
    if portone.scelta == "porta_pedonale":
        pos = s["porta_pedonale"]
        return "Porta pedonale " + ("al centro" if pos == "centro" else f"a {pos}") + " (vista esterna)"
    if portone.scelta == "verso":
        return f"Apertura: scorre verso {s['verso']} (vista esterna)"
    if portone.scelta == "lato_motore":
        return f"Motore a {s['lato_motore']} (vista esterna)"
    if portone.scelta == "battente":
        verso = "si apre verso l'interno" if s["verso_apertura"] == "interno" else "si apre verso l'esterno"
        if portone.ante == 2:
            return f"Apertura: 2 ante, {verso}, anta principale a destra (vista esterna)"
        return f"Apertura: {verso}, cerniere a {s['cerniere']} (vista esterna)"
    return ""


def _descrizione_parapetto(par: "parapetti.Parapetto", ante: list[Anta]) -> str:
    if par.inclinato and ante:
        return f"Sale verso {ante[0].lato.value}"
    if par.tipo == parapetti.CANCELLO_CARRAIO and ante:
        if ante[0].apertura == AperturaAnta.SCORREVOLE:
            return f"Apertura: scorrevole verso {ante[0].lato.value}"
        return "Apertura: 2 ante battenti"
    return ""


def _disegna_parapetto(larghezza_mm, altezza_mm, par: "parapetti.Parapetto", ante: list[Anta], lato_vista):
    if par.cancello:
        scorrevole = bool(ante) and ante[0].apertura == AperturaAnta.SCORREVOLE
        lato = ante[0].lato.value if scorrevole and ante[0].lato else None
        return disegno.svg_cancello(larghezza_mm, altezza_mm, scorrevole, lato, lato_vista)
    sale = ante[0].lato.value if par.inclinato and ante and ante[0].lato else None
    return disegno.svg_parapetto(larghezza_mm, altezza_mm, par, sale)


def _inferriata_sopra(inf, variante: VarianteDisegno | None):
    """Parametro `inferriata` di disegno.svg per l'inferriata scelta come variante del serramento."""
    if inf is None or variante is None:
        return None
    return (inf.apribile, inf.snodo, variante.ante or 1, variante.lato.value if variante.lato else None)


def _ante_persiana(per: "persiane.Persiana", dati: DatiConfigurazione) -> list[Anta]:
    """Persiana da sola (Allegato AB): una sola "anta" fissa; con ante diverse sui due lati porta il lato
    dove stanno quelle in più, visto dall'esterno (proposto sinistra)."""
    lato = None
    if per.con_lato:
        lato = next((a.lato for a in dati.ante if a.lato), None) or LatoCerniere.SINISTRA
    return [Anta(larghezza_mm=dati.larghezza_mm, apertura=AperturaAnta.FISSA, lato=lato)]


def _disegna_persiana(larghezza_mm, altezza_mm, per: "persiane.Persiana", ante: list[Anta], lato_vista):
    lato = next((a.lato.value for a in ante if a.lato), None) if per.con_lato else None
    sx, dx = persiane.pannelli(per, lato, lato_vista)
    return disegno.svg_persiana(larghezza_mm, altezza_mm, sx, dx, per.tipo, per.libro, lato_vista)


def _descrizione_persiana(per: "persiane.Persiana | None", variante: VarianteDisegno | None) -> str:
    """"Persiana: 2 ante a sinistra, 1 a destra (viste dall'esterno)" solo se le ante sono diverse per lato."""
    if per is None or not per.con_lato:
        return ""
    sx, dx = persiane.pannelli(per, variante.lato.value if variante and variante.lato else None, "esterno")

    def ante(n: int) -> str:
        return "1 anta" if n == 1 else f"{n} ante"

    parti = [f"{ante(n)} a {lato}" for n, lato in ((sx, "sinistra"), (dx, "destra")) if n]
    return "Persiana: " + ", ".join(parti) + " (viste dall'esterno)"


def _descrizione_ante_porta(ante: list[Anta]) -> str:
    """"Apertura: a tirare, cerniere a sinistra" (vista dal lato da cui si tira, Allegato T)."""
    parti = []
    for i, a in enumerate(ante, start=1):
        if a.apertura in (AperturaAnta.BATTENTE, AperturaAnta.BATTENTE_ESTERNA):
            testo = ("a spingere" if a.apertura == AperturaAnta.BATTENTE_ESTERNA else "a tirare") + (
                f", cerniere a {a.lato.value}" if a.lato else "")
            if len(ante) > 1:
                testo += ", semifissa" if a.semifissa else ", principale"
        else:
            testo = f"{NOMI_APERTURE[a.apertura]}, si apre verso {a.lato.value}" if a.lato else NOMI_APERTURE[a.apertura]
        parti.append(f"{i}) {testo}" if len(ante) > 1 else testo)
    return "Apertura: " + " · ".join(parti)


def _disegna(
    larghezza_mm, altezza_mm, ante: list[Anta], scelte: dict, colore, altezza_sopraluce_mm, lato_vista,
    colore_esterno=None, colore_cassonetto=None, inferriata=None, persiana=None, tapparella=None, zanzariera=None,
):
    """persiana: (persiane.Persiana, lato principale visto dall'esterno) della variante Persiane (Allegato W).
    tapparella: (tapparelle.Tapparella, motorizzata, lato del comando visto dall'interno, colore del telo) della
    variante Tapparelle (Allegato Z).
    zanzariera: (zanzariere.Zanzariera, ante, lato del cassonetto visto dall'esterno) della variante Zanzariere
    (Allegato Y)."""
    if ante:
        elenco = _ante_disegno(ante)
    else:
        # Configurazioni senza ante (salvate prima della revisione 1): ante uguali dalla tipologia.
        n = regole.numero_ante(scelte.get("TIPOLOGIA"))
        apertura = {"NESSUNA": "fissa", "VASISTAS": "ribalta", "ANTA_RIBALTA": "anta_ribalta"}.get(
            scelte.get("APERTURA"), "battente"
        )
        elenco = [
            disegno.AntaDisegno(larghezza_mm // n, apertura, "sinistra" if i < n / 2 else "destra") for i in range(n)
        ]
    sopraluce = SOPRALUCE_DISEGNO.get(scelte.get("SOPRALUCE") or "")
    altezza_luce = altezza_sopraluce_mm or (400 if sopraluce else None)
    freccia = regole.freccia_arco(larghezza_mm, scelte)
    trapezio = None
    if scelte.get("FORMA") == "TRAPEZIO" and scelte.get("ALTEZZA_MINORE") is not None:
        try:
            trapezio = (str(scelte.get("LATO_ALTO") or "SINISTRA").lower(), float(scelte["ALTEZZA_MINORE"]))
        except ValueError:
            trapezio = None
    complementi = disegno.Complementi(
        tapparella=_scelta_unica(scelte.get("TAPPARELLA")) not in (None, "NESSUNA"),
        zanzariera={"NEOSCENICA_VERTICALE": "verticale", "NEOSCENICA_ORIZZONTALE": "orizzontale"}.get(
            _scelta_unica(scelte.get("ZANZARIERA")) or ""),
        scuro=_scelta_unica(scelte.get("SCURO")) not in (None, "NESSUNO"),
        colore_cassonetto=colore_cassonetto,
        scuro_ante=_scelta_unica(scelte.get("ANTE_SCURO")),
        scuro_tipo=_scelta_unica(scelte.get("TIPO_SCURO")),
        veneziana="VENEZIANA_25" in _scelte_multiple(scelte.get("ACCESSORI")),
        monoblocco=_scelta_unica(scelte.get("CASSONETTO")) == "MONOBLOCCO",
    )
    if zanzariera is not None:
        zan, ante_zan, lato_zan = zanzariera
        if lato_vista == "interno" and lato_zan:
            lato_zan = "destra" if lato_zan == "sinistra" else "sinistra"
        complementi.zanzariera = zan.tipo
        complementi.zanzariera_ante = ante_zan
        complementi.zanzariera_lato = lato_zan
        complementi.zanzariera_motorizzata = zan.motorizzata
    if persiana is not None:
        per, lato_per = persiana
        if not (per.interna and lato_vista == "esterno"):  # la monegina interna non si vede da fuori
            complementi.scuro = True
            complementi.scuro_tipo = per.tipo
            complementi.scuro_pannelli = persiane.pannelli(per, lato_per, lato_vista)
    if tapparella is not None:
        telo, motore, lato_cmd, colore_telo = tapparella
        lato_cmd = lato_cmd or tapparelle.LATO_COMANDO_PROPOSTO
        if lato_vista == "esterno":
            lato_cmd = "sinistra" if lato_cmd == "destra" else "destra"
        complementi.tapparella = True
        complementi.tapparella_passo = telo.passo_mm
        complementi.tapparella_motore = motore
        complementi.tapparella_cinghia = not motore and lato_vista == "interno"
        complementi.tapparella_lato = lato_cmd
        if lato_vista == "esterno":
            complementi.tapparella_telo = colore_telo or tapparelle.COLORE_TELO_PROPOSTO
    return disegno.svg(larghezza_mm, altezza_mm, elenco, colore, sopraluce, altezza_luce, lato_vista,
                       float(freccia) if freccia else None, trapezio, complementi, colore_esterno, inferriata)


def _scelte_multiple(valore) -> set[str]:
    if valore is None:
        return set()
    if isinstance(valore, str):
        return {valore}
    return {str(v) for v in valore}


def _scelta_unica(valore):
    if isinstance(valore, (set, list, tuple)):
        return next(iter(valore), None)
    return valore


# =====================================================================
# Configurazioni
# =====================================================================


def _configurazione_o_errore(sessione: Session, cfg_cnf_id: uuid.UUID, blocca: bool = False) -> Configurazione:
    c = repository.configurazione(sessione, cfg_cnf_id, blocca=blocca)
    if c is None:
        raise NonTrovato("Configurazione non trovata")
    return c


def _info(sessione: Session, c: Configurazione) -> ConfigurazionePrezzata:
    p = repository.prodotto(sessione, c.cfg_cnf_cfg_prd_id)
    righe = repository.righe_configurazione(sessione, c.cfg_cnf_id)
    opzioni = {o.cfg_opz_id: o for o in repository.opzioni_per_id(sessione, {r.cfg_cri_cfg_opz_id for r in righe})}
    valori = {v.cfg_val_id: v for v in repository.valori_per_id(
        sessione, {r.cfg_cri_cfg_val_id for r in righe if r.cfg_cri_cfg_val_id}
    )}
    return ConfigurazionePrezzata(
        id=c.cfg_cnf_id,
        codice=c.cfg_cnf_codice,
        versione=c.cfg_cnf_versione,
        precedente_id=c.cfg_cnf_precedente_cfg_cnf_id,
        prodotto_id=c.cfg_cnf_cfg_prd_id,
        prodotto_codice=p.cfg_prd_codice,
        prodotto_nome=p.cfg_prd_nome,
        listino_id=c.cfg_cnf_cfg_lis_id,
        descrizione=c.cfg_cnf_descrizione,
        unita_misura=c.cfg_cnf_unita_misura,
        quantita=c.cfg_cnf_quantita,
        larghezza_mm=c.cfg_cnf_larghezza_mm,
        altezza_mm=c.cfg_cnf_altezza_mm,
        # Ante solo per i serramenti (Allegato S, S.1): quelle salvate prima su altri articoli restano nel DB.
        ante=[Anta(**a) for a in (c.cfg_cnf_ante or [])] if _tipo_disegno_prodotto(sessione, p)[0] else [],
        varianti_disegno={k: VarianteDisegno(**v) for k, v in (c.cfg_cnf_varianti_disegno or {}).items()},
        altezza_sopraluce_mm=c.cfg_cnf_altezza_sopraluce_mm,
        prezzo_unitario_listino=c.cfg_cnf_prezzo_unitario_listino,
        prezzo_totale_listino=c.cfg_cnf_prezzo_totale_listino,
        opzioni=[
            OpzioneScelta(
                opzione_id=r.cfg_cri_cfg_opz_id, valore_id=r.cfg_cri_cfg_val_id, opzione=r.cfg_cri_opzione_nome,
                valore=r.cfg_cri_valore_nome, prezzo=r.cfg_cri_prezzo,
                opzione_codice=opzioni[r.cfg_cri_cfg_opz_id].cfg_opz_codice if r.cfg_cri_cfg_opz_id in opzioni else None,
                valore_codice=valori[r.cfg_cri_cfg_val_id].cfg_val_codice if r.cfg_cri_cfg_val_id in valori else None,
                passo=_passo(opzioni.get(r.cfg_cri_cfg_opz_id)),
            )
            for r in righe
        ],
        esito_tecnico=EsitoTecnico(c.cfg_cnf_esito_tecnico),
        alert=list(c.cfg_cnf_alert or []),
        prezzo_consigliato=c.cfg_cnf_prezzo_consigliato,
        validata_da=c.cfg_cnf_validata_da_cor_ute_id,
        validata_il=c.cfg_cnf_validata_il,
        nota_validazione=c.cfg_cnf_nota_validazione,
        documento_id=c.cfg_cnf_cor_doc_id,
        stato=StatoConfigurazione(c.cfg_cnf_stato),
        in_uso_dal=c.cfg_cnf_in_uso_dal,
        creato_il=c.cfg_cnf_creato_il,
        modificato_il=c.cfg_cnf_modificato_il,
        nascondi_pdf=bool(p.cfg_prd_nascondi_pdf),
        importo_compreso=bool(p.cfg_prd_importo_compreso),
        uw=c.cfg_cnf_uw,
    )


def _passo(o) -> PassoPercorso | None:
    if o is None:
        return None
    try:
        return PassoPercorso(o.cfg_opz_passo) if o.cfg_opz_passo else PassoPercorso.VETRI_ACCESSORI
    except ValueError:
        return PassoPercorso.VETRI_ACCESSORI


def disegno_configurazione(sessione: Session, cfg_cnf_id: uuid.UUID, lato: str = "interno") -> str | None:
    """Disegno SVG della configurazione salvata (Allegato C, C.6): lo stesso del gestionale, per il PDF."""
    c = repository.configurazione(sessione, cfg_cnf_id)
    if c is None:
        return None
    righe = repository.righe_configurazione(sessione, c.cfg_cnf_id)
    opzioni = {o.cfg_opz_id: o for o in repository.opzioni_per_id(sessione, {r.cfg_cri_cfg_opz_id for r in righe})}
    valori = {v.cfg_val_id: v for v in repository.valori_per_id(
        sessione, {r.cfg_cri_cfg_val_id for r in righe if r.cfg_cri_cfg_val_id}
    )}
    scelte, colori, nomi, tutti_nomi = {}, {}, {}, {}
    for r in righe:
        o, v = opzioni.get(r.cfg_cri_cfg_opz_id), valori.get(r.cfg_cri_cfg_val_id)
        if o and v:
            nomi[o.cfg_opz_codice] = v.cfg_val_nome
            tutti_nomi.setdefault(o.cfg_opz_codice, []).append(v.cfg_val_nome)
            gia = scelte.get(o.cfg_opz_codice)
            if gia is None:
                scelte[o.cfg_opz_codice] = v.cfg_val_codice
            else:  # scelta multipla (es. accessori): si tengono tutti i valori
                scelte[o.cfg_opz_codice] = _scelte_multiple(gia) | {v.cfg_val_codice}
            colori[o.cfg_opz_codice] = v.cfg_val_colore_hex
        elif o and r.cfg_cri_valore_libero:
            scelte[o.cfg_opz_codice] = r.cfg_cri_valore_libero
    p = repository.prodotto(sessione, c.cfg_cnf_cfg_prd_id)
    tipo, forma = _tipo_disegno_prodotto(sessione, p) if p is not None else ("finestra", None)
    if tipo is None:
        return ""  # articolo senza disegno (Allegato S, S.1)
    if tipo == "portone":
        ante_por = [Anta(**a) for a in (c.cfg_cnf_ante or [])]
        return disegno.svg_portone(c.cfg_cnf_larghezza_mm, c.cfg_cnf_altezza_mm, forma,
                                   _scelta_portone(forma, ante_por), lato)
    if tipo == "porta":
        ante_porta = [Anta(**a) for a in (c.cfg_cnf_ante or [])]
        return disegno.svg_porta(c.cfg_cnf_larghezza_mm, c.cfg_cnf_altezza_mm, forma, _ante_disegno(ante_porta),
                                 None, lato)
    if tipo == "inferriata":
        ante_inf = [Anta(**a) for a in (c.cfg_cnf_ante or [])]
        return _disegna_inferriata(c.cfg_cnf_larghezza_mm, c.cfg_cnf_altezza_mm, forma, ante_inf, lato)
    if tipo == "zanzariera":
        ante_zan = [Anta(**a) for a in (c.cfg_cnf_ante or [])]
        return _disegna_zanzariera(c.cfg_cnf_larghezza_mm, c.cfg_cnf_altezza_mm, forma, ante_zan, lato)
    nomi_tap = tutti_nomi.get(tapparelle.GRUPPO_TAPPARELLE, [])
    if tipo == "tapparella":
        lato_cmd = next((a.get("lato") for a in (c.cfg_cnf_ante or []) if a.get("lato")), None)
        return disegno.svg_tapparella(c.cfg_cnf_larghezza_mm, c.cfg_cnf_altezza_mm, forma.passo_mm,
                                      colori.get("COLORE_TAPPARELLA"), tapparelle.motorizzata(nomi_tap), lato_cmd,
                                      lato)
    if tipo == "persiana":
        ante_per = [Anta(**a) for a in (c.cfg_cnf_ante or [])]
        return _disegna_persiana(c.cfg_cnf_larghezza_mm, c.cfg_cnf_altezza_mm, forma, ante_per, lato)
    if tipo in ("parapetto", "cancello"):
        ante_par = [Anta(**a) for a in (c.cfg_cnf_ante or [])]
        return _disegna_parapetto(c.cfg_cnf_larghezza_mm, c.cfg_cnf_altezza_mm, forma, ante_par, lato)
    variante = (c.cfg_cnf_varianti_disegno or {}).get(inferriate.GRUPPO_INFERRIATE)
    inf = inferriate.leggi_inferriata(nomi.get(inferriate.GRUPPO_INFERRIATE)) if variante else None
    esterno = colori.get("COLORE_ESTERNO") or colori.get("COLORE_INTERNO")
    colore = colori.get("COLORE_INTERNO") if lato == "interno" else esterno
    ante = [Anta(**a) for a in (c.cfg_cnf_ante or [])]
    # Persiana (Allegato W): si disegna anche nelle configurazioni salvate prima, con il lato proposto.
    per = persiane.leggi_persiana(nomi.get(persiane.GRUPPO_PERSIANE), len(ante) or 2)
    lato_per = ((c.cfg_cnf_varianti_disegno or {}).get(persiane.GRUPPO_PERSIANE) or {}).get("lato")
    # Zanzariera (Allegato Y): si disegna anche nelle configurazioni salvate prima, con le scelte proposte.
    zan = zanzariere.leggi_zanzariera(nomi.get(zanzariere.GRUPPO_ZANZARIERE))
    var_zan = (c.cfg_cnf_varianti_disegno or {}).get(zanzariere.GRUPPO_ZANZARIERE)
    var_zan = VarianteDisegno(**var_zan) if var_zan else None
    return _disegna(c.cfg_cnf_larghezza_mm, c.cfg_cnf_altezza_mm, ante, scelte, colore,
                    c.cfg_cnf_altezza_sopraluce_mm, lato, esterno, colori.get("COLORE_CASSONETTO"),
                    _inferriata_sopra(inf, VarianteDisegno(**variante) if variante else None),
                    (per, lato_per) if per else None, _tapparella_salvata(c, nomi_tap, colori.get("COLORE_TAPPARELLA")),
                    zanzariera=_zanzariera_sopra(zan, var_zan))


def _tapparella_salvata(c, nomi_tap: list[str], colore_telo: str | None):
    """Variante Tapparelle di una configurazione salvata (Allegato Z); anche di quelle salvate prima."""
    telo = next(iter(tapparelle.teli(nomi_tap)), None)
    if telo is None:
        return None
    lato_cmd = ((c.cfg_cnf_varianti_disegno or {}).get(tapparelle.GRUPPO_TAPPARELLE) or {}).get("lato")
    return telo, tapparelle.motorizzata(nomi_tap), lato_cmd, colore_telo


def get_configurazione(sessione: Session, cfg_cnf_id: uuid.UUID) -> ConfigurazionePrezzata | None:
    """Snapshot prezzato da copiare nella riga del preventivo (specifica 03, §4.6)."""
    c = repository.configurazione(sessione, cfg_cnf_id)
    return _info(sessione, c) if c else None


def fonti_consigliate(sessione: Session, cfg_cnf_id: uuid.UUID) -> list[FonteConsigliata]:
    """Prezzi consigliati di oggi delle voci di una configurazione, con fonte e composizione (Allegato P.13).

    Solo lettura, per un'unità, per la stampa "Interno" di Preventivi. Lista vuota se il prezzo non si può calcolare.
    """
    c = repository.configurazione(sessione, cfg_cnf_id)
    if c is None:
        return []
    try:
        dettaglio = _Lavoro(sessione, _dati_salvati(sessione, c)).prezzo()[0]
    except ErroreConfiguratore:  # es. articolo archiviato
        return []
    return [
        FonteConsigliata(
            **v.model_dump(include=set(FonteConsigliata.model_fields) - {"importo_consigliato"}),
            importo_consigliato=v.importo_consigliato if v.stima else None,
        )
        for v in dettaglio.voci
    ]


def _famiglie_cantiere(
    categoria: str | None, nome: str | None, varianti: list[tuple[str | None, str | None, str | None]],
) -> list[consigliato.Famiglia]:
    """Che cosa si monta per un pezzo: l'articolo e le varianti con un montaggio loro, una volta per famiglia.
    varianti: (codice opzione, codice valore, nome). "Solo fornitura" non ha ore di cantiere."""
    if any(opzione == prezzi.OPZIONE_SERVIZI and valore == "SOLO_FORNITURA" for opzione, valore, _nome in varianti):
        return []
    articolo = consigliato.famiglia_articolo(categoria, nome)
    if articolo is None and ha_disegno_finestra(categoria):
        articolo = consigliato.SERRAMENTI
    famiglie = [articolo, *(consigliato.famiglia_variante(*v) for v in varianti)]
    return [f for f in consigliato.FAMIGLIE if f in famiglie]


def ore_cantiere(sessione: Session, righe: list[tuple[uuid.UUID, Decimal]]) -> MontaggioCantiere:
    """Ore di montaggio in cantiere, trasporto compreso, di più configurazioni insieme (Allegato P.17).

    righe: (cfg_cnf_id, quantità) di tutto il preventivo. I serramenti si sommano prima di contare le coppie. Una voce per
    famiglia; vuoto se non c'è niente da montare. Le configurazioni che non esistono si saltano.
    """
    codici = repository.codici_categorie(sessione)
    pezzi: dict[consigliato.Famiglia, Decimal] = {}
    for cfg_cnf_id, quantita in righe:
        c = repository.configurazione(sessione, cfg_cnf_id)
        if c is None:
            continue
        p = repository.prodotto(sessione, c.cfg_cnf_cfg_prd_id)
        scelte = _info(sessione, c).opzioni
        for f in _famiglie_cantiere(codici.get(p.cfg_prd_cfg_cat_id), p.cfg_prd_nome,
                                    [(o.opzione_codice, o.valore_codice, o.valore) for o in scelte]):
            misura = Decimal(c.cfg_cnf_larghezza_mm) / 1000 if f.al_metro else Decimal(1)
            pezzi[f] = pezzi.get(f, Decimal(0)) + Decimal(quantita) * misura
    voci = []
    for f in consigliato.FAMIGLIE:
        if pezzi.get(f):
            ore = consigliato.ore_per_operatore(f, pezzi[f])
            voci.append(VoceMontaggio(
                gruppo=f.codice, nome=f.nome, pezzi=pezzi[f], operatori=f.operatori, ore=ore, ore_lavoro=f.operatori * ore,
                stimata=f.stimata,
            ))
    return MontaggioCantiere(voci=voci, ore_totali=sum((v.ore_lavoro for v in voci), Decimal(0)))


def quantita_fatturate(sessione: Session, cfg_cnf_id: uuid.UUID) -> QuantitaFatturate | None:
    """Metri quadri o lineari fatturati per un pezzo, per la stampa e le righe di Preventivi (Allegato P.16).

    None se l'articolo non si vende al mq o al ml. Senza un listino in vigore valgono le misure, senza minimo.
    """
    c = repository.configurazione(sessione, cfg_cnf_id)
    if c is None or c.cfg_cnf_unita_misura not in ("mq", "ml"):
        return None
    larghezza, altezza, oggi = c.cfg_cnf_larghezza_mm, c.cfg_cnf_altezza_mm, _oggi()
    # Dalle scelte salvate e non da _Lavoro, che legge tutto il catalogo: serve a ogni apertura del preventivo.
    scelti = {
        o.valore_id: prezzi.ValoreScelto(o.opzione_codice or "", o.opzione, o.valore, o.valore_codice)
        for o in _info(sessione, c).opzioni if o.valore_id
    }
    voci, superficie = [], Decimal(larghezza * altezza) / 1_000_000
    listino = repository.listino_in_vigore(sessione, c.cfg_cnf_cfg_prd_id, oggi)
    if listino is not None:
        dettaglio = prezzi.calcola(
            _righe_prezzo(sessione, listino, c.cfg_cnf_cfg_prd_id, oggi, list(scelti)), scelti, larghezza, altezza,
            max(len(c.cfg_cnf_ante or []), 1), c.cfg_cnf_quantita, listino_id=listino.cfg_lis_id,
        )[0]
        voci, superficie = dettaglio.voci, dettaglio.superficie_fatturata_mq
    unita = c.cfg_cnf_unita_misura
    base = next((v.quantita for v in voci if v.opzione_codice is None and v.unita == unita), None)
    if base is None:
        base = superficie if unita == "mq" else Decimal(larghezza) / 1000
    return QuantitaFatturate(
        unita=unita, quantita=base,
        voci=[QuantitaVoce(**v.model_dump(include=set(QuantitaVoce.model_fields))) for v in voci],
    )


def cerca_configurazioni(sessione: Session, filtri: FiltriConfigurazioni) -> list[ConfigurazionePrezzata]:
    trovate = repository.cerca_configurazioni(
        sessione, filtri.testo, filtri.prodotto_id, filtri.stato.value if filtri.stato else None,
        filtri.limite, filtri.salta,
    )
    return [_info(sessione, c) for c in trovate]


def _nuovo_codice(sessione: Session) -> str:
    # Un solo salvataggio alla volta assegna il numero (blocco valido fino al commit).
    sessione.execute(text("SELECT pg_advisory_xact_lock(hashtext('configuratore.codice'))"))
    prefisso = f"CFG-{_oggi().year}-"
    return f"{prefisso}{repository.ultimo_numero(sessione, prefisso) + 1:06d}"


def _scrivi(sessione: Session, c: Configurazione, lavoro: _Lavoro, utente_id: uuid.UUID | None) -> None:
    """Scrive su `c` (in bozza) misure, scelte, prezzo e controllo delle regole."""
    validazione = lavoro.validazione()
    if validazione.bloccante:
        errori = [p.messaggio for p in validazione.problemi if p.gravita == Gravita.BLOCCA]
        raise ErroreConfiguratore("Configurazione non valida: " + "; ".join(errori))
    dettaglio, per_valore = lavoro.prezzo()
    d = lavoro.dati
    c.cfg_cnf_cfg_prd_id = lavoro.prodotto.cfg_prd_id
    c.cfg_cnf_cfg_lis_id = lavoro.listino.cfg_lis_id if lavoro.listino else None
    c.cfg_cnf_quantita = d.quantita
    c.cfg_cnf_larghezza_mm = d.larghezza_mm
    c.cfg_cnf_altezza_mm = d.altezza_mm
    c.cfg_cnf_ante = [a.model_dump(mode="json") for a in lavoro.ante] or None
    c.cfg_cnf_altezza_sopraluce_mm = d.altezza_sopraluce_mm
    c.cfg_cnf_varianti_disegno = {k: v.model_dump(mode="json") for k, v in lavoro.varianti_disegno().items()} or None
    c.cfg_cnf_descrizione = lavoro.descrizione()
    c.cfg_cnf_unita_misura = lavoro.prodotto.cfg_prd_unita_misura
    c.cfg_cnf_prezzo_unitario_listino = dettaglio.prezzo_unitario
    c.cfg_cnf_prezzo_totale_listino = dettaglio.prezzo_totale
    uw = lavoro.trasmittanza()
    c.cfg_cnf_uw = uw.uw if uw else None
    # Esito delle regole; l'agente tecnico lo completa con registra_esito_tecnico.
    c.cfg_cnf_esito_tecnico = validazione.esito.value
    c.cfg_cnf_alert = [p.model_dump(mode="json") for p in validazione.problemi]
    # Dopo una modifica la validazione dell'Ufficio va rifatta e i calcoli dell'agente non valgono più.
    c.cfg_cnf_validata_da_cor_ute_id = None
    c.cfg_cnf_validata_il = None
    c.cfg_cnf_nota_validazione = None
    c.cfg_cnf_costo_materia_prima = None
    c.cfg_cnf_ore_officina = None
    c.cfg_cnf_ore_cantiere = None
    c.cfg_cnf_costo_industriale = None
    c.cfg_cnf_prezzo_consigliato = None
    c.cfg_cnf_aia_ese_id = None
    c.cfg_cnf_modificato_da = utente_id
    sessione.flush()

    repository.togli_righe_bozza(sessione, c.cfg_cnf_id)
    repository.togli_distinta_bozza(sessione, c.cfg_cnf_id)
    for opzione, cod_val, testo in lavoro.righe_scelte():
        val_id = opzione.valori.get(cod_val) if cod_val else None
        sessione.add(RigaConfigurazione(
            cfg_cri_id=uuid.uuid4(),
            cfg_cri_cfg_cnf_id=c.cfg_cnf_id,
            cfg_cri_cfg_opz_id=opzione.id,
            cfg_cri_cfg_val_id=val_id,
            cfg_cri_valore_libero=None if val_id else testo,
            cfg_cri_opzione_nome=opzione.nome,
            cfg_cri_valore_nome=testo,
            cfg_cri_prezzo=per_valore.get(val_id, Decimal(0)) if val_id else Decimal(0),
            cfg_cri_creato_da=utente_id,
            cfg_cri_modificato_da=utente_id,
        ))
    sessione.flush()


def _solo_bozza(c: Configurazione) -> None:
    if c.cfg_cnf_stato != StatoConfigurazione.BOZZA.value:
        raise ConfigurazioneBloccata(
            "La configurazione è già usata in un preventivo: per cambiarla crea una nuova versione"
        )


def salva_configurazione(
    sessione: Session,
    dati: DatiConfigurazione,
    cfg_cnf_id: uuid.UUID | None = None,
    utente_id: uuid.UUID | None = None,
) -> ConfigurazionePrezzata:
    """Crea una configurazione in bozza o aggiorna una bozza. Le regole che bloccano impediscono il salvataggio.

    Pubblica configuratore.configurazione_salvata: l'agente tecnico fa il controllo a ogni salvataggio.
    """
    lavoro = _Lavoro(sessione, dati)
    if cfg_cnf_id is None:
        c = Configurazione(
            cfg_cnf_id=uuid.uuid4(),
            cfg_cnf_codice=_nuovo_codice(sessione),
            cfg_cnf_versione=1,
            cfg_cnf_stato=StatoConfigurazione.BOZZA.value,
            cfg_cnf_creato_da=utente_id,
        )
        _scrivi_nuova = True
        prima = None
    else:
        c = _configurazione_o_errore(sessione, cfg_cnf_id, blocca=True)
        _solo_bozza(c)
        _scrivi_nuova = False
        prima = _riga(c)
    if _scrivi_nuova:
        # I campi obbligatori si scrivono prima di aggiungere la riga.
        c.cfg_cnf_alert = []
        c.cfg_cnf_esito_tecnico = EsitoTecnico.DA_CONTROLLARE.value
        c.cfg_cnf_quantita = dati.quantita
        c.cfg_cnf_larghezza_mm = dati.larghezza_mm
        c.cfg_cnf_altezza_mm = dati.altezza_mm
        c.cfg_cnf_cfg_prd_id = dati.prodotto_id
        c.cfg_cnf_descrizione = ""
        c.cfg_cnf_unita_misura = lavoro.prodotto.cfg_prd_unita_misura
        sessione.add(c)
        sessione.flush()
    _scrivi(sessione, c, lavoro, utente_id)
    _audit(
        sessione, "configurazioni", c.cfg_cnf_id, AzioneAudit.CREA if prima is None else AzioneAudit.MODIFICA,
        prima, _riga(c), utente_id,
    )
    eventi.pubblica(sessione, events.CONFIGURAZIONE_SALVATA, {
        "cfg_cnf_id": str(c.cfg_cnf_id), "codice": c.cfg_cnf_codice, "versione": c.cfg_cnf_versione,
        "prodotto_id": str(c.cfg_cnf_cfg_prd_id),
    })
    return _info(sessione, c)


def nuova_versione(sessione: Session, cfg_cnf_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> ConfigurazionePrezzata:
    """Copia la configurazione in una nuova bozza con lo stesso codice e versione +1.

    La vecchia resta com'è; diventa `sostituita` quando Preventivi usa la nuova (segna_in_uso).
    I prezzi si ricalcolano con il listino in vigore oggi.
    """
    return _copia(sessione, _configurazione_o_errore(sessione, cfg_cnf_id), utente_id, nuova_versione=True)


def duplica_configurazione(
    sessione: Session, cfg_cnf_id: uuid.UUID, utente_id: uuid.UUID | None = None
) -> ConfigurazionePrezzata:
    """Copia indipendente per "Duplica prodotto" di Preventivi (specifica 03, §6, 07/12/2026).

    Nuova bozza con un nuovo codice e versione 1: stesse scelte, misure, ante, sopraluce e quantità, prezzi
    ricalcolati sul listino in vigore. Funziona anche da una configurazione in uso o sostituita; l'originale non
    cambia. Le regole ripartono da zero: un fuori standard va validato di nuovo dall'Ufficio.
    """
    return _copia(sessione, _configurazione_o_errore(sessione, cfg_cnf_id), utente_id, nuova_versione=False)


def _dati_salvati(sessione: Session, c: Configurazione) -> DatiConfigurazione:
    """Scelte e misure di una configurazione salvata, senza le opzioni e le varianti archiviate nel frattempo."""
    scelte: dict[str, Scelta] = {}
    opzioni = {o.cfg_opz_id: o for o in repository.opzioni_attive(sessione, c.cfg_cnf_cfg_prd_id)}
    valori = {v.cfg_val_id: v for v in repository.valori_attivi(sessione, list(opzioni))}
    for r in repository.righe_configurazione(sessione, c.cfg_cnf_id):
        opzione = opzioni.get(r.cfg_cri_cfg_opz_id)
        if opzione is None:
            continue  # opzione archiviata: non si ripropone
        scelta = scelte.setdefault(opzione.cfg_opz_codice, Scelta(opzione=opzione.cfg_opz_codice))
        if r.cfg_cri_cfg_val_id:
            if r.cfg_cri_cfg_val_id in valori:
                scelta.valori.append(valori[r.cfg_cri_cfg_val_id].cfg_val_codice)
        else:
            scelta.testo = r.cfg_cri_valore_libero
    return DatiConfigurazione(
        prodotto_id=c.cfg_cnf_cfg_prd_id, quantita=c.cfg_cnf_quantita,
        larghezza_mm=c.cfg_cnf_larghezza_mm, altezza_mm=c.cfg_cnf_altezza_mm, scelte=list(scelte.values()),
        ante=[Anta(**a) for a in (c.cfg_cnf_ante or [])],
        altezza_sopraluce_mm=c.cfg_cnf_altezza_sopraluce_mm,
        varianti_disegno={k: VarianteDisegno(**v) for k, v in (c.cfg_cnf_varianti_disegno or {}).items()},
    )


def _copia(
    sessione: Session, vecchia: Configurazione, utente_id: uuid.UUID | None, nuova_versione: bool
) -> ConfigurazionePrezzata:
    lavoro = _Lavoro(sessione, _dati_salvati(sessione, vecchia))
    nuova = Configurazione(
        cfg_cnf_id=uuid.uuid4(),
        cfg_cnf_codice=vecchia.cfg_cnf_codice if nuova_versione else _nuovo_codice(sessione),
        cfg_cnf_versione=repository.ultima_versione(sessione, vecchia.cfg_cnf_codice) + 1 if nuova_versione else 1,
        cfg_cnf_precedente_cfg_cnf_id=vecchia.cfg_cnf_id if nuova_versione else None,
        cfg_cnf_cfg_prd_id=vecchia.cfg_cnf_cfg_prd_id,
        cfg_cnf_quantita=vecchia.cfg_cnf_quantita,
        cfg_cnf_larghezza_mm=vecchia.cfg_cnf_larghezza_mm,
        cfg_cnf_altezza_mm=vecchia.cfg_cnf_altezza_mm,
        cfg_cnf_descrizione="",
        cfg_cnf_unita_misura=vecchia.cfg_cnf_unita_misura,
        cfg_cnf_esito_tecnico=EsitoTecnico.DA_CONTROLLARE.value,
        cfg_cnf_alert=[],
        cfg_cnf_cor_doc_id=vecchia.cfg_cnf_cor_doc_id,
        cfg_cnf_stato=StatoConfigurazione.BOZZA.value,
        cfg_cnf_creato_da=utente_id,
    )
    sessione.add(nuova)
    sessione.flush()
    _scrivi(sessione, nuova, lavoro, utente_id)
    _audit(sessione, "configurazioni", nuova.cfg_cnf_id, AzioneAudit.CREA, None, _riga(nuova), utente_id)
    eventi.pubblica(sessione, events.CONFIGURAZIONE_SALVATA, {
        "cfg_cnf_id": str(nuova.cfg_cnf_id), "codice": nuova.cfg_cnf_codice, "versione": nuova.cfg_cnf_versione,
        "prodotto_id": str(nuova.cfg_cnf_cfg_prd_id),
    })
    return _info(sessione, nuova)


def segna_in_uso(sessione: Session, cfg_cnf_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> ConfigurazionePrezzata:
    """Da chiamare da Preventivi all'invio del preventivo: da qui la configurazione non si modifica più.

    Rifiuta una configurazione fuori standard non ancora validata dall'Ufficio. Ripetere la chiamata non fa nulla.
    Se la configurazione è una nuova versione, la precedente in uso diventa `sostituita`.
    """
    c = _configurazione_o_errore(sessione, cfg_cnf_id, blocca=True)
    if c.cfg_cnf_stato == StatoConfigurazione.IN_USO.value:
        return _info(sessione, c)
    _solo_bozza(c)
    if c.cfg_cnf_esito_tecnico == EsitoTecnico.FUORI_STANDARD.value:
        raise ErroreConfiguratore("Configurazione fuori standard: serve prima la validazione dell'Ufficio")
    prima = _riga(c)
    c.cfg_cnf_stato = StatoConfigurazione.IN_USO.value
    c.cfg_cnf_in_uso_dal = _adesso()
    c.cfg_cnf_modificato_da = utente_id
    sessione.flush()
    _audit(sessione, "configurazioni", c.cfg_cnf_id, AzioneAudit.MODIFICA, prima, _riga(c), utente_id)
    if c.cfg_cnf_precedente_cfg_cnf_id:
        vecchia = repository.configurazione(sessione, c.cfg_cnf_precedente_cfg_cnf_id, blocca=True)
        if vecchia is not None and vecchia.cfg_cnf_stato == StatoConfigurazione.IN_USO.value:
            prima_vecchia = _riga(vecchia)
            vecchia.cfg_cnf_stato = StatoConfigurazione.SOSTITUITA.value
            vecchia.cfg_cnf_modificato_da = utente_id
            sessione.flush()
            _audit(sessione, "configurazioni", vecchia.cfg_cnf_id, AzioneAudit.MODIFICA, prima_vecchia, _riga(vecchia), utente_id)
    return _info(sessione, c)


def valida_fuori_standard(
    sessione: Session, cfg_cnf_id: uuid.UUID, nota: str, utente_id: uuid.UUID
) -> ConfigurazionePrezzata:
    """Validazione di un fuori standard da parte di Ufficio o Amministratore (il ruolo lo controlla l'API)."""
    c = _configurazione_o_errore(sessione, cfg_cnf_id, blocca=True)
    _solo_bozza(c)
    if c.cfg_cnf_esito_tecnico != EsitoTecnico.FUORI_STANDARD.value:
        raise ErroreConfiguratore("Si valida solo una configurazione con esito fuori standard")
    if not (nota or "").strip():
        raise ErroreConfiguratore("Serve una nota per la validazione")
    prima = _riga(c)
    c.cfg_cnf_esito_tecnico = EsitoTecnico.VALIDATA_UFFICIO.value
    c.cfg_cnf_validata_da_cor_ute_id = utente_id
    c.cfg_cnf_validata_il = _adesso()
    c.cfg_cnf_nota_validazione = nota.strip()
    c.cfg_cnf_modificato_da = utente_id
    sessione.flush()
    _audit(sessione, "configurazioni", c.cfg_cnf_id, AzioneAudit.MODIFICA, prima, _riga(c), utente_id)
    eventi.pubblica(sessione, events.ESITO_TECNICO_REGISTRATO, {
        "cfg_cnf_id": str(c.cfg_cnf_id), "esito": c.cfg_cnf_esito_tecnico,
    })
    return _info(sessione, c)


# =====================================================================
# Distinta e agente tecnico
# =====================================================================


def calcola_distinta(sessione: Session, cfg_cnf_id: uuid.UUID) -> list[RigaDistintaInfo]:
    """Righe di materiale della distinta del prodotto, valorizzate con il prezziario di oggi.

    Vuota se il prodotto non ha distinta (l'agente tecnico allora stima). Non salva nulla.
    """
    c = _configurazione_o_errore(sessione, cfg_cnf_id)
    righe_scelte = repository.righe_configurazione(sessione, c.cfg_cnf_id)
    opzioni = {o.cfg_opz_id: o.cfg_opz_codice for o in repository.opzioni_attive(sessione, c.cfg_cnf_cfg_prd_id)}
    valori = {v.cfg_val_id: v.cfg_val_codice for v in repository.valori_attivi(sessione, list(opzioni))}
    scelte: dict = {}
    for r in righe_scelte:
        codice = opzioni.get(r.cfg_cri_cfg_opz_id)
        if codice is None:
            continue
        if r.cfg_cri_cfg_val_id in valori:
            esistente = scelte.get(codice)
            nuovo = valori[r.cfg_cri_cfg_val_id]
            scelte[codice] = (esistente | {nuovo}) if isinstance(esistente, set) else (
                {esistente, nuovo} if esistente else nuovo
            )
        elif r.cfg_cri_valore_libero:
            scelte[codice] = r.cfg_cri_valore_libero
    ante = c.cfg_cnf_ante or []
    g = regole.grandezze(
        c.cfg_cnf_larghezza_mm, c.cfg_cnf_altezza_mm, scelte, [a["larghezza_mm"] for a in ante] or None,
        [a["apertura"] for a in ante] if ante else None, c.cfg_cnf_altezza_sopraluce_mm,
    )
    variabili = {
        "larghezza_m": g["larghezza_mm"] / 1000,
        "altezza_m": g["altezza_mm"] / 1000,
        "larghezza_anta_m": g["larghezza_anta_mm"] / 1000,
        "superficie_mq": g["superficie_mq"],
        "numero_ante": g["numero_ante"],
    }
    contesto = regole.Contesto(scelte=scelte, grandezze=g)
    oggi = _oggi()
    risultato = []
    for riga in repository.distinta_prodotto(sessione, c.cfg_cnf_cfg_prd_id):
        condizione = riga.cfg_dst_condizione or {}
        if condizione and not all(regole._confronta(contesto.valore(k), v) for k, v in condizione.items()):
            continue
        materiale = repository.materiale(sessione, riga.cfg_dst_cfg_mat_id)
        quantita = regole.valuta_formula(riga.cfg_dst_formula_quantita, variabili).quantize(Decimal("0.001"))
        prezzo = repository.prezzo_materiale(sessione, materiale.cfg_mat_id, oggi)
        unitario = prezzo.cfg_pma_prezzo_unitario if prezzo else None
        risultato.append(RigaDistintaInfo(
            materiale_id=materiale.cfg_mat_id, codice=materiale.cfg_mat_codice, descrizione=materiale.cfg_mat_descrizione,
            quantita=quantita, unita_misura=materiale.cfg_mat_unita_misura, prezzo_unitario=unitario,
            totale=prezzi.euro(quantita * unitario) if unitario is not None else Decimal("0.00"),
            origine=OrigineDistinta.DISTINTA,
        ))
    return risultato


def registra_esito_tecnico(
    sessione: Session,
    cfg_cnf_id: uuid.UUID,
    esito: EsitoTecnico,
    alert: list[dict] | None = None,
    distinta: list[RigaDistintaInfo] | None = None,
    ore_officina: Decimal | None = None,
    ore_cantiere: Decimal | None = None,
    costo_industriale: Decimal | None = None,
    prezzo_consigliato: Decimal | None = None,
    aia_ese_id: uuid.UUID | None = None,
    utente_id: uuid.UUID | None = None,
) -> ConfigurazionePrezzata:
    """Salva il risultato dell'agente tecnico (specifica 03, §4.3). Una configurazione in uso non si ricalcola.

    Le righe di distinta con un codice materiale che non esiste vengono rifiutate: l'agente non inventa codici.
    """
    c = _configurazione_o_errore(sessione, cfg_cnf_id, blocca=True)
    _solo_bozza(c)
    if esito in (EsitoTecnico.DA_CONTROLLARE, EsitoTecnico.VALIDATA_UFFICIO):
        raise ErroreConfiguratore("L'agente registra solo ok, richiede_revisione o fuori_standard")
    righe = distinta or []
    for r in righe:
        if r.origine == OrigineDistinta.DISTINTA:
            if r.materiale_id is None or repository.materiale(sessione, r.materiale_id) is None:
                raise ErroreConfiguratore(f"Codice materiale inesistente nella distinta: {r.codice or r.descrizione}")
    prima = _riga(c)
    repository.togli_distinta_bozza(sessione, c.cfg_cnf_id)
    for r in righe:
        sessione.add(RigaDistintaConfigurazione(
            cfg_cdi_id=uuid.uuid4(),
            cfg_cdi_cfg_cnf_id=c.cfg_cnf_id,
            cfg_cdi_cfg_mat_id=r.materiale_id,
            cfg_cdi_codice=r.codice,
            cfg_cdi_descrizione=r.descrizione,
            cfg_cdi_quantita=r.quantita,
            cfg_cdi_unita_misura=r.unita_misura,
            cfg_cdi_prezzo_unitario=r.prezzo_unitario,
            cfg_cdi_totale=prezzi.euro(r.totale),
            cfg_cdi_origine=r.origine.value,
            cfg_cdi_creato_da=utente_id,
            cfg_cdi_modificato_da=utente_id,
        ))
    c.cfg_cnf_esito_tecnico = esito.value
    c.cfg_cnf_alert = list(alert or [])
    c.cfg_cnf_costo_materia_prima = prezzi.euro(sum((r.totale for r in righe), Decimal(0))) if righe else None
    c.cfg_cnf_ore_officina = ore_officina
    c.cfg_cnf_ore_cantiere = ore_cantiere
    c.cfg_cnf_costo_industriale = prezzi.euro(costo_industriale) if costo_industriale is not None else None
    c.cfg_cnf_prezzo_consigliato = prezzi.euro(prezzo_consigliato) if prezzo_consigliato is not None else None
    c.cfg_cnf_aia_ese_id = aia_ese_id
    c.cfg_cnf_validata_da_cor_ute_id = None
    c.cfg_cnf_validata_il = None
    c.cfg_cnf_nota_validazione = None
    c.cfg_cnf_modificato_da = utente_id
    sessione.flush()
    _audit(sessione, "configurazioni", c.cfg_cnf_id, AzioneAudit.MODIFICA, prima, _riga(c), utente_id)
    eventi.pubblica(sessione, events.ESITO_TECNICO_REGISTRATO, {"cfg_cnf_id": str(c.cfg_cnf_id), "esito": esito.value})
    return _info(sessione, c)


def distinta_configurazione(sessione: Session, cfg_cnf_id: uuid.UUID) -> DistintaConfigurazione | None:
    """Distinta salvata, ore e costi della configurazione (per l'agente di controllo economico)."""
    c = repository.configurazione(sessione, cfg_cnf_id)
    if c is None:
        return None
    return DistintaConfigurazione(
        configurazione_id=c.cfg_cnf_id,
        righe=[
            RigaDistintaInfo(
                materiale_id=r.cfg_cdi_cfg_mat_id, codice=r.cfg_cdi_codice, descrizione=r.cfg_cdi_descrizione,
                quantita=r.cfg_cdi_quantita, unita_misura=r.cfg_cdi_unita_misura,
                prezzo_unitario=r.cfg_cdi_prezzo_unitario, totale=r.cfg_cdi_totale,
                origine=OrigineDistinta(r.cfg_cdi_origine),
            )
            for r in repository.distinta_configurazione(sessione, c.cfg_cnf_id)
        ],
        costo_materia_prima=c.cfg_cnf_costo_materia_prima,
        ore_officina=c.cfg_cnf_ore_officina,
        ore_cantiere=c.cfg_cnf_ore_cantiere,
        costo_industriale=c.cfg_cnf_costo_industriale,
        prezzo_consigliato=c.cfg_cnf_prezzo_consigliato,
        esito_tecnico=EsitoTecnico(c.cfg_cnf_esito_tecnico),
    )


# =====================================================================
# Sezione Articoli (specifica 03, Allegato R): solo l'Amministratore modifica (controllo nelle API)
# =====================================================================


def _info_articolo(sessione: Session, p: Prodotto, categorie: dict | None = None,
                   codici: dict | None = None) -> ArticoloInfo:
    if categorie is None:
        categorie = {c.cfg_cat_id: c.cfg_cat_nome for c in repository.categorie_attive(sessione)}
    if codici is None:
        codici = repository.codici_categorie(sessione)
    return ArticoloInfo(**_info_prodotto(p, codici).model_dump(), stato=p.cfg_prd_stato,
                        categoria_nome=categorie.get(p.cfg_prd_cfg_cat_id))


def elenca_articoli(sessione: Session, filtri: FiltriArticoli) -> list[ArticoloInfo]:
    categorie = {c.cfg_cat_id: c.cfg_cat_nome for c in repository.categorie_attive(sessione)}
    stato = filtri.stato.value if filtri.stato else None
    codici = repository.codici_categorie(sessione)
    return [_info_articolo(sessione, p, categorie, codici)
            for p in repository.cerca_articoli(sessione, filtri.categoria_id, filtri.testo, stato)]


def _articolo_o_errore(sessione: Session, cfg_prd_id: uuid.UUID) -> Prodotto:
    p = repository.prodotto(sessione, cfg_prd_id)
    if p is None:
        raise NonTrovato("Articolo non trovato")
    return p


def _listino_articolo(sessione: Session, cfg_prd_id: uuid.UUID):
    return repository.listino_in_vigore(sessione, cfg_prd_id, _oggi())


def _provenienza(r: Prezzo) -> dict:
    """Fonte breve e composizione del prezzo consigliato di una riga, per unità di prezzo (Allegato P.13)."""
    if r.cfg_prz_importo_consigliato is None:
        return {}
    campi: dict = {"tipo_fonte": r.cfg_prz_tipo_fonte_consigliato, "fonte_breve": r.cfg_prz_fonte_breve_consigliato}
    if r.cfg_prz_composizione_consigliato and r.cfg_prz_tipo != "maggiorazione_percentuale":
        parti = prezzi.componi(r.cfg_prz_importo_consigliato, r.cfg_prz_ore_officina_consigliato or Decimal(0),
                               r.cfg_prz_ore_montaggio_consigliato or Decimal(0))
        if parti:
            campi |= parti
            campi["composizione_stimata"] = r.cfg_prz_composizione_consigliato not in (
                "calcolata", "serramento_calcolata")
    return campi


def get_articolo(sessione: Session, cfg_prd_id: uuid.UUID) -> ArticoloDettaglio | None:
    p = repository.prodotto(sessione, cfg_prd_id)
    if p is None:
        return None
    opzioni = repository.opzioni_attive(sessione, p.cfg_prd_id)
    valori = repository.valori_attivi(sessione, [o.cfg_opz_id for o in opzioni])
    nomi_opzione = {o.cfg_opz_id: o.cfg_opz_nome for o in opzioni}
    per_valore = {v.cfg_val_id: (nomi_opzione[v.cfg_val_cfg_opz_id], v.cfg_val_nome) for v in valori}
    listino = _listino_articolo(sessione, p.cfg_prd_id)
    righe = repository.prezzi(sessione, listino.cfg_lis_id, p.cfg_prd_id, _oggi()) if listino else []
    righe = [r for r in righe if r.cfg_prz_cfg_val_id is None or r.cfg_prz_cfg_val_id in per_valore]
    righe.sort(key=lambda r: (r.cfg_prz_cfg_val_id is not None, per_valore.get(r.cfg_prz_cfg_val_id, ("", "")),
                              r.cfg_prz_larghezza_fino_mm or 0, r.cfg_prz_altezza_fino_mm or 0, r.cfg_prz_larghezza_da_mm or 0))
    dettaglio_prodotto = get_prodotto(sessione, p.cfg_prd_id)
    return ArticoloDettaglio(
        **_info_articolo(sessione, p).model_dump(),
        listino_id=listino.cfg_lis_id if listino else None,
        listino_codice=listino.cfg_lis_codice if listino else None,
        prezzi=[
            PrezzoArticolo(
                id=r.cfg_prz_id, listino_id=r.cfg_prz_cfg_lis_id, listino_codice=listino.cfg_lis_codice,
                valore_id=r.cfg_prz_cfg_val_id,
                opzione_nome=per_valore.get(r.cfg_prz_cfg_val_id, (None, None))[0],
                valore_nome=per_valore.get(r.cfg_prz_cfg_val_id, (None, None))[1],
                tipo=r.cfg_prz_tipo, importo=r.cfg_prz_importo,
                importo_consigliato=r.cfg_prz_importo_consigliato, fonte_consigliato=r.cfg_prz_fonte_consigliato,
                **_provenienza(r),
                minimo_mq=r.cfg_prz_minimo_mq, minimo_ml=r.cfg_prz_minimo_ml, minimo_quantita=r.cfg_prz_minimo_quantita,
                larghezza_fino_mm=r.cfg_prz_larghezza_fino_mm, altezza_fino_mm=r.cfg_prz_altezza_fino_mm,
                larghezza_da_mm=r.cfg_prz_larghezza_da_mm, formula_quantita=r.cfg_prz_formula_quantita,
                valido_dal=r.cfg_prz_valido_dal,
            )
            for r in righe
        ],
        opzioni=dettaglio_prodotto.opzioni,
    )


def _controlla_dati(sessione: Session, dati: DatiArticolo) -> None:
    if not any(c.cfg_cat_id == dati.categoria_id for c in repository.categorie_attive(sessione)):
        raise ErroreConfiguratore("Gruppo non trovato")
    for minimo, massimo in ((dati.larghezza_min_mm, dati.larghezza_max_mm), (dati.altezza_min_mm, dati.altezza_max_mm)):
        if minimo is not None and massimo is not None and minimo > massimo:
            raise ErroreConfiguratore("Il limite minimo di misura supera il massimo")


def _scrivi_campi(p: Prodotto, dati: DatiArticolo) -> None:
    p.cfg_prd_cfg_cat_id = dati.categoria_id
    p.cfg_prd_nome = dati.nome.strip()
    p.cfg_prd_descrizione = dati.descrizione
    p.cfg_prd_descrizione_interna = dati.descrizione_interna
    p.cfg_prd_unita_misura = dati.unita_misura
    p.cfg_prd_larghezza_min_mm = dati.larghezza_min_mm
    p.cfg_prd_larghezza_max_mm = dati.larghezza_max_mm
    p.cfg_prd_altezza_min_mm = dati.altezza_min_mm
    p.cfg_prd_altezza_max_mm = dati.altezza_max_mm
    p.cfg_prd_nascondi_pdf = dati.nascondi_pdf
    p.cfg_prd_importo_compreso = dati.importo_compreso


def _codice_libero(sessione: Session, codice: str) -> str:
    codice = codice.strip().upper()
    if repository.prodotto_per_codice(sessione, codice) is not None:
        raise ErroreConfiguratore(f"Il codice {codice} è già usato da un altro articolo")
    return codice


def _minimi(tipo: str, minimo: Decimal | None) -> dict:
    return {
        "cfg_prz_minimo_mq": minimo if tipo == "mq" else None,
        "cfg_prz_minimo_ml": minimo if tipo == "ml_larghezza" else None,
    }


def crea_articolo(sessione: Session, dati: NuovoArticolo, utente_id: uuid.UUID | None = None) -> ArticoloDettaglio:
    _controlla_dati(sessione, dati)
    if dati.tipo_calcolo not in TIPI_CALCOLO_ARTICOLO:
        raise ErroreConfiguratore(f"Tipo di calcolo non ammesso: {dati.tipo_calcolo}")
    listino = repository.ultimo_listino_pubblicato(sessione, _oggi())
    if listino is None:
        raise ErroreConfiguratore("Nessun listino pubblicato in vigore")
    codice = _codice_libero(sessione, dati.codice)
    # Il codice esterno è il codice stesso: così il configuratore lo mostra con gli articoli del listino Tomellini.
    p = Prodotto(cfg_prd_id=uuid.uuid4(), cfg_prd_codice=codice, cfg_prd_codice_esterno=codice, cfg_prd_stato="attivo",
                 cfg_prd_creato_da=utente_id, cfg_prd_modificato_da=utente_id)
    _scrivi_campi(p, dati)
    sessione.add(p)
    sessione.flush()
    prezzo = Prezzo(cfg_prz_id=uuid.uuid4(), cfg_prz_cfg_lis_id=listino.cfg_lis_id, cfg_prz_cfg_prd_id=p.cfg_prd_id,
                    cfg_prz_tipo=dati.tipo_calcolo, cfg_prz_importo=dati.importo, cfg_prz_valido_dal=_oggi(),
                    cfg_prz_creato_da=utente_id, cfg_prz_modificato_da=utente_id, **_minimi(dati.tipo_calcolo, dati.minimo))
    sessione.add(prezzo)
    sessione.flush()
    _audit(sessione, "prodotti", p.cfg_prd_id, AzioneAudit.CREA, None, _riga(p), utente_id)
    _audit(sessione, "prezzi", prezzo.cfg_prz_id, AzioneAudit.CREA, None, _riga(prezzo), utente_id)
    return get_articolo(sessione, p.cfg_prd_id)


def modifica_articolo(sessione: Session, cfg_prd_id: uuid.UUID, dati: DatiArticolo,
                      utente_id: uuid.UUID | None = None) -> ArticoloDettaglio:
    p = _articolo_o_errore(sessione, cfg_prd_id)
    _controlla_dati(sessione, dati)
    prima = _riga(p)
    _scrivi_campi(p, dati)
    p.cfg_prd_modificato_da = utente_id
    sessione.flush()
    _audit(sessione, "prodotti", p.cfg_prd_id, AzioneAudit.MODIFICA, prima, _riga(p), utente_id)
    return get_articolo(sessione, p.cfg_prd_id)


def _cambia_stato(sessione: Session, cfg_prd_id: uuid.UUID, stato: str, utente_id,
                  azione: AzioneAudit = AzioneAudit.MODIFICA) -> ArticoloDettaglio:
    p = _articolo_o_errore(sessione, cfg_prd_id)
    prima = _riga(p)
    p.cfg_prd_stato = stato
    p.cfg_prd_modificato_da = utente_id
    sessione.flush()
    _audit(sessione, "prodotti", p.cfg_prd_id, azione, prima, _riga(p), utente_id)
    return get_articolo(sessione, p.cfg_prd_id)


def archivia_articolo(sessione: Session, cfg_prd_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> ArticoloDettaglio:
    """Cancellazione logica: l'articolo non compare più nel configuratore, le configurazioni fatte restano."""
    return _cambia_stato(sessione, cfg_prd_id, "archiviato", utente_id, AzioneAudit.ARCHIVIA)


def ripristina_articolo(sessione: Session, cfg_prd_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> ArticoloDettaglio:
    return _cambia_stato(sessione, cfg_prd_id, "attivo", utente_id)


def _copia_riga(oggetto, **cambi):
    """Nuovo oggetto della stessa tabella con le stesse colonne, tranne le standard e quelle in `cambi`."""
    valori = {
        c.key: getattr(oggetto, c.key) for c in oggetto.__table__.columns
        if not c.key.endswith(("_creato_il", "_modificato_il"))
    }
    valori.update(cambi)
    return type(oggetto)(**valori)


def duplica_articolo(sessione: Session, cfg_prd_id: uuid.UUID, dati: CopiaArticolo,
                     utente_id: uuid.UUID | None = None) -> ArticoloDettaglio:
    """Copia campi, gruppi di varianti con le varianti, regole e prezzi in vigore oggi, con un codice nuovo."""
    originale = _articolo_o_errore(sessione, cfg_prd_id)
    codice = _codice_libero(sessione, dati.codice)
    nuovo_id = uuid.uuid4()

    def chi(prefisso: str) -> dict:
        return {f"{prefisso}_creato_da": utente_id, f"{prefisso}_modificato_da": utente_id}

    copia = _copia_riga(originale, cfg_prd_id=nuovo_id, cfg_prd_codice=codice, cfg_prd_codice_esterno=codice,
                        cfg_prd_nome=(dati.nome or f"{originale.cfg_prd_nome} (copia)").strip(),
                        cfg_prd_stato="attivo", **chi("cfg_prd"))
    sessione.add(copia)
    sessione.flush()
    opzioni = repository.tutte_le_opzioni(sessione, originale.cfg_prd_id)
    nuove_opzioni = {o.cfg_opz_id: uuid.uuid4() for o in opzioni}
    valori = repository.tutti_i_valori(sessione, list(nuove_opzioni))
    nuovi_valori = {v.cfg_val_id: uuid.uuid4() for v in valori}
    for o in opzioni:
        sessione.add(_copia_riga(o, cfg_opz_id=nuove_opzioni[o.cfg_opz_id], cfg_opz_cfg_prd_id=nuovo_id,
                                 cfg_opz_predefinito_cfg_val_id=nuovi_valori.get(o.cfg_opz_predefinito_cfg_val_id),
                                 **chi("cfg_opz")))
    sessione.flush()
    for v in valori:
        sessione.add(_copia_riga(v, cfg_val_id=nuovi_valori[v.cfg_val_id],
                                 cfg_val_cfg_opz_id=nuove_opzioni[v.cfg_val_cfg_opz_id], **chi("cfg_val")))
    for r in repository.tutte_le_regole(sessione, originale.cfg_prd_id):
        # Le regole usano i codici di opzioni e valori, che nella copia restano uguali.
        sessione.add(_copia_riga(r, cfg_reg_id=uuid.uuid4(), cfg_reg_cfg_prd_id=nuovo_id, **chi("cfg_reg")))
    sessione.flush()
    listino = _listino_articolo(sessione, originale.cfg_prd_id)
    if listino is not None:
        oggi = _oggi()
        for r in repository.prezzi(sessione, listino.cfg_lis_id, originale.cfg_prd_id, oggi):
            sessione.add(_copia_riga(r, cfg_prz_id=uuid.uuid4(), cfg_prz_cfg_prd_id=nuovo_id,
                                     cfg_prz_cfg_val_id=nuovi_valori.get(r.cfg_prz_cfg_val_id) if r.cfg_prz_cfg_val_id else None,
                                     cfg_prz_valido_dal=None, **chi("cfg_prz")))
    sessione.flush()
    _audit(sessione, "prodotti", nuovo_id, AzioneAudit.CREA, None,
           {**_riga(copia), "copia_di": str(originale.cfg_prd_id)}, utente_id)
    return get_articolo(sessione, nuovo_id)


def _colonne_provenienza(dati: NuovoPrezzo, attuale: Prezzo | None) -> dict:
    """Fonte breve e composizione della riga nuova. Quello che non è indicato resta com'è se il consigliato non cambia."""
    if dati.importo_consigliato is None:
        return {}
    stesso_importo = attuale is not None and attuale.cfg_prz_importo_consigliato == dati.importo_consigliato
    stessa_fonte = stesso_importo and attuale.cfg_prz_fonte_consigliato == dati.fonte_consigliato
    colonne = {
        "cfg_prz_tipo_fonte_consigliato": dati.tipo_fonte.value if dati.tipo_fonte else (
            attuale.cfg_prz_tipo_fonte_consigliato if stessa_fonte else None),
        "cfg_prz_fonte_breve_consigliato": (dati.fonte_breve or "").strip() or (
            attuale.cfg_prz_fonte_breve_consigliato if stessa_fonte else None),
    }
    if dati.tipo == "maggiorazione_percentuale":
        return colonne  # una percentuale non ha materiale né ore
    prima = (attuale.cfg_prz_ore_officina_consigliato, attuale.cfg_prz_ore_montaggio_consigliato) if attuale else None
    indicate = dati.ore_officina is not None or dati.ore_montaggio is not None
    ore = (dati.ore_officina or Decimal(0), dati.ore_montaggio or Decimal(0))
    if stesso_importo and (not indicate or ore == prima):
        return colonne | {c: getattr(attuale, c) for c in (
            "cfg_prz_costo_materiale_consigliato", "cfg_prz_ore_officina_consigliato",
            "cfg_prz_ore_montaggio_consigliato", "cfg_prz_composizione_consigliato")}
    if not indicate or dati.importo_consigliato == 0:
        return colonne
    parti = prezzi.componi(dati.importo_consigliato, *ore)
    if parti is None:
        raise ErroreConfiguratore("Le ore costano più del prezzo consigliato: controlla ore e prezzo")
    return colonne | {
        "cfg_prz_costo_materiale_consigliato": parti["costo_materiale"], "cfg_prz_ore_officina_consigliato": ore[0],
        "cfg_prz_ore_montaggio_consigliato": ore[1], "cfg_prz_composizione_consigliato": "stimata",
    }


def nuovo_prezzo_articolo(sessione: Session, cfg_prd_id: uuid.UUID, dati: NuovoPrezzo,
                          utente_id: uuid.UUID | None = None, dettaglio: bool = True) -> ArticoloDettaglio | None:
    """Aggiunge una riga di prezzo con la data da cui vale: il prezzo vecchio resta (Allegato R, R.4)."""
    p = _articolo_o_errore(sessione, cfg_prd_id)
    oggi = _oggi()
    valido_dal = dati.valido_dal or oggi
    if valido_dal < oggi:
        raise ErroreConfiguratore("Un prezzo nuovo non può valere da una data passata")
    listino = _listino_articolo(sessione, p.cfg_prd_id) or repository.ultimo_listino_pubblicato(sessione, oggi)
    if listino is None:
        raise ErroreConfiguratore("Nessun listino pubblicato in vigore")
    if dati.valore_id is not None:
        opzioni = {o.cfg_opz_id for o in repository.opzioni_attive(sessione, p.cfg_prd_id)}
        if not any(v.cfg_val_id == dati.valore_id for v in repository.valori_attivi(sessione, list(opzioni))):
            raise ErroreConfiguratore("La variante non appartiene a questo articolo")
    chiave = (dati.valore_id, dati.larghezza_fino_mm, dati.altezza_fino_mm, dati.larghezza_da_mm)
    attuale = next((r for r in repository.prezzi(sessione, listino.cfg_lis_id, p.cfg_prd_id, oggi)
                    if repository.chiave_prezzo(r) == chiave), None)
    ammessi = set(TIPI_CALCOLO_ARTICOLO)
    if attuale is not None:
        # Tabelle, formule, perimetro e maggiorazioni: si cambia solo l'importo.
        ammessi = ammessi | {attuale.cfg_prz_tipo} if attuale.cfg_prz_tipo in TIPI_CALCOLO_ARTICOLO else {attuale.cfg_prz_tipo}
    if dati.tipo not in ammessi:
        raise ErroreConfiguratore(f"Tipo di calcolo non ammesso per questa riga: {dati.tipo}")
    riga = Prezzo(
        cfg_prz_id=uuid.uuid4(), cfg_prz_cfg_lis_id=listino.cfg_lis_id, cfg_prz_cfg_prd_id=p.cfg_prd_id,
        cfg_prz_cfg_val_id=dati.valore_id, cfg_prz_tipo=dati.tipo, cfg_prz_importo=dati.importo,
        cfg_prz_larghezza_fino_mm=dati.larghezza_fino_mm, cfg_prz_altezza_fino_mm=dati.altezza_fino_mm,
        cfg_prz_larghezza_da_mm=dati.larghezza_da_mm,
        cfg_prz_importo_consigliato=dati.importo_consigliato, cfg_prz_fonte_consigliato=dati.fonte_consigliato,
        **_colonne_provenienza(dati, attuale),
        cfg_prz_valido_dal=valido_dal, cfg_prz_creato_da=utente_id, cfg_prz_modificato_da=utente_id,
        **_minimi(dati.tipo, dati.minimo),
    )
    if attuale is not None and dati.tipo == attuale.cfg_prz_tipo:
        # Stesso tipo: restano formula e minimi della riga, salvo un minimo nuovo.
        riga.cfg_prz_formula_quantita = attuale.cfg_prz_formula_quantita
        riga.cfg_prz_minimo_quantita = dati.minimo if dati.tipo == "formula" and dati.minimo is not None \
            else attuale.cfg_prz_minimo_quantita
        if dati.minimo is None:
            riga.cfg_prz_minimo_mq = attuale.cfg_prz_minimo_mq
            riga.cfg_prz_minimo_ml = attuale.cfg_prz_minimo_ml
    sessione.add(riga)
    sessione.flush()
    _audit(sessione, "prezzi", riga.cfg_prz_id, AzioneAudit.CREA,
           _riga(attuale) if attuale is not None else None, _riga(riga), utente_id)
    return get_articolo(sessione, p.cfg_prd_id) if dettaglio else None


# =====================================================================
# Varianti dei serramenti nell'elenco Articoli (specifica 03, Allegato AC)
# =====================================================================

# Gruppi del listino Tomellini che esistono solo come varianti dei serramenti, mai come articoli da soli.
GRUPPI_VARIANTI = (
    "TOM_PROFILI_NEW", "TOM_PROFILI_PVC_NEW", "TOM_PROFI_LEGNO_NEW", "TOM_PROFILI_ACCIAIO", "TOM_PROFILO_REI",
    "TOM_PROFILO_PERSIAN", "TOM_TINTA_NEW", "TOM_TINTA_SCURI_NEW",
)


def _prezzo_variante(sessione: Session, cache: dict, prodotto_id: uuid.UUID, valore_id: uuid.UUID):
    """Riga di prezzo in vigore oggi della variante nell'articolo (senza misure), o None se è compresa."""
    if prodotto_id not in cache:
        listino = _listino_articolo(sessione, prodotto_id)
        righe = repository.prezzi(sessione, listino.cfg_lis_id, prodotto_id, _oggi(), solo_varianti=True) if listino else []
        cache[prodotto_id] = {r.cfg_prz_cfg_val_id: r for r in righe}
    return cache[prodotto_id].get(valore_id)


STATI_VARIANTE = ("attivo", "archiviato")


def _gruppo_o_errore(gruppo: str) -> None:
    if gruppo not in GRUPPI_VARIANTI:
        raise NonTrovato("Gruppo di varianti non trovato")


def _righe_variante(sessione: Session, gruppo: str, codice: str) -> list[tuple[Opzione, Valore, Prodotto]]:
    """La variante in ogni articolo che la usa, attiva o archiviata."""
    _gruppo_o_errore(gruppo)
    return [r for r in repository.varianti_di_gruppi(sessione, [gruppo], STATI_VARIANTE) if r[1].cfg_val_codice == codice]


def _varianti(sessione: Session, gruppo: str | None, codice: str | None = None,
              testo: str | None = None) -> list[VarianteDettaglio]:
    """Varianti di un gruppo, o di tutti gli 8 gruppi se gruppo è vuoto (AC.6), con gli articoli che le usano."""
    if gruppo is not None:
        _gruppo_o_errore(gruppo)
    gruppi = [gruppo] if gruppo else list(GRUPPI_VARIANTI)
    cerca = (testo or "").strip().lower()
    righe = [
        (o, v, p) for o, v, p in repository.varianti_di_gruppi(sessione, gruppi, STATI_VARIANTE)
        if (codice is None or v.cfg_val_codice == codice)
        and (not cerca or any(cerca in (x or "").lower() for x in (v.cfg_val_codice, v.cfg_val_nome, v.cfg_val_descrizione)))
    ]
    prezzi_oggi = repository.prezzi_varianti_in_vigore(sessione, list({p.cfg_prd_id for _o, _v, p in righe}), _oggi())
    per_codice: dict[tuple[str, str], VarianteDettaglio] = {}
    for o, v, p in righe:
        riga = prezzi_oggi.get(p.cfg_prd_id, {}).get(v.cfg_val_id)
        chiave = (o.cfg_opz_codice, v.cfg_val_codice)
        x = per_codice.get(chiave)
        if x is None or (x.stato != "attivo" and v.cfg_val_stato == "attivo"):
            # Nome e dati si leggono da una variante attiva, se c'è.
            nuovo = VarianteDettaglio(
                gruppo_codice=o.cfg_opz_codice, gruppo_nome=o.cfg_opz_nome, codice=v.cfg_val_codice, nome=v.cfg_val_nome,
                descrizione=v.cfg_val_descrizione, articoli=0, usi=x.usi if x else [], stato=v.cfg_val_stato,
                trasmittanza=v.cfg_val_trasmittanza, colore_hex=v.cfg_val_colore_hex)
            per_codice[chiave] = x = nuovo
        x.usi.append(UsoVariante(
            articolo_id=p.cfg_prd_id, articolo_codice=p.cfg_prd_codice, articolo_nome=p.cfg_prd_nome, stato=v.cfg_val_stato,
            tipo=riga.cfg_prz_tipo if riga else None, importo=riga.cfg_prz_importo if riga else None,
            minimo=(riga.cfg_prz_minimo_mq or riga.cfg_prz_minimo_ml) if riga else None,
            importo_consigliato=riga.cfg_prz_importo_consigliato if riga else None,
            fonte_consigliato=riga.cfg_prz_fonte_consigliato if riga else None,
            **(_provenienza(riga) if riga else {}),
            valido_dal=riga.cfg_prz_valido_dal if riga else None))
    for x in per_codice.values():
        x.articoli = len(x.usi)
        importi = [u.importo if u.importo is not None else Decimal(0) for u in x.usi]
        x.importo_min, x.importo_max = min(importi), max(importi)
        tipi = {u.tipo for u in x.usi if u.tipo}
        x.tipo = tipi.pop() if len(tipi) == 1 else None
    return sorted(per_codice.values(), key=lambda x: x.nome.lower())


def gruppi_varianti(sessione: Session) -> list[GruppoVarianti]:
    """Gruppi di varianti dei serramenti presenti nel catalogo, con quante varianti attive hanno."""
    nomi: dict[str, str] = {}
    codici: dict[str, set[str]] = {}
    for o, v, _p in repository.varianti_di_gruppi(sessione, list(GRUPPI_VARIANTI)):
        nomi.setdefault(o.cfg_opz_codice, o.cfg_opz_nome)
        codici.setdefault(o.cfg_opz_codice, set()).add(v.cfg_val_codice)
    return [GruppoVarianti(codice=c, nome=nomi[c], varianti=len(codici[c])) for c in GRUPPI_VARIANTI if c in nomi]


def articoli_del_gruppo(sessione: Session, gruppo: str) -> list[ArticoloDelGruppo]:
    _gruppo_o_errore(gruppo)
    return [ArticoloDelGruppo(id=p.cfg_prd_id, codice=p.cfg_prd_codice, nome=p.cfg_prd_nome)
            for _o, p in repository.opzioni_di_gruppo(sessione, gruppo)]


def elenca_varianti(sessione: Session, filtri: FiltriVarianti) -> list[VarianteListino]:
    stato = filtri.stato.value if filtri.stato else None
    return [VarianteListino(**x.model_dump(exclude={"usi", "trasmittanza", "colore_hex"}))
            for x in _varianti(sessione, filtri.gruppo, testo=filtri.testo) if stato is None or x.stato == stato]


def get_variante(sessione: Session, gruppo: str, codice: str) -> VarianteDettaglio | None:
    trovate = _varianti(sessione, gruppo, codice)
    return trovate[0] if trovate else None


def nuovo_prezzo_variante(sessione: Session, gruppo: str, codice: str, dati: NuovoPrezzoVariante,
                          utente_id: uuid.UUID | None = None) -> VarianteDettaglio:
    """Scrive il prezzo nuovo della variante in tutti gli articoli che la usano (Allegato AC, AC.2 e AC.5).

    Ogni articolo riceve una riga nuova con la data da cui vale (come R.4): i prezzi vecchi restano.
    Tipo di calcolo, minimi e prezzo consigliato non indicati restano quelli che l'articolo ha già.
    """
    righe = [r for r in _righe_variante(sessione, gruppo, codice) if r[1].cfg_val_stato == "attivo"]
    if not righe:
        raise NonTrovato("Variante non trovata")
    cache: dict = {}
    for _o, v, p in righe:
        attuale = _prezzo_variante(sessione, cache, p.cfg_prd_id, v.cfg_val_id)
        tipo = dati.tipo or (attuale.cfg_prz_tipo if attuale else None)
        if tipo is None:
            raise ErroreConfiguratore(f"Indica il tipo di calcolo: in {p.cfg_prd_nome} la variante non ha ancora un prezzo")
        consigliato = dati.importo_consigliato if dati.importo_consigliato is not None else (
            attuale.cfg_prz_importo_consigliato if attuale else None)
        fonte = dati.fonte_consigliato if dati.importo_consigliato is not None else (
            attuale.cfg_prz_fonte_consigliato if attuale else None)
        nuovo_prezzo_articolo(sessione, p.cfg_prd_id, NuovoPrezzo(
            valore_id=v.cfg_val_id, tipo=tipo, importo=dati.importo, valido_dal=dati.valido_dal, minimo=dati.minimo,
            importo_consigliato=consigliato, fonte_consigliato=fonte, tipo_fonte=dati.tipo_fonte,
            fonte_breve=dati.fonte_breve, ore_officina=dati.ore_officina, ore_montaggio=dati.ore_montaggio,
        ), utente_id, dettaglio=False)
    return get_variante(sessione, gruppo, codice)


def _scrivi_variante(v: Valore, dati: DatiVariante, utente_id) -> None:
    v.cfg_val_nome = dati.nome.strip()
    v.cfg_val_descrizione = dati.descrizione or None
    if dati.trasmittanza is not None:
        v.cfg_val_trasmittanza = dati.trasmittanza.come_json()
    if dati.colore_hex is not None:
        v.cfg_val_colore_hex = dati.colore_hex.upper()
    v.cfg_val_modificato_da = utente_id


def modifica_variante(sessione: Session, gruppo: str, codice: str, dati: DatiVariante,
                      utente_id: uuid.UUID | None = None) -> VarianteDettaglio:
    """Nome, descrizione, dati Uw e colore della variante in tutti gli articoli che la usano (AC.5).
    Le configurazioni già salvate tengono la loro descrizione."""
    righe = _righe_variante(sessione, gruppo, codice)
    if not righe:
        raise NonTrovato("Variante non trovata")
    for _o, v, _p in righe:
        prima = _riga(v)
        _scrivi_variante(v, dati, utente_id)
        sessione.flush()
        _audit(sessione, "valori", v.cfg_val_id, AzioneAudit.MODIFICA, prima, _riga(v), utente_id)
    return get_variante(sessione, gruppo, codice)


def crea_variante(sessione: Session, gruppo: str, dati: NuovaVariante,
                  utente_id: uuid.UUID | None = None) -> VarianteDettaglio:
    """Variante nuova del gruppo negli articoli indicati, con il suo prezzo da oggi (AC.5)."""
    _gruppo_o_errore(gruppo)
    codice = dati.codice.strip().upper()
    if _righe_variante(sessione, gruppo, codice):
        raise ErroreConfiguratore(f"Il codice {codice} esiste già in questo gruppo")
    if dati.tipo not in TIPI_CALCOLO_ARTICOLO:
        raise ErroreConfiguratore(f"Tipo di calcolo non ammesso: {dati.tipo}")
    opzioni = repository.opzioni_di_gruppo(sessione, gruppo)
    if dati.articoli is not None:
        scelti = set(dati.articoli)
        fuori = scelti - {p.cfg_prd_id for _o, p in opzioni}
        if fuori:
            raise ErroreConfiguratore("Alcuni articoli scelti non hanno questo gruppo di varianti")
        opzioni = [(o, p) for o, p in opzioni if p.cfg_prd_id in scelti]
    if not opzioni:
        raise ErroreConfiguratore("Scegli almeno un articolo")
    for o, p in opzioni:
        v = Valore(cfg_val_id=uuid.uuid4(), cfg_val_cfg_opz_id=o.cfg_opz_id, cfg_val_codice=codice,
                   cfg_val_codice_esterno=codice, cfg_val_ordine=repository.ordine_massimo_valori(sessione, o.cfg_opz_id) + 1,
                   cfg_val_stato="attivo", cfg_val_nome=dati.nome.strip(), cfg_val_creato_da=utente_id)
        _scrivi_variante(v, dati, utente_id)
        sessione.add(v)
        sessione.flush()
        _audit(sessione, "valori", v.cfg_val_id, AzioneAudit.CREA, None, _riga(v), utente_id)
        nuovo_prezzo_articolo(sessione, p.cfg_prd_id, NuovoPrezzo(
            valore_id=v.cfg_val_id, tipo=dati.tipo, importo=dati.importo, minimo=dati.minimo), utente_id, dettaglio=False)
    return get_variante(sessione, gruppo, codice)


def _stato_variante(sessione: Session, gruppo: str, codice: str, stato: str, azione: AzioneAudit,
                    utente_id) -> VarianteDettaglio:
    righe = _righe_variante(sessione, gruppo, codice)
    if not righe:
        raise NonTrovato("Variante non trovata")
    for _o, v, _p in righe:
        if v.cfg_val_stato == stato:
            continue
        prima = _riga(v)
        v.cfg_val_stato = stato
        v.cfg_val_modificato_da = utente_id
        sessione.flush()
        _audit(sessione, "valori", v.cfg_val_id, azione, prima, _riga(v), utente_id)
    return get_variante(sessione, gruppo, codice)


def archivia_variante(sessione: Session, gruppo: str, codice: str, utente_id: uuid.UUID | None = None) -> VarianteDettaglio:
    """Cancellazione logica (AC.5): non si propone più; configurazioni e preventivi già fatti restano."""
    return _stato_variante(sessione, gruppo, codice, "archiviato", AzioneAudit.ARCHIVIA, utente_id)


def ripristina_variante(sessione: Session, gruppo: str, codice: str, utente_id: uuid.UUID | None = None) -> VarianteDettaglio:
    return _stato_variante(sessione, gruppo, codice, "attivo", AzioneAudit.MODIFICA, utente_id)


# =====================================================================
# Schede tecniche dei materiali (Allegato AF)
# =====================================================================

SCHEDA_MAX_MB = 5

TIPO_SCHEDA_GRUPPO = {
    **dict.fromkeys(("TOM_PROFILI_NEW", "TOM_PROFILI_PVC_NEW", "TOM_PROFI_LEGNO_NEW", "TOM_PROFILI_ACCIAIO",
                     "TOM_PROFILO_REI", "TOM_PROFILO_PERSIAN"), TipoScheda.PROFILO),
    "TOM_VETRI": TipoScheda.VETRO,
    "TOM_MANIGLIE_NEW": TipoScheda.MANIGLIA,
}
# Gruppi per cui il preventivo avvisa se manca la scheda: materiali e prodotti acquistati.
GRUPPI_AVVISO_SCHEDA = frozenset(TIPO_SCHEDA_GRUPPO) | {
    "TOM_PORTE_BLIND_NEW", "TOM_PORTONI_NEW", "TOM_SARACINESCE_NEW", "TOM_PORTE_REI", "TOM_PORTE_INT_NEW",
    "TOM_TAPPARELLE", "TOM_ZANZARIERE_NEW", "TOM_TENDE_NEW",
}


def _pagine_pdf(contenuto: bytes) -> int:
    """Numero di pagine, cercato con core.anteprima_documenti (che protegge pdfium dall'uso in più thread)."""
    def esiste(pagina: int) -> bool:
        try:
            anteprima_documenti().pagina_come_immagine(contenuto, pagina, dpi=10)
        except ValueError:
            return False
        return True

    if not contenuto.lstrip()[:5] == b"%PDF-" or not esiste(1):
        raise ErroreConfiguratore("Il file non è un PDF leggibile, o è protetto da password")
    ultima, oltre = 1, 2
    while esiste(oltre):
        ultima, oltre = oltre, oltre * 2
    while oltre - ultima > 1:
        meta = (ultima + oltre) // 2
        if esiste(meta):
            ultima = meta
        else:
            oltre = meta
    return ultima


def _salva_pdf_scheda(sessione: Session, cfg_sch_id: uuid.UUID, file: BinaryIO, nome: str, utente_id) -> tuple[uuid.UUID, int]:
    contenuto = file.read(SCHEDA_MAX_MB * 1024 * 1024 + 1)
    if len(contenuto) > SCHEDA_MAX_MB * 1024 * 1024:
        raise ErroreConfiguratore(f"Il PDF supera {SCHEDA_MAX_MB} MB: serve la scheda commerciale, non il manuale")
    pagine = _pagine_pdf(contenuto)
    if not nome.lower().endswith(".pdf"):
        nome += ".pdf"
    return documenti.salva(sessione, contenuto, MODULO, nome, cfg_sch_id, utente_id, "application/pdf"), pagine


def _scheda_o_errore(sessione: Session, cfg_sch_id: uuid.UUID) -> SchedaTecnica:
    s = repository.scheda_tecnica(sessione, cfg_sch_id, blocca=True)
    if s is None:
        raise NonTrovato("Scheda tecnica non trovata")
    return s


def _info_schede(sessione: Session, schede: list[SchedaTecnica]) -> list[SchedaTecnicaInfo]:
    nomi = {(g, c): VoceListino(gruppo=g, gruppo_nome=gn, codice=c, nome=n)
            for g, gn, c, n in repository.voci_listino(sessione)}
    voci: dict[uuid.UUID, list[VoceListino]] = {}
    for svo, s in repository.voci_schede(sessione):
        voce = nomi.get((svo.cfg_svo_gruppo, svo.cfg_svo_codice_esterno))
        if s is not None and voce is not None:
            voci.setdefault(s.cfg_sch_id, []).append(voce)
    esito = []
    for s in schede:
        d = documenti.get(sessione, s.cfg_sch_cor_doc_id)
        precedenti = [x for x in documenti.di(sessione, MODULO, s.cfg_sch_id) if x.id != d.id]
        esito.append(SchedaTecnicaInfo(
            id=s.cfg_sch_id, titolo=s.cfg_sch_titolo, documento_id=d.id, nome_file=d.nome_originale,
            pagine=s.cfg_sch_pagine, dimensione=d.dimensione, caricata_il=d.creato_il, stato=s.cfg_sch_stato,
            voci=sorted(voci.get(s.cfg_sch_id, []), key=lambda v: (v.gruppo_nome.lower(), v.nome.lower())),
            precedenti=sorted(precedenti, key=lambda x: x.creato_il, reverse=True)))
    return esito


def elenca_schede_tecniche(sessione: Session, stato: str = "attivo") -> list[SchedaTecnicaInfo]:
    return _info_schede(sessione, repository.schede_tecniche(sessione, stato))


def voci_schedabili(sessione: Session) -> list[VoceSchedabile]:
    """Tutte le voci del listino, con la scheda che hanno. Una scheda archiviata non conta."""
    collegate = {(v.cfg_svo_gruppo, v.cfg_svo_codice_esterno): s for v, s in repository.voci_schede(sessione)}
    esito = []
    for gruppo, gruppo_nome, codice, nome in repository.voci_listino(sessione):
        s = collegate.get((gruppo, codice))
        attiva = s is not None and s.cfg_sch_stato == "attivo"
        esito.append(VoceSchedabile(
            gruppo=gruppo, gruppo_nome=gruppo_nome, codice=codice, nome=nome, avviso=gruppo in GRUPPI_AVVISO_SCHEDA,
            non_serve=(gruppo, codice) in collegate and s is None,
            scheda_id=s.cfg_sch_id if attiva else None, scheda_titolo=s.cfg_sch_titolo if attiva else None))
    return esito


def crea_scheda_tecnica(sessione: Session, titolo: str, file: BinaryIO, nome_file: str,
                        utente_id: uuid.UUID | None = None) -> SchedaTecnicaInfo:
    if not titolo.strip():
        raise ErroreConfiguratore("Scrivi il titolo della scheda")
    cfg_sch_id = uuid.uuid4()
    documento_id, pagine = _salva_pdf_scheda(sessione, cfg_sch_id, file, nome_file, utente_id)
    s = SchedaTecnica(cfg_sch_id=cfg_sch_id, cfg_sch_titolo=titolo.strip(), cfg_sch_cor_doc_id=documento_id,
                      cfg_sch_pagine=pagine, cfg_sch_stato="attivo", cfg_sch_creato_da=utente_id)
    sessione.add(s)
    sessione.flush()
    _audit(sessione, "schede_tecniche", cfg_sch_id, AzioneAudit.CREA, None, _riga(s), utente_id)
    return _info_schede(sessione, [s])[0]


def sostituisci_pdf_scheda(sessione: Session, cfg_sch_id: uuid.UUID, file: BinaryIO, nome_file: str,
                           utente_id: uuid.UUID | None = None) -> SchedaTecnicaInfo:
    """Il PDF vecchio resta in core.documenti e si vede tra i precedenti."""
    s = _scheda_o_errore(sessione, cfg_sch_id)
    prima = _riga(s)
    s.cfg_sch_cor_doc_id, s.cfg_sch_pagine = _salva_pdf_scheda(sessione, cfg_sch_id, file, nome_file, utente_id)
    s.cfg_sch_modificato_da = utente_id
    sessione.flush()
    _audit(sessione, "schede_tecniche", cfg_sch_id, AzioneAudit.MODIFICA, prima, _riga(s), utente_id)
    return _info_schede(sessione, [s])[0]


def _collega_voce(sessione: Session, attuali: dict, voce: tuple[str, str], cfg_sch_id: uuid.UUID | None, utente_id) -> None:
    """Un solo collegamento attivo per voce: quello di prima si archivia."""
    _scollega_voce(sessione, attuali, voce, utente_id)
    v = VoceSchedaTecnica(cfg_svo_id=uuid.uuid4(), cfg_svo_cfg_sch_id=cfg_sch_id, cfg_svo_gruppo=voce[0],
                          cfg_svo_codice_esterno=voce[1], cfg_svo_stato="attivo", cfg_svo_creato_da=utente_id)
    sessione.add(v)
    sessione.flush()
    attuali[voce] = v
    _audit(sessione, "schede_tecniche_voci", v.cfg_svo_id, AzioneAudit.CREA, None, _riga(v), utente_id)


def _scollega_voce(sessione: Session, attuali: dict, voce: tuple[str, str], utente_id) -> None:
    v = attuali.pop(voce, None)
    if v is None:
        return
    prima = _riga(v)
    v.cfg_svo_stato = "archiviato"
    v.cfg_svo_modificato_da = utente_id
    sessione.flush()
    _audit(sessione, "schede_tecniche_voci", v.cfg_svo_id, AzioneAudit.ARCHIVIA, prima, _riga(v), utente_id)


def _voci_valide(sessione: Session, voci: list[RifVoce]) -> set[tuple[str, str]]:
    chieste = {(v.gruppo, v.codice) for v in voci}
    if chieste - {(g, c) for g, _gn, c, _n in repository.voci_listino(sessione)}:
        raise ErroreConfiguratore("Alcune voci non sono nel listino")
    return chieste


def modifica_scheda_tecnica(sessione: Session, cfg_sch_id: uuid.UUID, dati: DatiScheda,
                            utente_id: uuid.UUID | None = None) -> SchedaTecnicaInfo:
    """Titolo e voci della scheda. Una voce collegata a un'altra scheda passa a questa."""
    s = _scheda_o_errore(sessione, cfg_sch_id)
    if s.cfg_sch_stato != "attivo":
        raise ErroreConfiguratore("La scheda è archiviata: ripristinala prima di modificarla")
    if not dati.titolo.strip():
        raise ErroreConfiguratore("Scrivi il titolo della scheda")
    # Le voci già collegate restano ammesse anche se intanto archiviate nel listino.
    attuali = {(v.cfg_svo_gruppo, v.cfg_svo_codice_esterno): v for v, _s in repository.voci_schede(sessione)}
    mie = {k for k, v in attuali.items() if v.cfg_svo_cfg_sch_id == cfg_sch_id}
    in_listino = {(g, c) for g, _gn, c, _n in repository.voci_listino(sessione)}
    chieste = _voci_valide(sessione, [v for v in dati.voci if (v.gruppo, v.codice) not in mie])
    chieste |= {(v.gruppo, v.codice) for v in dati.voci} & mie
    if dati.titolo.strip() != s.cfg_sch_titolo:
        prima = _riga(s)
        s.cfg_sch_titolo = dati.titolo.strip()
        s.cfg_sch_modificato_da = utente_id
        sessione.flush()
        _audit(sessione, "schede_tecniche", cfg_sch_id, AzioneAudit.MODIFICA, prima, _riga(s), utente_id)
    for voce in sorted((mie - chieste) & in_listino):
        _scollega_voce(sessione, attuali, voce, utente_id)
    for voce in sorted(chieste - mie):
        _collega_voce(sessione, attuali, voce, cfg_sch_id, utente_id)
    return _info_schede(sessione, [s])[0]


def segna_non_serve(sessione: Session, dati: NonServe, utente_id: uuid.UUID | None = None) -> None:
    """Spegne (o riaccende) l'avviso di scheda mancante per una voce che non ha scheda."""
    voce = (dati.gruppo, dati.codice)
    _voci_valide(sessione, [dati])
    schede = {(v.cfg_svo_gruppo, v.cfg_svo_codice_esterno): (v, s) for v, s in repository.voci_schede(sessione)}
    riga, scheda = schede.get(voce, (None, None))
    if scheda is not None and scheda.cfg_sch_stato == "attivo":
        raise ErroreConfiguratore("La voce ha già una scheda: prima toglila dalla scheda")
    attuali = {voce: riga} if riga is not None else {}
    segnata = riga is not None and riga.cfg_svo_cfg_sch_id is None
    if dati.non_serve and not segnata:
        _collega_voce(sessione, attuali, voce, None, utente_id)
    elif not dati.non_serve and segnata:
        _scollega_voce(sessione, attuali, voce, utente_id)


def _stato_scheda(sessione: Session, cfg_sch_id: uuid.UUID, stato: str, azione: AzioneAudit, utente_id) -> SchedaTecnicaInfo:
    s = _scheda_o_errore(sessione, cfg_sch_id)
    if s.cfg_sch_stato != stato:
        prima = _riga(s)
        s.cfg_sch_stato = stato
        s.cfg_sch_modificato_da = utente_id
        sessione.flush()
        _audit(sessione, "schede_tecniche", cfg_sch_id, azione, prima, _riga(s), utente_id)
    return _info_schede(sessione, [s])[0]


def archivia_scheda_tecnica(sessione: Session, cfg_sch_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> SchedaTecnicaInfo:
    """Non si stampa più; PDF e collegamenti restano, così si può ripristinare."""
    return _stato_scheda(sessione, cfg_sch_id, "archiviato", AzioneAudit.ARCHIVIA, utente_id)


def ripristina_scheda_tecnica(sessione: Session, cfg_sch_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> SchedaTecnicaInfo:
    return _stato_scheda(sessione, cfg_sch_id, "attivo", AzioneAudit.MODIFICA, utente_id)


def schede_tecniche(sessione: Session, cfg_cnf_ids: list[uuid.UUID]) -> SchedeTecniche:
    """Schede dei materiali usati nelle configurazioni di un preventivo, per stamparle in fondo al PDF.

    Ogni scheda una volta sola, in ordine profilo, vetro, maniglia, altro; a parità di tipo, nell'ordine delle
    configurazioni. `mancanti`: voci senza scheda dei gruppi con avviso, tolte quelle segnate "Non serve".
    """
    if not cfg_cnf_ids:
        return SchedeTecniche(schede=[], mancanti=[])
    collegate = {(v.cfg_svo_gruppo, v.cfg_svo_codice_esterno): s for v, s in repository.voci_schede(sessione)}
    ordine = {i: n for n, i in reversed(list(enumerate(cfg_cnf_ids)))}
    voci = {}
    for _cnf, gruppo, gruppo_nome, codice, nome in sorted(
            repository.voci_configurazioni(sessione, cfg_cnf_ids), key=lambda r: ordine[r[0]]):
        voci.setdefault((gruppo, codice), VoceListino(gruppo=gruppo, gruppo_nome=gruppo_nome, codice=codice, nome=nome))
    schede: dict[uuid.UUID, SchedaDaStampare] = {}
    mancanti = []
    tipi = list(TipoScheda)
    for chiave, voce in sorted(voci.items(), key=lambda x: tipi.index(TIPO_SCHEDA_GRUPPO.get(x[0][0], TipoScheda.ALTRO))):
        s = collegate.get(chiave)
        if s is not None and s.cfg_sch_stato == "attivo":
            scheda = schede.setdefault(s.cfg_sch_id, SchedaDaStampare(
                documento_id=s.cfg_sch_cor_doc_id, titolo=s.cfg_sch_titolo,
                tipo=TIPO_SCHEDA_GRUPPO.get(chiave[0], TipoScheda.ALTRO), voci=[]))
            scheda.voci.append(voce.nome)
        elif chiave[0] in GRUPPI_AVVISO_SCHEDA and not (chiave in collegate and s is None):
            mancanti.append(voce)
    return SchedeTecniche(schede=list(schede.values()), mancanti=mancanti)
