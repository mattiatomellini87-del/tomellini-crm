"""Collegamento al modello IA, Claude di Anthropic (specifica 07, §4.10): implementa core.modello_ia.

- Risposta sempre a schema JSON fisso (structured outputs) e ricontrollata qui: fuori schema è un errore.
- Se il modello rifiuta, Anthropic passa la richiesta al modello di riserva (server-side fallback).
- Se il servizio non risponde, 2 nuovi tentativi a pochi secondi; poi l'errore torna a chi ha chiesto.
- Ogni chiamata si registra in integrazioni.richieste_ia (modulo, modello, token, costo, durata, esito):
  il testo inviato, i file e la risposta NON si salvano.
"""

import base64
import hashlib
import io
import json
import logging
import os
import sys
import time
from collections.abc import Callable
from decimal import Decimal

import anthropic
from PIL import Image, ImageOps

from app.core.db import nuova_sessione
from app.core.schemas import (
    FORMATI_DOCUMENTI_IA,
    FORMATI_IMMAGINE_IA,
    DocumentoIA,
    ErroreModelloIA,
)
from app.modules.integrazioni import pdf, repository
from app.modules.integrazioni.models import RichiestaIA

log = logging.getLogger("crm.integrazioni.modello_ia")

MODELLO_PREDEFINITO = "claude-opus-5-5"
BETA_MODELLO_DI_RISERVA = "server-side-fallback-2026-07-01"
MAX_TOKEN_USCITA = 16_000
TIMEOUT_SECONDI = 600
TENTATIVI = 3  # il primo + 2 nuovi tentativi
ATTESE_TRA_TENTATIVI = (2.0, 5.0)

# Limiti del modello (documentazione Anthropic).
LATO_MAX_IMMAGINE = 2576  # pixel sul lato lungo
BYTE_MAX_IMMAGINE = 5 * 1024 * 1024
BYTE_MAX_RICHIESTA = 32 * 1024 * 1024  # file codificati in base64
PAGINE_MAX = 600

# Dollari per milione di token (entrata, uscita), listino Anthropic. Modello assente: costo non stimato.
PREZZI = {
    "claude-fable-5-2": (Decimal("8"), Decimal("40")),
    "claude-opus-5-5": (Decimal("4"), Decimal("20")),
    "claude-sonnet-5-5": (Decimal("2"), Decimal("10")),
    "claude-haiku-5-5": (Decimal("0.10"), Decimal("0.50")),
}

ERRORI_DA_RIPROVARE = {408, 409, 429}


class StatoRichiesta:
    COMPLETATA = "completata"
    RIFIUTATA = "rifiutata"
    ERRORE = "errore"


# ---------------------------------------------------------------------------
# Controllo della risposta contro lo schema (le parti di JSON Schema usate dai moduli)
# ---------------------------------------------------------------------------

_TIPI = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, int | float) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "null": lambda v: v is None,
}


def _risolvi(schema: dict, radice: dict) -> dict:
    while "$ref" in schema:
        rif = schema["$ref"]
        if not rif.startswith("#/"):
            raise ErroreModelloIA(f"schema non supportato: riferimento {rif}")
        nodo = radice
        for parte in rif[2:].split("/"):
            nodo = nodo[parte]
        schema = nodo
    return schema


def errori_schema(valore, schema: dict, radice: dict | None = None, percorso: str = "risposta") -> list[str]:
    """Differenze tra `valore` e `schema` (vuota se il valore è conforme)."""
    radice = schema if radice is None else radice
    schema = _risolvi(schema, radice)
    for chiave in ("anyOf", "oneOf"):
        if chiave in schema:
            if not any(not errori_schema(valore, s, radice, percorso) for s in schema[chiave]):
                return [f"{percorso}: nessuna alternativa ammessa corrisponde"]
    for s in schema.get("allOf", []):
        errori = errori_schema(valore, s, radice, percorso)
        if errori:
            return errori
    if "const" in schema and valore != schema["const"]:
        return [f"{percorso}: valore diverso da {schema['const']!r}"]
    if "enum" in schema and valore not in schema["enum"]:
        return [f"{percorso}: valore {valore!r} non ammesso"]
    tipo = schema.get("type")
    if tipo is not None:
        tipi = tipo if isinstance(tipo, list) else [tipo]
        if not any(_TIPI.get(t, lambda v: True)(valore) for t in tipi):
            return [f"{percorso}: atteso {'/'.join(tipi)}"]
    errori: list[str] = []
    if isinstance(valore, dict):
        proprieta = schema.get("properties", {})
        for nome in schema.get("required", []):
            if nome not in valore:
                errori.append(f"{percorso}.{nome}: manca")
        extra = schema.get("additionalProperties", True)
        for nome, v in valore.items():
            if nome in proprieta:
                errori += errori_schema(v, proprieta[nome], radice, f"{percorso}.{nome}")
            elif extra is False:
                errori.append(f"{percorso}.{nome}: campo non previsto")
            elif isinstance(extra, dict):
                errori += errori_schema(v, extra, radice, f"{percorso}.{nome}")
    if isinstance(valore, list) and isinstance(schema.get("items"), dict):
        for i, v in enumerate(valore):
            errori += errori_schema(v, schema["items"], radice, f"{percorso}[{i}]")
    return errori


def nome_schema(schema: dict) -> str:
    """Il `title` dello schema, se c'è, altrimenti un'impronta breve (per riconoscere lo schema nel registro)."""
    titolo = schema.get("title")
    if isinstance(titolo, str) and titolo.strip():
        return titolo.strip()[:200]
    impronta = hashlib.sha256(json.dumps(schema, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return f"sha256:{impronta[:12]}"


# ---------------------------------------------------------------------------
# Preparazione di immagini e documenti (in memoria, niente si salva)
# ---------------------------------------------------------------------------


def prepara_immagine(dati: bytes, tipo_mime: str) -> tuple[bytes, str]:
    """L'immagine così com'è se il modello la accetta, altrimenti ridotta in JPEG. L'originale non cambia."""
    try:
        immagine = Image.open(io.BytesIO(dati))
        larghezza, altezza = immagine.size
    except (OSError, Image.DecompressionBombError) as e:
        raise ErroreModelloIA("immagine illeggibile") from e
    if max(larghezza, altezza) <= LATO_MAX_IMMAGINE and len(dati) <= BYTE_MAX_IMMAGINE:
        return dati, tipo_mime
    try:
        immagine.draft("RGB", (LATO_MAX_IMMAGINE, LATO_MAX_IMMAGINE))  # più veloce sulle foto JPEG grandi
        immagine = ImageOps.exif_transpose(immagine)  # foto dal telefono: si raddrizza prima di ridurre
        immagine.thumbnail((LATO_MAX_IMMAGINE, LATO_MAX_IMMAGINE))
        if immagine.mode not in ("RGB", "L"):
            sfondo = Image.new("RGB", immagine.size, "white")
            immagine = immagine.convert("RGBA")
            sfondo.paste(immagine, mask=immagine.getchannel("A"))
            immagine = sfondo
        for qualita in (85, 70, 55, 40):
            uscita = io.BytesIO()
            immagine.save(uscita, format="JPEG", quality=qualita, optimize=True)
            if uscita.tell() <= BYTE_MAX_IMMAGINE:
                return uscita.getvalue(), "image/jpeg"
    except (OSError, ValueError) as e:
        raise ErroreModelloIA("immagine illeggibile") from e
    raise ErroreModelloIA("immagine troppo grande anche dopo la riduzione")


def _blocco_immagine(dati: bytes, tipo_mime: str) -> dict:
    dati, tipo_mime = prepara_immagine(dati, tipo_mime)
    return {
        "type": "image",
        "source": {"type": "base64", "media_type": tipo_mime, "data": base64.b64encode(dati).decode("ascii")},
    }


def _blocchi_documenti(documenti: list[DocumentoIA]) -> tuple[list[dict], int]:
    """Blocchi da inviare e totale in byte (base64). Formati e limiti si controllano prima di chiamare il modello."""
    if not documenti:
        raise ErroreModelloIA("nessun documento da leggere")
    blocchi: list[dict] = []
    pagine = 0
    for numero, documento in enumerate(documenti, start=1):
        if documento.tipo_mime not in FORMATI_DOCUMENTI_IA:
            raise ErroreModelloIA(f"formato non supportato: {documento.tipo_mime} ({documento.nome or numero})")
        etichetta = f"Documento {numero}" + (f": {documento.nome}" if documento.nome else "")
        blocchi.append({"type": "text", "text": etichetta})
        if documento.tipo_mime == "application/pdf":
            try:
                pagine += pdf.conta_pagine(documento.contenuto)
            except ValueError as e:
                raise ErroreModelloIA(f"PDF illeggibile: {documento.nome or numero}") from e
            blocco = {
                "type": "document",
                "source": {
                    "type": "base64",
                    "media_type": "application/pdf",
                    "data": base64.b64encode(documento.contenuto).decode("ascii"),
                },
            }
            if documento.nome:
                blocco["title"] = documento.nome[:500]
            blocchi.append(blocco)
        else:
            blocchi.append(_blocco_immagine(documento.contenuto, documento.tipo_mime))
    if pagine > PAGINE_MAX:
        raise ErroreModelloIA(f"troppe pagine: {pagine}, il massimo per una richiesta è {PAGINE_MAX}")
    totale = sum(len(b["source"]["data"]) for b in blocchi if "source" in b)
    if totale > BYTE_MAX_RICHIESTA:
        mb = totale / 1024 / 1024
        raise ErroreModelloIA(f"documenti troppo grandi: {mb:.1f} MB, il massimo per una richiesta è circa 32 MB")
    return blocchi, totale


# ---------------------------------------------------------------------------
# Registro delle chiamate
# ---------------------------------------------------------------------------


def modulo_chiamante() -> str:
    """Il modulo che ha chiesto la chiamata, ricavato dal codice chiamante (es. "cantieri")."""
    frame = sys._getframe(1)
    while frame is not None:
        nome = frame.f_globals.get("__name__", "")
        if nome.startswith("app.modules.") and not nome.startswith("app.modules.integrazioni"):
            return nome.split(".")[2]
        frame = frame.f_back
    return "sconosciuto"


def costo_stimato(modello: str | None, token_entrata: int | None, token_uscita: int | None) -> Decimal | None:
    if not modello or token_entrata is None or token_uscita is None:
        return None
    for prefisso, (entrata, uscita) in PREZZI.items():
        if modello.startswith(prefisso):
            return ((entrata * token_entrata + uscita * token_uscita) / Decimal(1_000_000)).quantize(Decimal("0.000001"))
    return None


def _registra(**campi) -> None:
    """Scrive la riga in una sessione sua: resta anche se chi ha chiesto annulla la propria transazione."""
    try:
        sessione = nuova_sessione()
        try:
            repository.aggiungi_richiesta_ia(sessione, RichiestaIA(**campi))
            sessione.commit()
        finally:
            sessione.close()
    except Exception:  # noqa: BLE001 - il registro non deve mai far fallire la chiamata
        log.exception("Registrazione della richiesta al modello IA non riuscita")


# ---------------------------------------------------------------------------
# Implementazione di core.modello_ia
# ---------------------------------------------------------------------------


class ModelloClaude:
    """core.modello_ia con Claude di Anthropic."""

    def __init__(
        self,
        client,
        modello: str = MODELLO_PREDEFINITO,
        attesa: Callable[[float], None] = time.sleep,
    ):
        self._client = client
        self._modello = modello
        self._attesa = attesa

    @classmethod
    def da_ambiente(cls) -> "ModelloClaude":
        """Chiave e modello dalle variabili d'ambiente di Railway (INT_IA_CHIAVE, INT_IA_MODELLO)."""
        client = anthropic.Anthropic(
            api_key=os.environ["INT_IA_CHIAVE"], max_retries=0, timeout=TIMEOUT_SECONDI
        )
        return cls(client, os.environ.get("INT_IA_MODELLO") or MODELLO_PREDEFINITO)

    # --- interfaccia del Core ---

    def genera_json(self, istruzioni: str, testo: str, schema: dict) -> dict:
        return self._chiama(istruzioni, [{"type": "text", "text": testo}], schema, "testo")

    def genera_json_da_immagine(self, istruzioni: str, immagine: bytes, tipo_mime: str, schema: dict) -> dict:
        if tipo_mime not in FORMATI_IMMAGINE_IA:
            raise ErroreModelloIA("formato non supportato")
        return self._chiama(istruzioni, [_blocco_immagine(immagine, tipo_mime)], schema, "immagine")

    def genera_json_da_documenti(self, istruzioni: str, documenti: list[DocumentoIA], schema: dict) -> dict:
        blocchi, _ = _blocchi_documenti(documenti)
        return self._chiama(istruzioni, blocchi, schema, "documenti")

    # --- chiamata comune ---

    def _chiama(self, istruzioni: str, contenuto: list[dict], schema: dict, tipo_dato: str) -> dict:
        registro = {
            "int_ria_modulo_origine": modulo_chiamante(),
            "int_ria_schema": nome_schema(schema),
            "int_ria_tipo_dato": tipo_dato,
        }
        inizio = time.monotonic()
        tentativi = 0

        def chiudi(stato: str, errore: str | None = None, risposta=None) -> None:
            usage = getattr(risposta, "usage", None)
            entrata = None
            uscita = None
            if usage is not None:
                entrata = (usage.input_tokens or 0) + (getattr(usage, "cache_creation_input_tokens", None) or 0) + (
                    getattr(usage, "cache_read_input_tokens", None) or 0
                )
                uscita = usage.output_tokens
            modello = getattr(risposta, "model", None) or self._modello
            _registra(
                **registro,
                int_ria_modello=modello,
                int_ria_token_entrata=entrata,
                int_ria_token_uscita=uscita,
                int_ria_costo_stimato=costo_stimato(modello, entrata, uscita),
                int_ria_durata_ms=int((time.monotonic() - inizio) * 1000),
                int_ria_stato=stato,
                int_ria_tentativi=tentativi,
                int_ria_errore=errore,
            )

        schema_api = anthropic.transform_schema(schema)
        risposta = None
        while True:
            tentativi += 1
            try:
                risposta = self._client.beta.messages.create(
                    model=self._modello,
                    max_tokens=MAX_TOKEN_USCITA,
                    system=istruzioni,
                    messages=[{"role": "user", "content": contenuto}],
                    output_config={"format": {"type": "json_schema", "schema": schema_api}},
                    betas=[BETA_MODELLO_DI_RISERVA],
                    fallbacks="default",
                )
                break
            except anthropic.APIStatusError as e:
                da_riprovare = e.status_code in ERRORI_DA_RIPROVARE or e.status_code >= 500
                messaggio = f"il servizio del modello ha risposto con errore {e.status_code}"
            except anthropic.APIConnectionError:
                da_riprovare = True
                messaggio = "il servizio del modello non risponde"
            if not da_riprovare or tentativi >= TENTATIVI:
                chiudi(StatoRichiesta.ERRORE, messaggio)
                raise ErroreModelloIA(messaggio)
            self._attesa(ATTESE_TRA_TENTATIVI[min(tentativi - 1, len(ATTESE_TRA_TENTATIVI) - 1)])

        if risposta.stop_reason == "refusal":
            messaggio = "richiesta rifiutata dal modello (anche dal modello di riserva)"
            chiudi(StatoRichiesta.RIFIUTATA, messaggio, risposta)
            raise ErroreModelloIA(messaggio)
        if risposta.stop_reason == "max_tokens":
            messaggio = "risposta interrotta: troppo lunga"
            chiudi(StatoRichiesta.ERRORE, messaggio, risposta)
            raise ErroreModelloIA(messaggio)

        # Il testo della risposta finale: se è intervenuto il modello di riserva, conta solo quello che segue.
        parti: list[str] = []
        for blocco in risposta.content:
            if blocco.type == "fallback":
                parti = []
            elif blocco.type == "text":
                parti.append(blocco.text)
        try:
            valore = json.loads("".join(parti))
        except ValueError:
            messaggio = "risposta del modello non in formato JSON"
            chiudi(StatoRichiesta.ERRORE, messaggio, risposta)
            raise ErroreModelloIA(messaggio) from None
        errori = errori_schema(valore, schema)
        if errori:
            messaggio = "risposta fuori schema: " + "; ".join(errori[:5])
            chiudi(StatoRichiesta.ERRORE, messaggio, risposta)
            raise ErroreModelloIA(messaggio)
        if not isinstance(valore, dict):
            messaggio = "risposta fuori schema: atteso un oggetto JSON"
            chiudi(StatoRichiesta.ERRORE, messaggio, risposta)
            raise ErroreModelloIA(messaggio)
        chiudi(StatoRichiesta.COMPLETATA, None, risposta)
        return valore
