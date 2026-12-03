# Come creare il progetto e le chat

## 1. Crea il Progetto
1. Nell'app Claude crea un Progetto chiamato **CRM Tomellini Corp**.
2. Nelle **istruzioni del progetto** incolla il testo di `docs/istruzioni-progetto.md`.
3. Nelle **conoscenze del progetto** carica:
   - `CLAUDE.md` (regole generali)
   - i `CLAUDE.md` di tutti i moduli
   - i file in `docs/specifiche/`
4. Quando un file cambia, sostituiscilo nelle conoscenze del progetto. Dopo il collegamento con GitHub, sarà il repository a fare fede.

## 2. Crea le chat, in quest'ordine

Per ognuna: crea una nuova chat dentro il Progetto, rinominala come indicato e incolla il primo messaggio.

### [00] Core
> MODULO ATTIVO: core. Leggi CLAUDE.md generale e backend/app/core/CLAUDE.md. Scriviamo la specifica 00-core.md con solo quello che serve alle Anagrafiche (utenti, documenti, calendario, audit, eventi). Rispetta la checklist e chiedi conferma prima di ogni modifica.

### [01] Anagrafiche
> MODULO ATTIVO: anagrafiche. Leggi CLAUDE.md generale, backend/app/modules/anagrafiche/CLAUDE.md e docs/specifiche/01-anagrafiche.md. Chiudiamo le domande aperte e approviamo la specifica. Rispetta la checklist e chiedi conferma prima di ogni modifica.

### [07] Integrazioni
> MODULO ATTIVO: integrazioni. Leggi CLAUDE.md generale e backend/app/modules/integrazioni/CLAUDE.md. Scriviamo la specifica 07-integrazioni.md: email, WhatsApp, centralino, conversione DWG/DXF, firma. Rispetta la checklist e chiedi conferma prima di ogni modifica.

### [02] Agenti
> MODULO ATTIVO: agenti. Leggi CLAUDE.md generale e backend/app/modules/agenti/CLAUDE.md. Scriviamo la specifica 02-agenti.md. Rispetta la checklist e chiedi conferma prima di ogni modifica.

### [03] Configuratore
> MODULO ATTIVO: configuratore. Leggi CLAUDE.md generale e backend/app/modules/configuratore/CLAUDE.md. Scriviamo la specifica 03-configuratore.md. Rispetta la checklist e chiedi conferma prima di ogni modifica.

### [04] Preventivi
> MODULO ATTIVO: preventivi. Leggi CLAUDE.md generale e backend/app/modules/preventivi/CLAUDE.md. Scriviamo la specifica 04-preventivi.md, compresi PDF, invio e firma via email e WhatsApp. Rispetta la checklist e chiedi conferma prima di ogni modifica.

### [05] Commesse
> MODULO ATTIVO: commesse. Leggi CLAUDE.md generale e backend/app/modules/commesse/CLAUDE.md. Scriviamo la specifica 05-commesse.md. Rispetta la checklist e chiedi conferma prima di ogni modifica.

### [06] Cantieri
> MODULO ATTIVO: cantieri. Leggi CLAUDE.md generale e backend/app/modules/cantieri/CLAUDE.md. Scriviamo la specifica 06-cantieri.md, compresa l'app ragazzi con riconoscimento del cantiere per vicinanza. Rispetta la checklist e chiedi conferma prima di ogni modifica.
