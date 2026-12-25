"""Agente Data Quality Anagrafiche (specifica 08, §4.1).

Passi: controlli del codice → ricerca duplicati → verifica P.IVA su VIES → modello IA solo per i
casi dubbi → esito impostato in Anagrafiche. Tutto passa dai service di Anagrafiche e del Core.

Regole fisse:
- l'IA non scrive mai: propone, e solo con certezza superiore all'80%;
- l'IA non propone mai P.IVA, codice fiscale, SDI o PEC;
- codice e VIES compilano solo campi vuoti; mai sovrascrivere valori dell'operatore né le note.
"""

import json
import logging
import time
import uuid
from datetime import UTC, datetime

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core import service as core
from app.core.schemas import ErroreModelloIA
from app.modules.agenti_ia import controlli, events
from app.modules.agenti_ia.models import Duplicato, Esecuzione, Modifica
from app.modules.agenti_ia.schemas import (
    SCHEMA_RISPOSTA_DATA_QUALITY,
    Agente,
    FonteModifica,
    RispostaDataQuality,
    StatoDuplicato,
    StatoEsecuzione,
    StatoModifica,
)
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import (
    SoggettoDettaglio,
    StatoSoggetto,
    StatoValidazione,
    TipoSoggetto,
)

log = logging.getLogger("crm.agenti_ia")

AGENTE = Agente.DATA_QUALITY_ANAGRAFICHE.value
MODULO = "anagrafiche"
SOGLIA_CERTEZZA = 80  # l'IA propone solo sopra questa soglia (decisione del 04/12/2026)
SOGLIA_NON_DUPLICATO = 20  # sotto questa certezza l'IA esclude il possibile doppione
MOTIVI_DA_VALUTARE_SEMPRE = ("stesso telefono", "stessa email")  # l'IA non può escluderli (decisione del 25/12/2026)
CAMPI_PROPONIBILI_IA = {"ragione_sociale", "nome", "cognome"}  # mai dati fiscali
MAX_NOTA = 1000
PARTITA_IVA_MANCANTE = "Partita IVA mancante"
CODICE_FISCALE_MANCANTE = "Codice fiscale mancante"

ISTRUZIONI = """Sei l'agente responsabile della qualità dei dati del modulo Anagrafiche di un CRM italiano.
Ricevi una scheda cliente/fornitore, l'esito della verifica della partita IVA su VIES e un elenco di
possibili doppioni trovati dal programma. Valuta solo i casi dubbi che ti vengono indicati.
Regole:
1. Non inventare mai dati fiscali: non proporre partita IVA, codice fiscale, codice SDI o PEC.
2. Puoi proporre solo ragione_sociale, nome o cognome, e solo se i dati ricevuti lo giustificano
   (es. ragione sociale ufficiale restituita da VIES). Indica sempre una certezza da 0 a 100.
3. Per ogni possibile doppione indica la certezza (0-100) che sia la stessa persona o azienda.
4. Se qualcosa è dubbio, usa esito "richiede_revisione" e spiega il motivo in italiano, in modo breve.
5. Partita IVA, codice fiscale, codice SDI e PEC non sono obbligatori: se mancano non è un problema e
   non è un motivo per "richiede_revisione".
Rispondi solo con il JSON richiesto."""


def _adesso() -> datetime:
    return datetime.now(UTC)


def _denominazione(s) -> str:
    return s.denominazione or str(s.id)


class _Lavoro:
    """Stato di un'esecuzione mentre l'agente lavora."""

    def __init__(self, sessione: Session, esecuzione: Esecuzione, soggetto: SoggettoDettaglio, autore: uuid.UUID):
        self.sessione = sessione
        self.esecuzione = esecuzione
        self.soggetto = soggetto
        self.autore = autore
        self.righe_log: list[str] = []
        self.problemi: list[str] = []
        self.dubbi: list[str] = []
        self.modello_usato = False

    def annota(self, testo: str) -> None:
        self.righe_log.append(testo)

    def problema(self, testo: str) -> None:
        self.problemi.append(testo)
        self.annota(f"Problema: {testo}")

    def modifica(self, campo: str, prima, nuovo, fonte: FonteModifica, stato: StatoModifica, certezza=None) -> Modifica:
        m = Modifica(
            aia_mod_id=uuid.uuid4(),
            aia_mod_aia_ese_id=self.esecuzione.aia_ese_id,
            aia_mod_campo=f"ana_sog_{campo}",
            aia_mod_valore_prima=prima,
            aia_mod_valore_nuovo=nuovo,
            aia_mod_fonte=fonte.value,
            aia_mod_certezza=certezza,
            aia_mod_stato=stato.value,
            aia_mod_creato_da=self.autore,
            aia_mod_modificato_da=self.autore,
        )
        self.sessione.add(m)
        self.sessione.flush()
        return m

    def duplicato(self, simile_id: uuid.UUID, motivo: str, punteggio: int, certo: bool) -> Duplicato:
        d = Duplicato(
            aia_dup_id=uuid.uuid4(),
            aia_dup_aia_ese_id=self.esecuzione.aia_ese_id,
            aia_dup_riferimento_id=self.soggetto.id,
            aia_dup_simile_riferimento_id=simile_id,
            aia_dup_motivo=motivo,
            aia_dup_punteggio=punteggio,
            aia_dup_certo=certo,
            aia_dup_stato=StatoDuplicato.DA_VALUTARE.value,
            aia_dup_creato_da=self.autore,
            aia_dup_modificato_da=self.autore,
        )
        self.sessione.add(d)
        self.sessione.flush()
        return d


# ---------------------------------------------------------------------
# Passi dell'agente
# ---------------------------------------------------------------------


def _controlli_formali(lav: _Lavoro) -> bool:
    """Passo 1. Restituisce True se la partita IVA è formalmente valida (serve per VIES)."""
    s = lav.soggetto
    piva_ok = False
    if s.tipo == TipoSoggetto.AZIENDA:
        if not s.ragione_sociale:
            lav.problema("Ragione sociale mancante")
        if not s.partita_iva:
            lav.annota(PARTITA_IVA_MANCANTE)  # non obbligatoria (decisione del 23/12/2026)
        elif not controlli.partita_iva_valida(s.partita_iva):
            lav.problema(f"Partita IVA non valida (cifra di controllo errata): {s.partita_iva}")
        else:
            piva_ok = True
            lav.annota("Partita IVA formalmente corretta")
    else:
        if not (s.nome and s.cognome):
            lav.problema("Nome o cognome mancante")
        if not s.codice_fiscale:
            lav.annota(CODICE_FISCALE_MANCANTE)  # non obbligatorio (decisione del 23/12/2026)
    if s.codice_fiscale:
        if controlli.codice_fiscale_valido(s.codice_fiscale):
            lav.annota("Codice fiscale formalmente corretto")
        else:
            lav.problema(f"Codice fiscale non valido: {s.codice_fiscale}")
    if s.codice_sdi and not controlli.codice_sdi_valido(s.codice_sdi):
        lav.problema(f"Codice SDI non valido (servono 7 caratteri): {s.codice_sdi}")
    if s.pec and not controlli.email_valida(s.pec):
        lav.problema(f"PEC non valida: {s.pec}")
    return piva_ok


def _duplicati(lav: _Lavoro) -> tuple[uuid.UUID | None, list[tuple[Duplicato, object]]]:
    """Passo 2. Restituisce (scheda originale se c'è un duplicato certo, duplicati dubbi)."""
    s = lav.soggetto
    trovati = anagrafiche.cerca_possibili_duplicati(lav.sessione, s.id)
    originale = None
    dubbi = []
    for p in trovati:
        certo = p.punteggio >= 1.0 and any(m in ("stessa partita IVA", "stesso codice fiscale") for m in p.motivi)
        d = lav.duplicato(p.soggetto.id, ", ".join(p.motivi), round(p.punteggio * 100), certo)
        if certo:
            # La scheda più recente è il doppione della più vecchia.
            piu_vecchia = (p.soggetto.creato_il, str(p.soggetto.id)) < (s.creato_il, str(s.id))
            if piu_vecchia and originale is None:
                originale = p.soggetto.id
                lav.annota(f"Duplicato certo di «{_denominazione(p.soggetto)}» ({', '.join(p.motivi)})")
            elif not piu_vecchia:
                lav.annota(f"«{_denominazione(p.soggetto)}» è un doppione più recente di questa scheda")
        else:
            dubbi.append((d, p.soggetto))
            lav.annota(f"Possibile doppione da valutare: «{_denominazione(p.soggetto)}» ({', '.join(p.motivi)})")
    return originale, dubbi


def _vies(lav: _Lavoro) -> dict | None:
    """Passo 3. Verifica della P.IVA su VIES; compila la ragione sociale se è vuota."""
    s = lav.soggetto
    piva = controlli.solo_cifre_partita_iva(s.partita_iva)
    try:
        esito = core.dati_aziendali().verifica_partita_iva(piva, "IT")
    except core.ServizioNonDisponibile:
        lav.problema("P.IVA non verificabile ora (servizio VIES non disponibile)")
        return None
    except Exception as e:  # noqa: BLE001 - un errore del servizio esterno non blocca l'agente
        log.warning("VIES non raggiungibile: %s", e)
        lav.problema("P.IVA non verificabile ora (VIES non risponde)")
        return None
    risultato = esito.model_dump(mode="json")
    if not esito.valida:
        lav.problema("Partita IVA non attiva secondo VIES")
        return risultato
    lav.annota("Partita IVA attiva su VIES")
    if esito.nome:
        if not s.ragione_sociale:
            compilati = anagrafiche.compila_campi_vuoti(lav.sessione, s.id, {"ragione_sociale": esito.nome}, lav.autore)
            if "ragione_sociale" in compilati:
                scritta = anagrafiche.get_soggetto(lav.sessione, s.id).ragione_sociale  # valore come salvato
                lav.modifica("ragione_sociale", None, scritta, FonteModifica.VIES, StatoModifica.APPLICATA)
                lav.annota(f"Ragione sociale compilata da VIES: {scritta}")
        elif controlli.nome_confrontabile(esito.nome) != controlli.nome_confrontabile(s.ragione_sociale):
            lav.dubbi.append(f"La ragione sociale «{s.ragione_sociale}» è diversa da quella su VIES «{esito.nome}»")
            lav.annota("Ragione sociale diversa da quella su VIES: caso dubbio per l'IA")
    return risultato


def _modello(lav: _Lavoro, vies: dict | None, dubbi_dup: list[tuple[Duplicato, object]]) -> RispostaDataQuality | None:
    """Passo 4. Chiama il modello IA solo per i casi dubbi."""
    s = lav.soggetto
    dati = {
        "scheda": s.model_dump(mode="json", include={
            "id", "tipo", "ragione_sociale", "nome", "cognome", "partita_iva", "codice_fiscale", "codice_sdi", "pec",
        }),
        "email": [r.valore for r in s.recapiti if r.tipo == "email"],
        "vies": vies,
        "casi_dubbi": lav.dubbi,
        "possibili_doppioni": [
            {"soggetto_id": str(altro.id), "denominazione": altro.denominazione, "partita_iva": altro.partita_iva,
             "codice_fiscale": altro.codice_fiscale, "motivo": d.aia_dup_motivo}
            for d, altro in dubbi_dup
        ],
    }
    try:
        risposta = core.modello_ia().genera_json(ISTRUZIONI, json.dumps(dati, ensure_ascii=False), SCHEMA_RISPOSTA_DATA_QUALITY)
        lav.modello_usato = True
        return RispostaDataQuality.model_validate(risposta)
    except core.ServizioNonDisponibile:
        lav.problema("Servizio IA non disponibile: i casi dubbi vanno controllati a mano")
    except (ErroreModelloIA, ValidationError) as e:
        log.warning("Risposta del modello IA non valida: %s", e)
        lav.problema("Risposta del modello IA non valida: i casi dubbi vanno controllati a mano")
    except Exception as e:  # noqa: BLE001
        log.warning("Modello IA non raggiungibile: %s", e)
        lav.problema("Modello IA non raggiungibile: i casi dubbi vanno controllati a mano")
    return None


def _applica_risposta(lav: _Lavoro, r: RispostaDataQuality, dubbi_dup: list[tuple[Duplicato, object]]) -> None:
    s = lav.soggetto
    for p in r.proposte:
        if p.campo not in CAMPI_PROPONIBILI_IA:
            lav.annota(f"Proposta IA scartata: il campo {p.campo} non si può proporre")
            continue
        attuale = getattr(s, p.campo)
        if attuale == p.valore:
            continue
        if p.certezza <= SOGLIA_CERTEZZA:
            lav.annota(f"Proposta IA su {p.campo} scartata: certezza {p.certezza}% non sufficiente")
            continue
        lav.modifica(p.campo, attuale, p.valore, FonteModifica.IA, StatoModifica.DA_CONFERMARE, p.certezza)
        lav.problema(f"Proposta da confermare su {p.campo}: «{p.valore}» ({p.spiegazione or 'certezza ' + str(p.certezza) + '%'})")

    giudizi = {str(g.soggetto_id): g for g in r.duplicati}
    for d, altro in dubbi_dup:
        g = giudizi.get(str(altro.id))
        if g is None:
            lav.problema(f"Possibile doppione di «{_denominazione(altro)}» da valutare")
            continue
        escludibile = not any(m in d.aia_dup_motivo for m in MOTIVI_DA_VALUTARE_SEMPRE)
        d.aia_dup_punteggio = g.certezza
        d.aia_dup_motivo = f"{d.aia_dup_motivo}; IA: {g.motivo}" if g.motivo else d.aia_dup_motivo
        if g.certezza > SOGLIA_CERTEZZA:
            lav.problema(f"Probabile doppione di «{_denominazione(altro)}» (certezza {g.certezza}%)")
        elif g.certezza < SOGLIA_NON_DUPLICATO and escludibile:
            d.aia_dup_stato = StatoDuplicato.ESCLUSO.value
            d.aia_dup_decisore_cor_ute_id = lav.autore
            lav.annota(f"«{_denominazione(altro)}» non è un doppione secondo l'IA (certezza {g.certezza}%)")
        else:
            lav.problema(f"Possibile doppione di «{_denominazione(altro)}» da valutare (certezza {g.certezza}%)")

    if lav.dubbi and not (r.esito == "verificato" and r.certezza_esito > SOGLIA_CERTEZZA):
        lav.problema(r.motivo or "Caso dubbio da controllare")
    elif r.esito == "richiede_revisione":
        lav.problema(r.motivo)
    lav.sessione.flush()


# ---------------------------------------------------------------------
# Esecuzione
# ---------------------------------------------------------------------


def esegui(sessione: Session, soggetto_id: uuid.UUID, origine: str) -> Esecuzione | None:
    """Esegue l'agente su un soggetto. Restituisce None se il soggetto non esiste o è archiviato."""
    inizio = time.monotonic()
    s = anagrafiche.get_soggetto(sessione, soggetto_id)
    if s is None or s.stato == StatoSoggetto.ARCHIVIATO:
        return None
    autore = core.utente_tecnico(sessione, "agente_ia")
    ese = Esecuzione(
        aia_ese_id=uuid.uuid4(),
        aia_ese_agente=AGENTE,
        aia_ese_modulo=MODULO,
        aia_ese_riferimento_id=s.id,
        aia_ese_stato=StatoEsecuzione.IN_CORSO.value,
        aia_ese_ingresso={"origine": origine, "soggetto": s.model_dump(mode="json")},
        aia_ese_creato_da=autore,
        aia_ese_modificato_da=autore,
    )
    sessione.add(ese)
    sessione.flush()
    lav = _Lavoro(sessione, ese, s, autore)
    lav.annota(f"Avvio ({origine}) su «{_denominazione(s)}»")

    piva_ok = _controlli_formali(lav)
    originale, dubbi_dup = _duplicati(lav)
    risposta = None
    vies = None
    if originale is not None:
        esito = StatoValidazione.DUPLICATO_RILEVATO
        nota = next(r for r in lav.righe_log if r.startswith("Duplicato certo"))
    else:
        if piva_ok:
            vies = _vies(lav)
        if lav.dubbi or dubbi_dup:
            risposta = _modello(lav, vies, dubbi_dup)
            if risposta is not None:
                _applica_risposta(lav, risposta, dubbi_dup)
            else:
                for _d, altro in dubbi_dup:
                    lav.problema(f"Possibile doppione di «{_denominazione(altro)}» da valutare")
                lav.problemi.extend(lav.dubbi)
        if lav.problemi:
            esito = StatoValidazione.RICHIEDE_REVISIONE
            nota = "; ".join(dict.fromkeys(lav.problemi))
        else:
            esito = StatoValidazione.VERIFICATO
            nota = "Controlli superati"
            lav.annota("Nessun problema trovato")

    anagrafiche.imposta_stato_validazione(sessione, s.id, esito, nota[:MAX_NOTA], autore, originale)
    lav.annota(f"Esito: {esito.value}")

    ese.aia_ese_stato = StatoEsecuzione.COMPLETATA.value
    ese.aia_ese_esito = esito.value
    ese.aia_ese_log = "\n".join(lav.righe_log)
    ese.aia_ese_uscita = {
        "esito": esito.value,
        "nota": nota[:MAX_NOTA],
        "duplicato_di_id": str(originale) if originale else None,
        "vies": vies,
        "risposta_ia": risposta.model_dump(mode="json") if risposta else None,
    }
    ese.aia_ese_modello = "core.modello_ia" if lav.modello_usato else None
    ese.aia_ese_durata_ms = int((time.monotonic() - inizio) * 1000)
    sessione.flush()
    core.eventi.pubblica(sessione, events.ESECUZIONE_COMPLETATA, {
        "esecuzione_id": ese.aia_ese_id, "agente": AGENTE, "modulo": MODULO,
        "riferimento_id": s.id, "esito": esito.value,
    })
    return ese
