"""Testi del preventivo per i layout privato, casa e azienda (specifica 04, §4.4, §4.5 e §4.12; Mattia, 23 e 31/12/2026).

Privato: presentazione, passi dopo la conferma, tono personale. Casa ("Privato - da convincere"): parla lo staff, le
squadre sono tre, mai telefonate promesse né forbici di prezzo; le frasi sugli articoli stanno in articoli.py.
Azienda: solo testi formali, niente marketing.
I fatti sull'azienda vengono da tomellini.com: non aggiungere garanzie, tempi o percentuali senza una fonte.
Le parti tra graffe ({nome}, {cliente}, {numero}, {revisione}, {scadenza}, {oggetto}) si riempiono con `riempi`,
anche nei testi modello scritti dall'ufficio.
"""

import re

PRIVATO, CASA, AZIENDA = "privato", "casa", "azienda"
TELEFONO = "045 8840606"
FIRMA_STAFF = "Lo staff di Tomellini Corporation"

# --- Pagina di presentazione (solo privato) ---

TITOLO = "La sua casa merita finestre\nfatte per durare."
SOTTOTITOLO = (
    "Dal 1981 progettiamo, produciamo e posiamo serramenti a Verona. In queste pagine trova la soluzione studiata "
    "per lei: cosa comprende, quanto costa e cosa succede dopo la sua conferma."
)
VANTAGGI = [
    ("Comfort, in ogni stagione",
     "Meno spifferi, meno rumore, temperatura più uniforme. Una finestra nuova si sente dal primo giorno: accanto "
     "al vetro si sta bene anche d’inverno."),
    ("Una casa che vale di più",
     "Luce, linee pulite e colori scelti per la sua facciata. I serramenti sono la prima cosa che si vede da fuori "
     "e quella che si usa ogni giorno da dentro."),
    ("Sicurezza per chi ci vive",
     "Ferramenta, vetri stratificati, inferriate e persiane: le consigliamo la protezione giusta apertura per "
     "apertura, senza farle pagare quello che non serve."),
    ("Posa a regola d’arte",
     "Anche il serramento migliore rende solo se è posato bene. La nostra posa rientra nel sistema qualità "
     "certificato ISO 9001, e chi monta risponde alla stessa azienda che produce."),
    ("Un solo interlocutore",
     "Rilievo, produzione, montaggio e assistenza: un’unica azienda, un unico numero. Nessun rimpallo tra "
     "fornitore e posatore."),
    ("Accanto a lei anche dopo",
     f"Dopo la posa restiamo a disposizione per regolazioni, manutenzione e ricambi. Chiama lo {TELEFONO} e parla "
     "con chi conosce il suo lavoro."),
]
FATTI = [
    ("1981", "anno di inizio attività"),
    ("3", "stabilimenti: legno, alluminio, acciaio"),
    ("ISO 9001", "gestione della qualità certificata"),
    ("SOA OS6", "fornitura e posa di infissi"),
]
FOTO_GRANDE = "presentazione-grande.jpg"
FOTO_PICCOLE = ["presentazione-1.jpg", "presentazione-2.jpg", "presentazione-3.jpg"]

# --- Offerta ---

PASSI = [
    ("Conferma", "Rispondendo all’email o rimandandoci il PDF firmato."),
    ("Rilievo", "Verifichiamo in cantiere misure e dettagli prima di produrre."),
    ("Produzione", "Realizziamo i serramenti su misura per lei."),
    ("Posa", "Le nostre squadre montano e controllano tutto con lei."),
    ("Assistenza", "Restiamo il suo riferimento per regolazioni e manutenzione."),
]
INTRODUZIONE = {
    PRIVATO: "Gentile {nome}, grazie per averci contattato. Abbiamo preparato questa soluzione per la sua casa. "
             "Per ogni posizione trova cosa comprende e quanto costa.",
    CASA: "Per la sua casa le proponiamo {articoli}. Nella pagina dopo trova misure e prezzi, uno per uno. Per "
          "qualsiasi dubbio può scriverci o passare a trovarci: lo guardiamo insieme.",
    AZIENDA: "Con riferimento alla Vostra richiesta, Vi sottoponiamo la nostra offerta.",
}
CHIUSURA_PRIVATO = f"Ha una domanda o vuole vedere i campioni? Ci chiami allo <b>{TELEFONO}</b>: le rispondiamo volentieri."
CHIUSURA_AZIENDA = "Distinti saluti,"

# --- Layout "Privato - da convincere" (§4.12) ---

SALUTO_CASA = "Buongiorno {nome}, le scrive lo staff Tomellini."
FIRMA_CASA = "Lo staff Tomellini"
# Foto dell'articolo con l'importo più alto: ferro e scale hanno la loro, gli altri quella delle finestre.
FOTO_FERRO = "presentazione-3.jpg"

ANNO_DETRAZIONE = 2027  # aliquote della legge di bilancio 2027: dal 2028 non si stampa nulla finché non si aggiornano
SPESA_MASSIMA_DETRAZIONE = 96000
CHI_DETRAE = {
    50: "abitazione principale",
    36: "immobili diversi dall’abitazione principale",
}
NOTA_DETRAZIONE = {
    50: "Detrazione: aliquota per le spese del 2027 sull’abitazione principale, per chi paga ed è proprietario o ha un "
        "diritto reale sull’immobile; 36% negli altri casi. ",
    36: "Detrazione: aliquota per le spese del 2027 sugli immobili diversi dall’abitazione principale. ",
}
NOTA_DETRAZIONE_FINE = (
    "Spesa massima 96.000 € per abitazione. Si recupera dall’IRPEF in 10 quote annuali uguali, pagando con bonifico "
    "parlante, e può ridursi con redditi oltre 75.000 €. L’importo è indicativo: la spettanza va verificata con il suo "
    "commercialista o CAF."
)

# Rate a tasso zero con Compass (Mattia, 31/12/2026). SPENTO: si accende solo quando Mattia conferma il TAEG della
# convenzione e Compass il testo del riquadro (art. 123 TUB).
COMPASS_ATTIVO = False
COMPASS_RATE = 12
COMPASS_MASSIMO = 30000
COMPASS_TAEG = "0%"
COMPASS_TESTO = (
    "<b>TAN</b> è il tasso di interesse. <b>TAEG</b> è il costo totale del finanziamento in un anno, spese comprese: 0% "
    "significa che paga solo il prezzo del lavoro, niente di più."
)

# --- Messaggi di invio e promemoria ---

OGGETTO_INVIO = {
    PRIVATO: "Preventivo {numero}: la soluzione per la sua casa",
    CASA: "Preventivo {numero}: la soluzione per la sua casa",
    AZIENDA: "Offerta {numero} - Tomellini Corporation Srl",
}
OGGETTO_PROMEMORIA = {
    PRIVATO: "Il preventivo {numero} scade il {scadenza}",
    CASA: "Il preventivo {numero} scade il {scadenza}",
    AZIENDA: "Scadenza offerta {numero}",
}
EMAIL_INVIO = {
    PRIVATO: f"""Gentile {{nome}},

grazie per averci contattato. In allegato trova il preventivo {{numero}}, preparato sulle sue esigenze. Per ogni posizione abbiamo indicato cosa comprende e quanto costa. Prezzi e condizioni sono validi fino al {{scadenza}}.

Se vuole procedere, può rispondere a questa email o rimandarci il PDF firmato. Se invece ha un dubbio su un vetro, un colore o un importo, ci chiami allo {TELEFONO}: lo guardiamo insieme e, se serve, adattiamo la proposta.

Cordiali saluti,
Tomellini Corporation, serramenti a Verona dal 1981""",
    CASA: f"""Buongiorno {{nome}},

in allegato trova il preventivo {{numero}}, preparato sulle sue esigenze. In poche pagine legge cosa le proponiamo, quanto costa ogni cosa, cosa è già compreso e cosa succede dopo la sua conferma. Prezzi e condizioni sono validi fino al {{scadenza}}.

Per confermare può rispondere a questa email o rimandarci il PDF firmato. Se ha un dubbio su un materiale, un colore o un importo, risponda qui: lo guardiamo insieme.

{FIRMA_STAFF}""",
    AZIENDA: f"""Spett.le {{cliente}},

in allegato la nostra offerta {{numero}}, valida fino al {{scadenza}}.

Per confermare è sufficiente rispondere a questa email o rinviare il PDF firmato. Per chiarimenti tecnici o variazioni: {TELEFONO}.

Distinti saluti,
Tomellini Corporation Srl""",
}
EMAIL_PROMEMORIA = {
    PRIVATO: f"""Gentile {{nome}},

le ricordiamo che il preventivo {{numero}} è valido fino al {{scadenza}}. Fino a quel giorno prezzi e condizioni restano quelli che ha ricevuto.

C'è qualcosa che vorrebbe cambiare o chiarire? Risponda a questa email o ci chiami allo {TELEFONO}. Se ha già deciso diversamente, ce lo dica pure: ci aiuta a non disturbarla.

Cordiali saluti,
Tomellini Corporation""",
    CASA: f"""Buongiorno {{nome}},

le ricordiamo che il preventivo {{numero}} è valido fino al {{scadenza}}. Fino a quel giorno prezzi e condizioni restano quelli che ha ricevuto.

C'è qualcosa che vorrebbe cambiare o chiarire? Risponda a questa email. Se ha già deciso diversamente, ce lo scriva pure.

{FIRMA_STAFF}""",
    AZIENDA: f"""Spett.le {{cliente}},

ricordiamo che la nostra offerta {{numero}} scade il {{scadenza}}. Restiamo a disposizione per chiarimenti o variazioni allo {TELEFONO}.

Distinti saluti,
Tomellini Corporation Srl""",
}
# WhatsApp: testo breve, uguale per i due layout. Il modello approvato da Meta (`invio_preventivo`) non cambia.
WHATSAPP_INVIO = (
    "Buongiorno, ecco il preventivo n. {numero} di Tomellini Corporation, preparato sulle sue esigenze e valido fino "
    "al {scadenza}. Se ha un dubbio o vuole cambiare qualcosa, risponda qui: la aiutiamo volentieri."
)
WHATSAPP_PROMEMORIA = (
    "Buongiorno, le ricordiamo che il preventivo n. {numero} di Tomellini Corporation è valido fino al {scadenza}. "
    "Se vuole confermarlo o cambiare qualcosa, risponda qui."
)


# --- Messaggi automatici ai privati (§4.10, 31/12/2026) ---
# Testi approvati da Mattia, uguali per WhatsApp ed email e identici ai modelli da registrare su Meta: {{1}} = nome,
# {{2}} = numero. Firma lo staff; mai telefonate, prezzi o frasi su come fermare i messaggi.

OGGETTI_SEQUENZA = {
    "sollecito": "Il suo preventivo {numero}",
    "feedback": "Cosa ne pensa del preventivo {numero}?",
    "grazie": "Grazie per aver confermato il preventivo {numero}",
}
TESTI_SEQUENZA = {
    "sollecito": f"""Buongiorno {{nome}}, ha avuto modo di guardare il preventivo n. {{numero}}? Se ha dubbi su misure, materiali o colori ci scriva pure qui.

{FIRMA_STAFF}""",
    "feedback": f"""Buongiorno {{nome}}, due settimane fa le abbiamo inviato il preventivo n. {{numero}}. Ci farebbe piacere sapere cosa ne pensa: c’è qualcosa che non la convince, o ha deciso di rimandare il lavoro?

Ci risponda liberamente e senza impegno.

{FIRMA_STAFF}""",
    "grazie": f"""Grazie {{nome}}, abbiamo ricevuto la conferma del preventivo n. {{numero}}. Siamo felici che abbia scelto noi!

{FIRMA_STAFF}""",
}


def riempi(testo: str, valori: dict[str, str]) -> str:
    """Sostituisce le parti tra graffe conosciute; le altre graffe restano com'erano."""
    return re.sub(r"\{(\w+)\}", lambda m: valori.get(m[1], m[0]), testo)
