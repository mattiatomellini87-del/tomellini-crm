import { useState } from "react";
import { Button, Modal } from "@mantine/core";
import { useUtente } from "../../core/autenticazione";
import { DialogoPianifica } from "./DialogoPianifica";
import { giorno } from "./etichette";

/** Tasto "Uscita in cantiere" nel Calendario: apre la stessa finestra della pianificazione (Mattia, 26/12/2026).
 *  Il ruolo Cantiere non lo vede. */
export function UscitaDaCalendario({ dataIniziale, onFatto }: { dataIniziale?: Date; onFatto: () => void }) {
  const { ruolo } = useUtente();
  const [aperto, setAperto] = useState(false);
  if (ruolo !== "amministratore" && ruolo !== "ufficio") return null;
  const g = giorno(dataIniziale ?? new Date());
  return (
    <>
      <Button variant="default" onClick={() => setAperto(true)}>
        Uscita in cantiere
      </Button>
      <Modal opened={aperto} onClose={() => setAperto(false)} title="Pianifica uscita" size={720}>
        {aperto && (
          <DialogoPianifica
            iniziale={{ dal: g, al: g }}
            onFatto={() => {
              setAperto(false);
              onFatto();
            }}
          />
        )}
      </Modal>
    </>
  );
}

/** Clic su un appuntamento del Calendario nato da un'uscita: si apre la finestra dell'uscita. */
export function UscitaInCalendario({ riferimentoId, onChiudi }: { appuntamentoId: string; riferimentoId: string; onChiudi: () => void }) {
  const { ruolo } = useUtente();
  if (ruolo !== "amministratore" && ruolo !== "ufficio") return null;
  return (
    <Modal opened onClose={onChiudi} title="Uscita in cantiere" size={720}>
      <DialogoPianifica uscitaId={riferimentoId} onFatto={onChiudi} />
    </Modal>
  );
}
