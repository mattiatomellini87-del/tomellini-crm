from datetime import UTC, datetime

import pytest

from app.core import repository, service
from app.core.schemas import (
    FORMATI_IMMAGINE_IA,
    DatiAziendali,
    ErroreModelloIA,
    EsitoPartitaIva,
    ModelloIA,
)


def test_utente_tecnico_creato_una_volta(sessione):
    primo = service.utente_tecnico(sessione, "agente_ia")
    assert service.utente_tecnico(sessione, "agente_ia") == primo
    info = service.get_utente(sessione, primo)
    assert (info.nome, info.cognome) == ("Agente", "IA")
    assert repository.utente_per_id(sessione, primo).cor_ute_tecnico is True
    with pytest.raises(service.ErroreCore):
        service.utente_tecnico(sessione, "inventato")


def test_utente_tecnico_non_fa_login(sessione):
    utente_id = service.utente_tecnico(sessione, "agente_ia")
    email = service.get_utente(sessione, utente_id).email
    for password in ("", "!nessun-login", "qualsiasi"):
        assert service.login(sessione, email, password) is None


def test_utente_tecnico_come_autore_audit(sessione):
    import uuid

    autore = service.utente_tecnico(sessione, "agente_ia")
    record = uuid.uuid4()
    service.audit.registra(sessione, "agenti_ia", "esecuzioni", record, "modifica", {"a": 1}, {"a": 2}, autore)
    assert service.audit.storico(sessione, record)[0]["utente_id"] == autore


def test_token_di_utente_tecnico_rifiutato(client, sessione):
    from app.core.autenticazione import crea_token

    utente_id = service.utente_tecnico(sessione, "agente_ia")
    sessione.commit()
    intestazioni = {"Authorization": f"Bearer {crea_token(utente_id)}"}
    assert client.get("/api/core/me", headers=intestazioni).status_code == 401


class ModelloFinto:
    def genera_json(self, istruzioni: str, testo: str, schema: dict) -> dict:
        if "rompi" in testo:
            raise ErroreModelloIA("risposta fuori schema")
        return {"esito": "ok"}

    def genera_json_da_immagine(self, istruzioni: str, immagine: bytes, tipo_mime: str, schema: dict) -> dict:
        if tipo_mime not in FORMATI_IMMAGINE_IA:
            raise ErroreModelloIA("formato non supportato")
        return {"totale": "12.50"}


class ViesFinto:
    def verifica_partita_iva(self, partita_iva: str, paese: str = "IT") -> EsitoPartitaIva:
        return EsitoPartitaIva(
            partita_iva=partita_iva, paese=paese, valida=partita_iva == "00000000000",
            verificata_il=datetime.now(UTC),
        )


def test_interfacce_modello_ia_e_dati_aziendali():
    with pytest.raises(service.ServizioNonDisponibile):
        service.modello_ia()
    with pytest.raises(service.ServizioNonDisponibile):
        service.dati_aziendali()
    modello: ModelloIA = ModelloFinto()
    vies: DatiAziendali = ViesFinto()
    service.registra_modello_ia(modello)
    service.registra_dati_aziendali(vies)
    assert service.modello_ia().genera_json("istruzioni", "testo", {"type": "object"}) == {"esito": "ok"}
    with pytest.raises(ErroreModelloIA):
        service.modello_ia().genera_json("istruzioni", "rompi", {"type": "object"})
    assert service.modello_ia().genera_json_da_immagine(
        "leggi lo scontrino", b"\xff\xd8", "image/jpeg", {"type": "object"}
    ) == {"totale": "12.50"}
    with pytest.raises(ErroreModelloIA):
        service.modello_ia().genera_json_da_immagine("leggi", b"...", "image/heic", {"type": "object"})
    assert service.dati_aziendali().verifica_partita_iva("00000000000").valida is True
    assert service.dati_aziendali().verifica_partita_iva("12345678901").valida is False
