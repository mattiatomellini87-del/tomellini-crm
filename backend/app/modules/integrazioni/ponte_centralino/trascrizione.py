"""Trascrizione delle registrazioni sul server dell'ufficio, con faster-whisper (programma locale, gratuito).

L'audio non esce mai dall'ufficio. Il modello si scarica la prima volta (serve internet solo allora).
"""

import logging

log = logging.getLogger("ponte.trascrizione")

_modello = None


def trascrivi(percorso_audio: str, nome_modello: str = "small") -> str:
    """Testo della chiamata, in italiano. Solleva un errore se faster-whisper non è installato."""
    global _modello
    if _modello is None:
        from faster_whisper import WhisperModel  # installato solo sul server dell'ufficio

        log.info("Carico il modello di trascrizione %s", nome_modello)
        _modello = WhisperModel(nome_modello, device="cpu", compute_type="int8")
    segmenti, _info = _modello.transcribe(percorso_audio, language="it", vad_filter=True)
    return " ".join(s.text.strip() for s in segmenti).strip()
