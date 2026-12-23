"""Informazioni pubbliche di Tomellini che la bozza di risposta può dare ai clienti (specifica 08, §4.4).

Solo dati già pubblici sul sito: niente prezzi, tempi o dati interni. Si aggiornano qui.
"""

ORARI: str | None = None  # es. "lunedì-venerdì 8:00-12:00 e 14:00-18:00"; finché mancano la bozza lascia [orari]

INFORMAZIONI = f"""Azienda: Tomellini Corporation Srl
Sede: Via dei Castagni 23, 37141 Verona
Telefono: 045 8840606
Email: commerciale@tomellini.com
Sito: www.tomellini.com
Prodotti: finestre e serramenti, porte, persiane, scuri, tapparelle, zanzariere, inferriate, parapetti, \
recinzioni, cancelli, portoni e serrande
Orari dell'ufficio: {ORARI or "non indicati: se il cliente li chiede scrivi [orari]"}"""
