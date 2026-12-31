"""testi predefiniti: pagamento 50/50 e condizioni generali di vendita

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-07

Testi forniti da Mattia il 07/12/2026 (specifica 04, decisioni 07/12/2026), con tre refusi corretti su sua approvazione.
Diventano i testi modello predefiniti: si copiano nelle nuove versioni e si cambiano da "Testi modello".
Gli id sono fissi, così la migrazione dà sempre gli stessi id. Se esiste già un predefinito dello stesso tipo resta tale.

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici (qui si aggiungono solo righe).
"""

import uuid

import sqlalchemy as sa
from alembic import op

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None

ID_PAGAMENTO = uuid.UUID('0b7e6a3c-5d1f-4c2a-9e8b-7a6f50000001')
ID_CONDIZIONI = uuid.UUID('0b7e6a3c-5d1f-4c2a-9e8b-7a6f50000002')

PAGAMENTO = "50% anticipo, saldo a fine lavori"

CONDIZIONI = """1. CONDIZIONI DI PAGAMENTO
50% anticipo, saldo a fine lavori.

2. TEMPI DI CONSEGNA
60 giorni lavorativi (escluse festività e chiusure aziendali). La data di consegna decorrerà dalla data di ricevimento dell'anticipo concordato oppure, in caso di condizioni di pagamento differenti, dalla data di sottoscrizione del contratto.
Dopo tale data non potranno più essere accettate variazioni di alcun tipo (misure, mani d'apertura, tipologie di prodotti, colori e quantità), poiché da tale momento il Venditore avrà messo in produzione tutta la commessa e relativi ordini ai fornitori.

3. MODALITÀ DI PAGAMENTO
Con bonifico bancario:
Tomellini Corporation Srl – P.IVA / C.F.: 04906740230
Banca Unicredit IBAN: IT94V0200859520000107258186

4. CONSEGNA
La data di consegna e posa in opera hanno natura meramente indicativa e non tassativa; in considerazione di ciò il Venditore non risponderà in alcun modo di eventuali danni derivanti, direttamente o indirettamente, dalla ritardata consegna o posa in opera dei manufatti.

5. GARANZIA
I manufatti sono coperti da garanzia a norma di legge. Qualsiasi reclamo per eventuali vizi, difformità o difetti dovrà essere inoltrato al Venditore a mezzo lettera raccomandata A/R o mail PEC entro e non oltre i termini di legge.

6. ESONERO DI RESPONSABILITÀ
Il Venditore non risponde del cattivo o imperfetto funzionamento della merce causati da difetti delle opere murarie, per tali intendendosi qualsiasi lavoro di carattere edilizio collegato direttamente o indirettamente alla posa in opera dei manufatti o parti componenti di essi, e non garantisce per il funzionamento dei manufatti che non siano stati posti in opera da operai o personale selezionato e da esso organizzato; lo stesso vale nel caso in cui il Venditore abbia provveduto alla posa in opera solamente di alcune parti componenti il manufatto. Il Venditore, inoltre, non garantisce per difetti causati da umidità e/o eccessivo riscaldamento dei locali né risponde in alcun caso del deterioramento verificatosi durante lo stoccaggio della merce nei magazzini dell'Acquirente o nel cantiere. Il Venditore sarà in ogni caso esonerato da ogni e qualsivoglia responsabilità per difetti imputabili a lavorazioni di terzi, incauto deposito dei manufatti da parte dell'Acquirente, manomissione o carenza di manutenzione ad opera del medesimo, difetti derivanti da negligenza nell'uso o da riparazioni o sostituzioni di singoli componenti, manutenzione effettuate da soggetti non autorizzati dal Venditore o da qualsiasi circostanza indipendente dal fatto doloso o colposo del Venditore.
La custodia del materiale in cantiere spetta all'Acquirente; il Venditore non si assume alcuna responsabilità per le alterazioni subite dal materiale dopo l'arrivo in cantiere e dovute a qualsiasi causa. Eventuali reclami sulla qualità della merce devono essere notificati al Venditore entro 8 giorni dalla scoperta dei vizi contestati.
Non potranno essere presi in considerazione reclami riguardanti eventuali danni provocati da riparazioni non effettuate da personale incaricato dal Venditore.

7. CARATTERISTICHE TECNICHE
L'Acquirente dichiara di avere preso visione delle caratteristiche tecnico-funzionali dei beni oggetto della fornitura.

8. POSA IN OPERA
Nel servizio di posa in opera non è compresa alcuna opera idraulica, elettrica o muraria e qualsiasi opera accessoria non preventivamente concordata.

9. SERVIZI ESCLUSI DAL PREVENTIVO E A CARICO DEL COMMITTENTE
Opere di direzione lavori e di progettazione sono escluse dal preventivo e sono a carico dell'Acquirente, salvo diverse indicazioni per iscritto. La posa dei falsi telai, di cassonetti ed eventuali guide incassate di frangisole, zanzariere e teli oscuranti, se non espressamente indicata nel preventivo, è da ritenersi ESCLUSA. Posa dei falsi telai a carico dell'Impresa Edile: l'Impresa sarà responsabile di tutti i fuori squadra (il Venditore potrebbe non accorgersi di eventuali errori fino alla posa dei serramenti). Posa dei falsi telai a carico del Venditore, solo se espressamente indicato nel preventivo: l'Azienda sarà responsabile di eventuali fuori squadra.

10. PUBBLICITÀ E IMMAGINI/FILMATI DELLA MERCE
L'Acquirente autorizza il Venditore fin da ora ad esporre nel cantiere cartelli e logo, nonché a filmare e divulgare i manufatti realizzati e messi in opera a fini pubblicitari.

11. TRATTAMENTO DATI
Il trattamento dei dati personali viene svolto nel rispetto del D. Lgs. n. 196/2003 "Codice della Privacy" sulla tutela dei dati personali. In nessun caso il nominativo dell'acquirente verrà distribuito a terzi per finalità estranee alla esecuzione del presente contratto. I dati rilasciati vengono raccolti a fini contrattuali presso la sede del Venditore e sono trattati in conformità alle leggi vigenti. Il trattamento sarà effettuato con le seguenti modalità: manuale e informatizzato.

12. RISOLUZIONE DELLE CONTROVERSIE
Il Foro competente è quello del luogo della sede legale del venditore, inderogabile ai sensi dell'art. 33, comma 2, lettera u) del cod. Cons.

13. CLAUSOLA DI RISERVA DI PROPRIETÀ
Il trasferimento della proprietà dei beni venduti si verificherà solo una volta completato il pagamento del prezzo pattuito.

PER ACCETTAZIONE FIRMARE E INVIARE IL MODULO A COMMERCIALE@TOMELLINI.COM"""


def _aggiungi(conn, testo_id: uuid.UUID, nome: str, tipo: str, testo: str) -> None:
    esiste_predefinito = conn.execute(
        sa.text("SELECT 1 FROM preventivi.testi_modello WHERE pre_tmo_tipo = :t AND pre_tmo_predefinito AND pre_tmo_stato = 'attivo'"),
        {"t": tipo},
    ).first()
    conn.execute(
        sa.text(
            "INSERT INTO preventivi.testi_modello "
            "(pre_tmo_id, pre_tmo_nome, pre_tmo_tipo, pre_tmo_testo, pre_tmo_predefinito, pre_tmo_stato) "
            "VALUES (:id, :nome, :tipo, :testo, :predefinito, 'attivo') ON CONFLICT (pre_tmo_id) DO NOTHING"
        ),
        {"id": testo_id, "nome": nome, "tipo": tipo, "testo": testo, "predefinito": esiste_predefinito is None},
    )


def upgrade() -> None:
    conn = op.get_bind()
    _aggiungi(conn, ID_PAGAMENTO, "50% anticipo, saldo a fine lavori", "pagamento", PAGAMENTO)
    _aggiungi(conn, ID_CONDIZIONI, "Condizioni generali di vendita", "condizioni", CONDIZIONI)


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: i dati non si cancellano")
