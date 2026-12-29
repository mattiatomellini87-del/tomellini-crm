import { useState } from "react";
import { Button, Modal } from "@mantine/core";
import { useQuery } from "@tanstack/react-query";
import { useUtente } from "../../core/autenticazione";
import { elencoPresenze, elencoSquadre, elencoUscite, useUtenti, type Uscita } from "./api";
import { DialogoPianifica } from "./DialogoPianifica";
import { giorno } from "./etichette";
import { GrigliaSquadre, aggiungiAppuntamenti, righeSquadre, type AppuntamentoRiga } from "./RigheSquadre";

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

export { spostaUscitaDaCalendario } from "./TrascinaUscite";

const MODULO = "cantieri";

/** Vista "Squadre" del Calendario (Mattia, 29/12/2026): squadre e tecnici a sinistra, giorni in alto.
 *  Le uscite arrivano da Cantieri; gli appuntamenti normali vanno sulla riga di chi partecipa.
 *  Il ruolo Cantiere vede solo le uscite. */
export function VistaSquadre({
  dal,
  giorni: quanti,
  appuntamenti,
  utenti,
  onApri,
  onFatto,
  onSposta,
}: {
  dal: string;
  giorni: number;
  appuntamenti: (AppuntamentoRiga & { modulo: string | null })[];
  utenti: { id: string; nome: string; cognome: string; ruolo: string }[];
  onApri: (a: never) => void;
  onFatto: () => void;
  onSposta: (a: never, giorni: number, copia: boolean) => void;
}) {
  const { ruolo } = useUtente();
  const ufficio = ruolo === "amministratore" || ruolo === "ufficio";
  const { nomi, tecnici } = useUtenti();
  const [uscita, setUscita] = useState<string | null>(null);
  const [nuova, setNuova] = useState<Partial<Uscita> | null>(null);
  const [aa, mm, gg] = dal.split("-").map(Number);
  const giorni = Array.from({ length: quanti }, (_, i) => new Date(aa, mm - 1, gg + i));
  const da = giorno(giorni[0]);
  const a = giorno(giorni[giorni.length - 1]);
  const { data: squadre = [] } = useQuery({ queryKey: ["cantieri", "squadre"], queryFn: elencoSquadre });
  const { data: uscite = [] } = useQuery({ queryKey: ["cantieri", "uscite", da, a], queryFn: () => elencoUscite({ dal: da, al: a }) });
  const { data: presenze = [] } = useQuery({ queryKey: ["cantieri", "presenze", "periodo", da, a], queryFn: () => elencoPresenze({ dal: da, al: a }), enabled: ufficio });

  const normali = ruolo === "cantiere" ? [] : appuntamenti.filter((x) => x.modulo !== MODULO);
  const persone = ruolo === "cantiere" ? [] : utenti.map((u) => ({ id: u.id, nome: `${u.nome} ${u.cognome}`.trim(), ruolo: u.ruolo }));
  const righe = aggiungiAppuntamenti(righeSquadre(squadre, tecnici, uscite, nomi), squadre, normali, persone, nomi).filter(
    (r) => (r.tipo !== "altri" && r.tipo !== "persona") || r.appuntamenti.length,
  );
  const chiudi = () => {
    setUscita(null);
    setNuova(null);
    onFatto();
  };
  return (
    <>
      <GrigliaSquadre
        giorni={giorni}
        righe={righe}
        nomi={nomi}
        presenze={presenze}
        modificabile={ufficio}
        onApriUscita={(u) => ufficio && setUscita(u.id)}
        onNuova={(g, iniziale) => setNuova({ dal: g, al: g, ...iniziale })}
        onApriAppuntamento={(id) => {
          const trovato = appuntamenti.find((x) => x.id === id);
          if (trovato) onApri(trovato as never);
        }}
        onSpostata={onFatto}
        onSpostaAppuntamento={(id, giorni, copia) => {
          const trovato = appuntamenti.find((x) => x.id === id);
          if (trovato) onSposta(trovato as never, giorni, copia);
        }}
      />
      <Modal opened={!!uscita || !!nuova} onClose={() => chiudi()} title={uscita ? "Uscita in cantiere" : "Pianifica uscita"} size={720}>
        {(uscita || nuova) && <DialogoPianifica uscitaId={uscita ?? undefined} iniziale={nuova ?? undefined} onFatto={chiudi} />}
      </Modal>
    </>
  );
}
