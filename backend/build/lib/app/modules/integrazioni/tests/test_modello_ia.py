"""Test del collegamento al modello IA con un client Anthropic finto (nessuna chiamata esterna)."""

import io
import json
from decimal import Decimal
from types import SimpleNamespace

import anthropic
import httpx
import pytest
from PIL import Image

from app.core.db import nuova_sessione
from app.core.schemas import DocumentoIA, ErroreModelloIA, LivelloIA, UsoIA
from app.modules.integrazioni import modello_ia, repository
from app.modules.integrazioni.modello_ia import ModelloClaude, errori_schema

SCHEMA = {
    "title": "Prova",
    "type": "object",
    "properties": {"totale": {"type": "number"}, "nota": {"anyOf": [{"type": "string"}, {"type": "null"}]}},
    "required": ["totale"],
    "additionalProperties": False,
}


def _risposta(testo: str, stop_reason: str = "end_turn", model: str = "claude-opus-5-5", blocchi=None):
    contenuto = blocchi if blocchi is not None else [SimpleNamespace(type="text", text=testo)]
    return SimpleNamespace(
        content=contenuto,
        stop_reason=stop_reason,
        model=model,
        usage=SimpleNamespace(
            input_tokens=1000, output_tokens=200, cache_creation_input_tokens=None, cache_read_input_tokens=None
        ),
    )


class ClientFinto:
    """Risponde in ordine con le risposte (o eccezioni) preparate dal test e ricorda le richieste."""

    def __init__(self, *risposte):
        self.risposte = list(risposte)
        self.richieste: list[dict] = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.richieste.append(kwargs)
        r = self.risposte.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def _errore_http(stato: int) -> anthropic.APIStatusError:
    richiesta = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    return anthropic.APIStatusError("errore", response=httpx.Response(stato, request=richiesta), body=None)


def _modello(*risposte) -> tuple[ModelloClaude, ClientFinto, list[float]]:
    client = ClientFinto(*risposte)
    attese: list[float] = []
    return ModelloClaude(client, "claude-opus-5-5", attesa=attese.append), client, attese


def _registro():
    s = nuova_sessione()
    try:
        return repository.richieste_ia(s)
    finally:
        s.close()


def test_genera_json_registra_la_chiamata_senza_testo_ne_risposta():
    modello, client, _ = _modello(_risposta('{"totale": 12.5, "nota": null}'))
    assert modello.genera_json("istruzioni", "dati di prova", SCHEMA) == {"totale": 12.5, "nota": None}

    richiesta = client.richieste[0]
    assert richiesta["model"] == "claude-opus-5-5"
    assert richiesta["system"] == [{"type": "text", "text": "istruzioni", "cache_control": {"type": "ephemeral"}}]
    assert richiesta["output_config"]["effort"] == "low"
    assert richiesta["fallbacks"] == "default"
    assert "server-side-fallback-2026-07-01" in richiesta["betas"]
    assert richiesta["output_config"]["format"]["type"] == "json_schema"

    [riga] = _registro()
    assert riga.int_ria_stato == "completata"
    assert riga.int_ria_tipo_dato == "testo"
    assert riga.int_ria_schema == "Prova"
    assert riga.int_ria_modulo_origine == "sconosciuto"  # chiamato dai test, non da un modulo
    assert riga.int_ria_token_entrata == 1000 and riga.int_ria_token_uscita == 200
    assert riga.int_ria_costo_stimato == Decimal("0.008000")  # 1000 × 4 $ + 200 × 20 $ per milione
    assert riga.int_ria_tentativi == 1
    valori = [str(v) for v in vars(riga).values()]
    assert not any("dati di prova" in v or "12.5" in v for v in valori)


def test_rifiuto_anche_del_modello_di_riserva():
    modello, _, _ = _modello(_risposta("", stop_reason="refusal"))
    with pytest.raises(ErroreModelloIA, match="rifiutata"):
        modello.genera_json("istruzioni", "testo", SCHEMA)
    assert _registro()[0].int_ria_stato == "rifiutata"


def test_modello_di_riserva_conta_solo_la_sua_risposta():
    blocchi = [
        SimpleNamespace(type="text", text='{"tot'),
        SimpleNamespace(type="fallback"),
        SimpleNamespace(type="text", text='{"totale": 3}'),
    ]
    modello, _, _ = _modello(_risposta("", model="claude-sonnet-5-5", blocchi=blocchi))
    assert modello.genera_json("istruzioni", "testo", SCHEMA) == {"totale": 3}
    riga = _registro()[0]
    assert riga.int_ria_modello == "claude-sonnet-5-5"
    assert riga.int_ria_costo_stimato == Decimal("0.004000")


def test_riprova_due_volte_poi_errore_a_chi_chiede():
    modello, client, attese = _modello(_errore_http(529), anthropic.APIConnectionError(request=None), _errore_http(500))
    with pytest.raises(ErroreModelloIA, match="errore 500"):
        modello.genera_json("istruzioni", "testo", SCHEMA)
    assert len(client.richieste) == 3
    assert attese == [2.0, 5.0]
    riga = _registro()[0]
    assert riga.int_ria_stato == "errore" and riga.int_ria_tentativi == 3


def test_riprova_e_riesce():
    modello, _, _ = _modello(_errore_http(429), _risposta('{"totale": 1}'))
    assert modello.genera_json("istruzioni", "testo", SCHEMA) == {"totale": 1}
    assert _registro()[0].int_ria_tentativi == 2


def test_errore_della_richiesta_non_si_riprova():
    modello, client, _ = _modello(_errore_http(400))
    with pytest.raises(ErroreModelloIA):
        modello.genera_json("istruzioni", "testo", SCHEMA)
    assert len(client.richieste) == 1


@pytest.mark.parametrize("testo", ['{"totale": "dodici"}', '{"nota": "x"}', '{"totale": 1, "extra": 2}', "non json"])
def test_risposta_fuori_schema_e_un_errore(testo):
    modello, _, _ = _modello(_risposta(testo))
    with pytest.raises(ErroreModelloIA):
        modello.genera_json("istruzioni", "testo", SCHEMA)
    assert _registro()[0].int_ria_stato == "errore"


def test_schema_pydantic_con_riferimenti():
    schema = {
        "$defs": {"Pagamento": {"enum": ["contanti", "carta"], "type": "string"}},
        "properties": {"pagamento": {"anyOf": [{"$ref": "#/$defs/Pagamento"}, {"type": "null"}], "default": None}},
        "type": "object",
    }
    assert errori_schema({"pagamento": "carta"}, schema) == []
    assert errori_schema({"pagamento": None}, schema) == []
    assert errori_schema({"pagamento": "assegno"}, schema)


def _jpeg(larghezza: int, altezza: int) -> bytes:
    uscita = io.BytesIO()
    Image.new("RGB", (larghezza, altezza), "white").save(uscita, format="JPEG")
    return uscita.getvalue()


def test_immagine_grande_ridotta_in_memoria():
    modello, client, _ = _modello(_risposta('{"totale": 2}'))
    originale = _jpeg(4000, 3000)
    assert modello.genera_json_da_immagine("leggi", originale, "image/jpeg", SCHEMA) == {"totale": 2}
    [blocco] = client.richieste[0]["messages"][0]["content"]
    assert blocco["type"] == "image"
    import base64

    inviata = Image.open(io.BytesIO(base64.b64decode(blocco["source"]["data"])))
    assert max(inviata.size) == modello_ia.LATO_MAX_IMMAGINE
    assert _registro()[0].int_ria_tipo_dato == "immagine"


def test_immagine_formato_non_supportato():
    modello, client, _ = _modello()
    with pytest.raises(ErroreModelloIA, match="formato non supportato"):
        modello.genera_json_da_immagine("leggi", b"...", "image/heic", SCHEMA)
    assert client.richieste == []


def _pdf(pagine: int) -> bytes:
    uscita = io.BytesIO()
    immagini = [Image.new("RGB", (200, 300), "white") for _ in range(pagine)]
    immagini[0].save(uscita, format="PDF", save_all=True, append_images=immagini[1:])
    return uscita.getvalue()


def test_documenti_pdf_e_foto_nella_stessa_richiesta():
    modello, client, _ = _modello(_risposta('{"totale": 5}'))
    documenti = [
        DocumentoIA(contenuto=_pdf(3), tipo_mime="application/pdf", nome="disegno.pdf"),
        DocumentoIA(contenuto=_jpeg(100, 100), tipo_mime="image/jpeg", nome="foto.jpg"),
    ]
    assert modello.genera_json_da_documenti("leggi i disegni", documenti, SCHEMA) == {"totale": 5}
    tipi = [b["type"] for b in client.richieste[0]["messages"][0]["content"]]
    assert tipi == ["text", "document", "text", "image"]
    assert client.richieste[0]["messages"][0]["content"][1]["title"] == "disegno.pdf"
    assert _registro()[0].int_ria_tipo_dato == "documenti"


def test_documenti_limiti_controllati_prima_della_chiamata(monkeypatch):
    modello, client, _ = _modello()
    with pytest.raises(ErroreModelloIA, match="formato non supportato"):
        modello.genera_json_da_documenti("x", [DocumentoIA(contenuto=b"a", tipo_mime="text/plain")], SCHEMA)
    with pytest.raises(ErroreModelloIA, match="PDF illeggibile"):
        modello.genera_json_da_documenti("x", [DocumentoIA(contenuto=b"non pdf", tipo_mime="application/pdf")], SCHEMA)
    monkeypatch.setattr(modello_ia, "PAGINE_MAX", 2)
    with pytest.raises(ErroreModelloIA, match="troppe pagine"):
        modello.genera_json_da_documenti("x", [DocumentoIA(contenuto=_pdf(3), tipo_mime="application/pdf")], SCHEMA)
    monkeypatch.setattr(modello_ia, "BYTE_MAX_RICHIESTA", 10)
    with pytest.raises(ErroreModelloIA, match="troppo grandi"):
        modello.genera_json_da_documenti("x", [DocumentoIA(contenuto=_pdf(1), tipo_mime="application/pdf")], SCHEMA)
    assert client.richieste == []


def test_modulo_chiamante_dal_codice():
    ambiente = {"__name__": "app.modules.cantieri.service"}
    codice = compile("risultato = modulo_chiamante()", "<prova>", "exec")
    ambiente["modulo_chiamante"] = modello_ia.modulo_chiamante
    exec(codice, ambiente)
    assert ambiente["risultato"] == "cantieri"


def test_niente_chiave_niente_modello(monkeypatch):
    monkeypatch.delenv("INT_IA_CHIAVE", raising=False)
    import importlib

    from app.core import service as core
    from app.modules.integrazioni import events

    core._servizi.pop("modello_ia", None)
    importlib.reload(events)
    with pytest.raises(core.ServizioNonDisponibile):
        core.modello_ia()
    assert core.anteprima_documenti() is not None
    assert json.dumps(SCHEMA)  # schema di prova serializzabile


def test_modelli_predefiniti_sonnet_e_haiku():
    modello = ModelloClaude(ClientFinto())
    assert modello.modello_per(LivelloIA.STANDARD) == "claude-sonnet-5-5"
    assert modello.modello_per(LivelloIA.LEGGERO) == "claude-haiku-5-5"


def test_livello_leggero_usa_haiku_senza_modello_di_riserva_e_restituisce_il_consumo():
    client = ClientFinto(_risposta('{"totale": 1}', model="claude-haiku-5-5"))
    modello = ModelloClaude(client, "claude-sonnet-5-5")
    uso: list[UsoIA] = []
    assert modello.genera_json("istruzioni", "testo", SCHEMA, livello=LivelloIA.LEGGERO, uso=uso) == {"totale": 1}
    richiesta = client.richieste[0]
    assert richiesta["model"] == "claude-haiku-5-5"
    assert "fallbacks" not in richiesta and "betas" not in richiesta
    [u] = uso
    assert u.modello == "claude-haiku-5-5" and u.token_entrata == 1000 and u.token_uscita == 200
    assert u.costo_stimato == Decimal("0.000200")  # 1000 × 0,10 $ + 200 × 0,50 $ per milione
    assert _registro()[0].int_ria_costo_stimato == Decimal("0.000200")


def test_documenti_in_memoria_e_testo_variabile_dopo():
    risposta = _risposta('{"totale": 2}', model="claude-sonnet-5-5")
    risposta.usage = SimpleNamespace(
        input_tokens=500, output_tokens=100, cache_creation_input_tokens=0, cache_read_input_tokens=40_000
    )
    client = ClientFinto(risposta)
    modello = ModelloClaude(client, "claude-sonnet-5-5")
    uso: list[UsoIA] = []
    documenti = [DocumentoIA(contenuto=_jpeg(100, 100), tipo_mime="image/jpeg", nome="foto.jpg")]
    modello.genera_json_da_documenti("istruzioni", documenti, SCHEMA, testo="risposte dell'ufficio", uso=uso)
    contenuto = client.richieste[0]["messages"][0]["content"]
    assert contenuto[-1] == {"type": "text", "text": "risposte dell'ufficio"}
    assert contenuto[-2]["type"] == "image" and contenuto[-2]["cache_control"] == {"type": "ephemeral"}
    # 500 × 2 $ + 40.000 letti dalla memoria × 0,10 $ + 100 × 10 $, per milione
    assert uso[0].costo_stimato == Decimal("0.006000")
    assert uso[0].token_entrata == 40_500


def test_costo_con_scrittura_in_memoria():
    assert modello_ia.costo_stimato("claude-sonnet-5-5", 0, 0, scritti_in_memoria=1_000_000) == Decimal("2.500000")


def test_errore_restituisce_comunque_il_consumo_vuoto():
    modello, _, _ = _modello(_errore_http(400))
    uso: list[UsoIA] = []
    with pytest.raises(ErroreModelloIA):
        modello.genera_json("istruzioni", "testo", SCHEMA, uso=uso)
    assert len(uso) == 1 and uso[0].costo_stimato is None
