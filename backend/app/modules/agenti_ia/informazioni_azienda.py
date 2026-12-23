"""Informazioni pubbliche di Tomellini che la bozza di risposta può dare ai clienti (specifica 08, §4.4).

Solo dati già pubblici sul sito: niente prezzi, tempi o dati interni. Si aggiornano qui.
"""

# Dal profilo Google dell'azienda (Mattia, 23/12/2026). L'IA li copia parola per parola: solo queste frasi intere
# passano il controllo, così un giorno o un'ora da soli ("passiamo lunedì") restano da confermare.
ORARI = (
    "dal lunedì al venerdì 8:00-12:00 e 13:30-17:30",
    "sabato e domenica chiuso",
)

INFORMAZIONI = f"""Azienda: Tomellini Corporation Srl
Sede: Via dei Castagni 23, 37141 Verona
Telefono: 045 8840606
Email: commerciale@tomellini.com
Sito: www.tomellini.com
Prodotti: finestre e serramenti, porte, persiane, scuri, tapparelle, zanzariere, inferriate, parapetti, \
recinzioni, cancelli, portoni e serrande
Orari dell'ufficio: {", ".join(ORARI)}"""
