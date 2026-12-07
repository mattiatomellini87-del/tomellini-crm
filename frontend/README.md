# Gestionale Tomellini Corp

Specifica: `docs/specifiche/09-gestionale.md`.

## Sviluppo

```bash
# backend acceso su http://localhost:8000 (vedi backend/app/main.py)
cd frontend
npm install
npm run dev          # http://localhost:5173
```

Le chiamate a `/api` vengono inoltrate al backend. Per un backend su un altro indirizzo:
`BACKEND_URL=http://altro:8000 npm run dev`.

## Controlli (gli stessi della CI)

```bash
npm run controllo-moduli   # nessuna cartella di modulo importa da un'altra
npm run build              # tipi + compilazione in dist/
```

## Struttura

- `src/core/` parti comuni: collegamento alle API, accesso, menu, tema, formati.
- `src/modules/<modulo>/` schermate di un solo modulo. Chiamano `/api/<modulo>` e `/api/core`, leggono le API
  dei moduli da cui dipendono nel backend e non importano niente dalle cartelle degli altri moduli.
- `src/App.tsx` collega le pagine dei moduli al menu.
