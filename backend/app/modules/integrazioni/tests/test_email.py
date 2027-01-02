"""Test della posta con una casella finta (nessun collegamento ad Aruba, solo indirizzi di prova)."""

import re
from email.message import EmailMessage

import pytest

from app.core import service as core
from app.core.db import nuova_sessione
from app.core.schemas import CanaleMessaggio, RichiestaMessaggio
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import ESITO_AUTOMATICA
from app.modules.integrazioni import coda
from app.modules.integrazioni.email import (
    RICHIESTA_SITO_RICEVUTA,
    CasellaImap,
    ConfigurazioneEmail,
    Posta,
    SpedizioneSmtp,
    email_automatica,
    html_in_testo,
    leggi_campi,
    richiesta_dal_sito,
)
from app.modules.integrazioni.models import Invio, Ricezione

CASELLA = "commerciale@example.com"
CFG = ConfigurazioneEmail(imap_host="imap.example.com", utente=CASELLA, password="prova", smtp_host="smtp.example.com")


def _email(da: str, a: str, oggetto: str, testo: str, message_id: str, allegato: bytes | None = None, html: str | None = None) -> bytes:
    m = EmailMessage()
    m["From"], m["To"], m["Subject"], m["Message-ID"] = da, a, oggetto, message_id
    m["Date"] = "Wed, 30 Dec 2026 10:00:00 +0100"
    m.set_content(testo)
    if html:
        m.add_alternative(html, subtype="html")
    if allegato:
        m.add_attachment(allegato, maintype="application", subtype="pdf", filename="misure.pdf")
    return m.as_bytes()


class ImapFinto:
    """Si comporta come imaplib.IMAP4_SSL quanto basta. Ricorda le cartelle e cosa è stato aggiunto."""

    def __init__(self, cartelle: dict[str, list[bytes]]):
        self.cartelle = cartelle
        self.aggiunte: list[tuple[str, bytes]] = []
        self.scaricate = 0
        self.attuale: str | None = None
        self.sola_lettura: list[bool] = []
        self.uid_in_fondo = False

    def __call__(self):
        return self

    def login(self, utente, password):
        return "OK", [b"ok"]

    def logout(self):
        return "BYE", [b""]

    def list(self):
        return "OK", [b'(\\HasNoChildren) "." INBOX', b'(\\HasNoChildren \\Sent) "." INBOX.Sent']

    def select(self, nome, readonly=False):
        self.attuale = nome.strip('"')
        self.sola_lettura.append(readonly)
        return ("OK", [b"1"]) if self.attuale in self.cartelle else ("NO", [b""])

    def uid(self, comando, *argomenti):
        email = self.cartelle[self.attuale]
        if comando == "SEARCH":
            return "OK", [b" ".join(str(n + 1).encode() for n in range(len(email)))]
        uids, richiesta = argomenti
        assert "PEEK" in richiesta  # mai segnare come letto
        righe = []
        for u in uids.split(b","):
            contenuto = email[int(u) - 1]
            if "HEADER.FIELDS" in richiesta:
                mid = re.search(rb"Message-ID: [^\r\n]+", contenuto)
                intestazione = (mid.group(0) if mid else b"") + b"\r\n\r\n"
                if self.uid_in_fondo:
                    righe += [(b"%s (BODY[HEADER.FIELDS (MESSAGE-ID)] {1}" % u, intestazione), b" UID %s)" % u]
                else:
                    righe += [(b"%s (UID %s BODY[HEADER.FIELDS (MESSAGE-ID)] {1}" % (u, u), intestazione), b")"]
            else:
                self.scaricate += 1
                righe += [(b"%s (UID %s BODY[] {1}" % (u, u), contenuto), b")"]
        return "OK", righe

    def append(self, nome, segni, data, contenuto):
        self.aggiunte.append((nome.strip('"'), contenuto))
        return "OK", [b""]


class SmtpFinto:
    def __init__(self):
        self.inviate: list[EmailMessage] = []
        self.errore: Exception | None = None

    def __call__(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def login(self, utente, password):
        pass

    def send_message(self, messaggio):
        if self.errore:
            raise self.errore
        self.inviate.append(messaggio)


@pytest.fixture
def casella():
    imap = ImapFinto({"INBOX": [], "INBOX.Sent": []})
    smtp = SmtpFinto()
    posta = Posta(CFG, CasellaImap(CFG, imap), SpedizioneSmtp(CFG, smtp))
    coda.imposta_posta(posta)
    yield imap, smtp
    coda.imposta_posta(None)


@pytest.fixture
def eventi(monkeypatch):
    pubblicati: list[tuple[str, dict]] = []
    originale = core.eventi.pubblica

    def registra(sessione, nome, dati):
        pubblicati.append((nome, dati))
        return originale(sessione, nome, dati)

    monkeypatch.setattr(core.eventi, "pubblica", registra)
    return pubblicati


def _giro():
    coda.controlla_posta()
    s = nuova_sessione()
    try:
        coda.elabora_coda(s)
        s.commit()
    finally:
        s.close()


def _righe(modello):
    s = nuova_sessione()
    try:
        return list(s.query(modello))
    finally:
        s.close()


def _contatto(r: Ricezione):
    s = nuova_sessione()
    try:
        return anagrafiche.get_contatto(s, r.int_ric_ana_con_id)
    finally:
        s.close()


def test_email_in_arrivo_nella_timeline_una_volta_sola(casella):
    imap, _ = casella
    imap.cartelle["INBOX"].append(
        _email("Cliente Prova <cliente@example.org>", CASELLA, "Finestre cucina", "Buongiorno, allego le misure.", "<a1@example.org>", b"%PDF-1.4 prova")
    )
    _giro()
    _giro()
    [r] = _righe(Ricezione)
    assert r.int_ric_stato == "elaborata" and r.int_ric_id_esterno == "<a1@example.org>"
    assert imap.scaricate == 1 and all(imap.sola_lettura)
    c = _contatto(r)
    assert c.canale == "email" and c.direzione == "entrata"
    assert c.mittente == "cliente@example.org" and c.oggetto == "Finestre cucina"
    assert "allego le misure" in c.testo
    assert [a.nome_originale for a in c.allegati] == ["misure.pdf"]


def test_zimbra_con_uid_dopo_i_dati(casella):
    imap, _ = casella
    imap.uid_in_fondo = True
    imap.cartelle["INBOX"].append(
        _email("PMI Salute <noreply@example.org>", CASELLA, "Promemoria", "Spett.le azienda", "<z1@example.org>")
    )
    _giro()
    [r] = _righe(Ricezione)
    assert r.int_ric_stato == "elaborata" and r.int_ric_id_esterno == "<z1@example.org>"
    assert _contatto(r).mittente == "noreply@example.org"


def test_posta_inviata_dal_programma_di_posta_va_in_uscita(casella):
    imap, _ = casella
    imap.cartelle["INBOX.Sent"].append(_email(CASELLA, "Cliente Prova <cliente@example.org>", "Re: Finestre", "Ecco i tempi.", "<s1@example.com>"))
    _giro()
    [r] = _righe(Ricezione)
    c = _contatto(r)
    assert c.direzione == "uscita" and c.mittente == "cliente@example.org"


def test_html_e_campi_del_modulo():
    testo = html_in_testo(
        "<html><head><style>p{}</style></head><body><table>"
        "<tr><td>Nome</td><td>Mario</td></tr><tr><td>Cognome</td><td>Prova</td></tr>"
        "<tr><td>E-mail</td><td>mario@example.org</td></tr><tr><td>Telefono</td><td>333 000 0001</td></tr>"
        "<tr><td>Messaggio</td><td>Vorrei sostituire 4 finestre</td></tr></table></body></html>"
    )
    campi = leggi_campi(testo)
    assert campi == {
        "nome": "Mario", "cognome": "Prova", "email": "mario@example.org", "telefono": "333 000 0001",
        "messaggio": "Vorrei sostituire 4 finestre",
    }


def test_riconoscimento_della_richiesta_dal_sito():
    testo = "Nome: Mario\nE-mail: mario@example.org\nComune: Verona"
    assert richiesta_dal_sito(None, "sito@example.com", "Richiesta preventivo dal sito", testo)["comune"] == "Verona"
    assert richiesta_dal_sito(None, "cliente@example.org", "Finestre", testo) is None
    assert richiesta_dal_sito(None, "x@example.com", "Richiesta preventivo", "Buongiorno, mi chiamo Mario") is None
    cfg = ConfigurazioneEmail(imap_host="h", utente="u", password="p", sito_mittenti=("noreply@example.com",))
    assert richiesta_dal_sito(cfg, "noreply@example.com", "Nuovo messaggio", testo)["nome"] == "Mario"
    assert richiesta_dal_sito(cfg, "altro@example.com", "Richiesta preventivo", testo) is None


def test_richiesta_dal_sito_a_nome_del_cliente(casella, eventi):
    imap, _ = casella
    corpo = "Nome: Mario\nCognome: Prova\nE-mail: Mario@Example.org\nTelefono: 3330000001\nComune: Verona\nMessaggio: Due finestre\nin alluminio"
    imap.cartelle["INBOX"].append(_email("Sito <noreply@example.com>", CASELLA, "Richiesta preventivo", corpo, "<f1@example.com>"))
    _giro()
    [r] = _righe(Ricezione)
    c = _contatto(r)
    assert c.mittente == "mario@example.org" and c.nome_mittente == "Mario Prova"
    assert c.oggetto == "Richiesta dal sito: Richiesta preventivo"
    assert r.int_ric_dati["richiesta_sito"]["messaggio"] == "Due finestre\nin alluminio"
    [(_, dati)] = [e for e in eventi if e[0] == RICHIESTA_SITO_RICEVUTA]
    assert dati["telefono"] == "3330000001" and dati["contatto_id"] == str(c.id)


def _invia(**campi) -> str:
    richiesta = RichiestaMessaggio(
        canale=CanaleMessaggio.EMAIL, destinatario="cliente@example.org", oggetto="Preventivo n. 1",
        testo="Buongiorno, ecco il preventivo.", modulo_origine="preventivi", **campi,
    )
    return coda.MessaggiIntegrazioni().invia_messaggio(richiesta)


def test_invio_email_copia_in_inviata_e_timeline(casella):
    imap, smtp = casella
    s = nuova_sessione()
    try:
        pdf = core.documenti.salva(s, b"%PDF-1.4 preventivo", "preventivi", "preventivo.pdf", mime="application/pdf")
        s.commit()
    finally:
        s.close()
    invio_id = _invia(allegati=[pdf])
    _giro()
    [m] = smtp.inviate
    assert m["To"] == "cliente@example.org" and m["Subject"] == "Preventivo n. 1"
    assert m["Message-ID"] == f"<crm-{invio_id}@example.com>"
    assert [p.get_filename() for p in m.iter_attachments()] == ["preventivo.pdf"]
    testo = m.get_body(preferencelist=("plain",)).get_content()
    assert testo.startswith("Buongiorno, ecco il preventivo.") and "Tomellini Corporation Srl" in testo and "SDI: USAL8PV" in testo
    pagina = m.get_body(preferencelist=("html",)).get_content()
    assert "logo-tomellini.png" in pagina and "PEC: tomellinicorporation@legalmail.it" in pagina
    assert pagina.index("Tomellini Corporation Srl") < pagina.index("logo-tomellini.png") < pagina.index("Sede legale")
    assert [nome for nome, _ in imap.aggiunte] == ["INBOX.Sent"]
    [i] = _righe(Invio)
    assert i.int_inv_stato == "inviato" and i.int_inv_id_esterno == m["Message-ID"]

    # La copia in Inviata, letta al giro dopo, non crea un secondo contatto.
    imap.cartelle["INBOX.Sent"].append(imap.aggiunte[0][1])
    _giro()
    [r] = _righe(Ricezione)
    assert r.int_ric_ana_con_id == i.int_inv_ana_con_id


def test_invio_non_riuscito_si_riprova(casella):
    _, smtp = casella
    smtp.errore = OSError("rete bloccata")
    _invia()
    _giro()
    [i] = _righe(Invio)
    assert i.int_inv_stato == "in_coda" and i.int_inv_tentativi == 1 and "invio non riuscito" in i.int_inv_errore


def test_email_senza_invio_configurato():
    coda.imposta_posta(Posta(CFG, CasellaImap(CFG, ImapFinto({"INBOX": []})), None))
    try:
        with pytest.raises(core.ServizioNonDisponibile):
            _invia()
    finally:
        coda.imposta_posta(None)


def test_configurazione_da_ambiente(monkeypatch):
    for nome in ("INT_EMAIL_IMAP_HOST", "INT_EMAIL_UTENTE", "INT_EMAIL_PASSWORD", "INT_EMAIL_SMTP_HOST"):
        monkeypatch.delenv(nome, raising=False)
    assert ConfigurazioneEmail.da_ambiente() is None
    monkeypatch.setenv("INT_EMAIL_IMAP_HOST", "imap.example.com")
    monkeypatch.setenv("INT_EMAIL_UTENTE", CASELLA)
    monkeypatch.setenv("INT_EMAIL_PASSWORD", "prova")
    monkeypatch.setenv("INT_EMAIL_SITO_MITTENTI", "Noreply@Example.com, altro@example.com")
    cfg = ConfigurazioneEmail.da_ambiente()
    assert cfg.smtp_host is None and cfg.mittente == CASELLA
    assert cfg.sito_mittenti == ("noreply@example.com", "altro@example.com")
    assert "prova" not in repr(cfg)


def test_indirizzo_non_valido_non_si_riprova(casella):
    _, smtp = casella
    coda.MessaggiIntegrazioni().invia_messaggio(RichiestaMessaggio(
        canale=CanaleMessaggio.EMAIL, destinatario="non-valido", testo="x", modulo_origine="preventivi"))
    _giro()
    [i] = _righe(Invio)
    assert i.int_inv_stato == "errore" and smtp.inviate == []


def test_invio_con_brevo(casella):
    import json

    import httpx

    from app.modules.integrazioni.email import SpedizioneBrevo

    imap, smtp = casella
    richieste: list[httpx.Request] = []

    def brevo(r: httpx.Request) -> httpx.Response:
        richieste.append(r)
        return httpx.Response(201, json={"messageId": "<brevo-1@smtp-relay.example>"})

    cfg = ConfigurazioneEmail(imap_host="h", utente=CASELLA, password="p", brevo_chiave="chiave-prova")
    coda.imposta_posta(Posta(cfg, CasellaImap(cfg, imap), SpedizioneBrevo(cfg, httpx.Client(transport=httpx.MockTransport(brevo)))))
    s = nuova_sessione()
    try:
        pdf = core.documenti.salva(s, b"%PDF-1.4 preventivo", "preventivi", "preventivo.pdf", mime="application/pdf")
        s.commit()
    finally:
        s.close()
    invio_id = _invia(allegati=[pdf])
    _giro()
    [r] = richieste
    assert r.headers["api-key"] == "chiave-prova"
    dati = json.loads(r.content)
    assert dati["to"] == [{"email": "cliente@example.org"}] and dati["subject"] == "Preventivo n. 1"
    assert dati["sender"]["email"] == CASELLA and "ecco il preventivo" in dati["textContent"]
    assert "REA: VR-455129" in dati["textContent"]
    assert "ecco il preventivo" in dati["htmlContent"] and "logo-tomellini.png" in dati["htmlContent"]
    assert [a["name"] for a in dati["attachment"]] == ["preventivo.pdf"]
    assert smtp.inviate == [] and [nome for nome, _ in imap.aggiunte] == ["INBOX.Sent"]
    [i] = _righe(Invio)
    assert i.int_inv_stato == "inviato" and i.int_inv_id_esterno == f"<crm-{invio_id}@example.com>"


def test_brevo_richiesta_sbagliata_non_si_riprova(casella):
    import httpx

    from app.modules.integrazioni.email import SpedizioneBrevo

    imap, _ = casella
    cfg = ConfigurazioneEmail(imap_host="h", utente=CASELLA, password="p", brevo_chiave="k")
    http = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(400, json={"message": "mittente non valido"})))
    coda.imposta_posta(Posta(cfg, CasellaImap(cfg, imap), SpedizioneBrevo(cfg, http)))
    _invia()
    _giro()
    [i] = _righe(Invio)
    assert i.int_inv_stato == "errore" and "mittente non valido" in i.int_inv_errore


def test_password_rifiutata_ferma_i_controlli(monkeypatch):
    import imaplib
    import threading

    from app.modules.integrazioni import events

    class ImapRifiuta(ImapFinto):
        def login(self, utente, password):
            raise imaplib.IMAP4.error("AUTHENTICATIONFAILED")

    imap = ImapRifiuta({"INBOX": []})
    coda.imposta_posta(Posta(CFG, CasellaImap(CFG, imap), None))
    tentativi = []
    originale = coda.controlla_posta
    monkeypatch.setattr(coda, "controlla_posta", lambda: tentativi.append(1) or originale())
    monkeypatch.setattr(events, "INTERVALLO_CONTROLLO", type("I", (), {"total_seconds": lambda self: 0.01})())
    try:
        filo = threading.Thread(target=events._controlla_posta_sempre, args=(threading.Event(),))
        filo.start()
        filo.join(timeout=5)
        assert not filo.is_alive() and len(tentativi) == 1
    finally:
        coda.imposta_posta(None)


@pytest.mark.parametrize(
    ("intestazioni", "mittente", "atteso"),
    [
        ({}, "mario@example.com", False),
        ({"Auto-Submitted": "no"}, "nora@example.com", False),
        ({}, "notificazioni.rossi@example.com", False),
        ({}, "no-reply@example.com", True),
        ({}, "noreply-ordini@example.com", True),
        ({"List-Unsubscribe": "<https://example.com/via>"}, "offerte@example.com", True),
        ({"Auto-Submitted": "auto-replied"}, "mario@example.com", True),
        ({"Precedence": "bulk"}, "mario@example.com", True),
    ],
)
def test_email_automatica(intestazioni, mittente, atteso):
    assert email_automatica(intestazioni, mittente) is atteso


def test_email_automatica_segnata_nella_timeline(casella):
    imap, _ = casella
    imap.cartelle["INBOX"] += [
        _email("Negozio <noreply@example.com>", CASELLA, "Novità", "Sconti", "<auto-1@example.com>"),
        _email("Mario <mario@example.com>", CASELLA, "Ciao", "Buongiorno", "<auto-2@example.com>"),
    ]
    _giro()
    assert {c.mittente: c.esito for c in map(_contatto, _righe(Ricezione))} == {
        "noreply@example.com": ESITO_AUTOMATICA, "mario@example.com": None,
    }
