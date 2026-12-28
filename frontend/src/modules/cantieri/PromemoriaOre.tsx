import { useState } from "react";
import { Button, Group, Modal, Select, Stack, Text } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { avvisaErrore } from "../../core/notifiche";
import { mieOreMancanti, nonLavorato, type GiornoMancante, type MotivoNonLavorato } from "./api";
import { GIORNI, MOTIVI_NON_LAVORATO, dataBreve, nuovoId } from "./etichette";

let rimandato = false;

function Giorno({ g, onInserisci }: { g: GiornoMancante; onInserisci: (g: GiornoMancante) => void }) {
  const coda = useQueryClient();
  const [motivo, setMotivo] = useState<string | null>(null);
  const [scegli, setScegli] = useState(false);
  const dichiara = useMutation({
    mutationFn: () => nonLavorato({ id: nuovoId(), can_can_id: g.can_can_id, data: g.data, motivo: motivo as MotivoNonLavorato, note: null }),
    onSuccess: () => coda.invalidateQueries({ queryKey: ["cantieri"] }),
    onError: avvisaErrore,
  });
  return (
    <Stack gap={4} p="xs" style={{ border: "1px solid var(--mantine-color-orange-3)", borderRadius: 6 }}>
      <Text fw={700}>
        {GIORNI[new Date(g.data).getDay()]} {dataBreve(g.data)} · {g.cantiere_codice} {g.cantiere_nome}
      </Text>
      {scegli ? (
        <Group gap="xs" grow>
          <Select placeholder="Perché?" data={Object.entries(MOTIVI_NON_LAVORATO).map(([value, label]) => ({ value, label }))} value={motivo} onChange={setMotivo} />
          <Button color="green" disabled={!motivo} loading={dichiara.isPending} onClick={() => dichiara.mutate()}>
            Conferma
          </Button>
        </Group>
      ) : (
        <Group gap="xs" grow>
          <Button color="orange" onClick={() => onInserisci(g)}>
            Inserisci ore
          </Button>
          <Button variant="default" onClick={() => setScegli(true)}>
            Non ho lavorato
          </Button>
        </Group>
      )}
    </Stack>
  );
}

/** A ogni accesso, se mancano ore di giorni passati, il tecnico le vede subito (Mattia, 26/12/2026). */
export function PromemoriaOre({ onInserisci }: { onInserisci: (g: GiornoMancante) => void }) {
  const { data = [] } = useQuery({ queryKey: ["cantieri", "mie-ore-mancanti"], queryFn: mieOreMancanti });
  const [aperto, setAperto] = useState(!rimandato);
  const chiudi = () => {
    rimandato = true;
    setAperto(false);
  };
  return (
    <Modal opened={aperto && data.length > 0} onClose={chiudi} title={`Mancano le ore di ${data.length === 1 ? "un giorno" : `${data.length} giorni`}`} fullScreen={window.innerWidth < 600}>
      <Stack gap="xs">
        {data.map((g) => (
          <Giorno
            key={`${g.data}-${g.can_can_id}`}
            g={g}
            onInserisci={(x) => {
              chiudi();
              onInserisci(x);
            }}
          />
        ))}
        <Button variant="subtle" onClick={chiudi}>
          Più tardi
        </Button>
      </Stack>
    </Modal>
  );
}
