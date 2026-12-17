"""Pagine di un PDF come immagini (specifica 07, §4.10): implementa core.anteprima_documenti.

Usa pypdfium2 (il motore PDF di Chrome), senza chiamare il modello IA e senza salvare nulla.
"""

import io
import threading

import pypdfium2 as pdfium

DPI_MASSIMI = 600
LATO_MASSIMO_PX = 10_000  # oltre si riduce la risoluzione, per non riempire la memoria (es. tavole A0)

# pdfium non si può usare da più thread insieme.
_blocco = threading.Lock()


def _apri(contenuto_pdf: bytes) -> pdfium.PdfDocument:
    try:
        return pdfium.PdfDocument(contenuto_pdf)
    except (pdfium.PdfiumError, ValueError, TypeError) as e:
        raise ValueError("PDF illeggibile") from e


def conta_pagine(contenuto_pdf: bytes) -> int:
    """Numero di pagine del PDF. PDF illeggibile: ValueError."""
    with _blocco:
        documento = _apri(contenuto_pdf)
        try:
            return len(documento)
        finally:
            documento.close()


class AnteprimaPdf:
    """core.anteprima_documenti."""

    def pagina_come_immagine(self, contenuto_pdf: bytes, pagina: int, dpi: int = 150) -> bytes:
        """La pagina `pagina` (contata da 1) come immagine PNG. PDF illeggibile o pagina inesistente: ValueError."""
        if not 1 <= dpi <= DPI_MASSIMI:
            raise ValueError(f"dpi non valido: da 1 a {DPI_MASSIMI}")
        with _blocco:
            documento = _apri(contenuto_pdf)
            try:
                totale = len(documento)
                if not 1 <= pagina <= totale:
                    raise ValueError(f"pagina {pagina} inesistente: il PDF ha {totale} pagine")
                foglio = documento[pagina - 1]
                try:
                    larghezza, altezza = foglio.get_size()  # in punti (1/72 di pollice)
                    scala = dpi / 72
                    lato = max(larghezza, altezza) * scala
                    if lato > LATO_MASSIMO_PX:
                        scala = scala * LATO_MASSIMO_PX / lato
                    try:
                        immagine = foglio.render(scale=scala).to_pil()
                    except pdfium.PdfiumError as e:
                        raise ValueError("PDF illeggibile") from e
                finally:
                    foglio.close()
            finally:
                documento.close()
        uscita = io.BytesIO()
        immagine.save(uscita, format="PNG", optimize=True)
        return uscita.getvalue()
