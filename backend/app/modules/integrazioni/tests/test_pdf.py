"""Test delle pagine di PDF come immagini (pypdfium2, nessuna chiamata esterna)."""

import io

import pytest
from PIL import Image

from app.modules.integrazioni.pdf import AnteprimaPdf, conta_pagine


def _pdf(pagine: int) -> bytes:
    uscita = io.BytesIO()
    immagini = [Image.new("RGB", (144, 72), "white") for _ in range(pagine)]
    immagini[0].save(uscita, format="PDF", save_all=True, append_images=immagini[1:], resolution=72)
    return uscita.getvalue()


def test_pagina_come_png():
    contenuto = _pdf(2)
    assert conta_pagine(contenuto) == 2
    png = AnteprimaPdf().pagina_come_immagine(contenuto, 2, dpi=144)
    immagine = Image.open(io.BytesIO(png))
    assert immagine.format == "PNG"
    assert immagine.size == (288, 144)


@pytest.mark.parametrize("pagina", [0, 3])
def test_pagina_inesistente(pagina):
    with pytest.raises(ValueError, match="inesistente"):
        AnteprimaPdf().pagina_come_immagine(_pdf(2), pagina)


def test_pdf_illeggibile():
    with pytest.raises(ValueError, match="illeggibile"):
        AnteprimaPdf().pagina_come_immagine(b"non un pdf", 1)
