import { useState } from "react";
import { Button, Group, Modal, Radio, Stack, Textarea } from "@mantine/core";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { segnaRifiutato, type MotivoRifiuto } from "./api";
import { MOTIVI_RIFIUTO, opzioni, vuotoANull } from "./etichette";

/** "Segna come rifiutato" con il motivo (spec 04 §4.10). */
export function Rifiuto({ preventivoId, onChiudi }: { preventivoId: string; onChiudi: () => void }) {
  const qc = useQueryClient();
  const [motivo, setMotivo] = useState<string | null>(null);
  const [nota, setNota] = useState("");
  const salva = useMutation({
    mutationFn: () => segnaRifiutato(preventivoId, { motivo: motivo as MotivoRifiuto, nota: vuotoANull(nota) }),
    onSuccess: () => {
      avvisaOk("Preventivo segnato come rifiutato");
      qc.invalidateQueries({ queryKey: ["preventivi"] });
      onChiudi();
    },
    onError: avvisaErrore,
  });
  return (
    <Modal opened onClose={onChiudi} title="Perché il cliente ha rifiutato?">
      <Stack>
        <Radio.Group value={motivo} onChange={setMotivo}>
          <Stack gap="xs">
            {opzioni(MOTIVI_RIFIUTO).map((m) => (
              <Radio key={m.value} value={m.value} label={m.label} />
            ))}
          </Stack>
        </Radio.Group>
        <Textarea label="Nota" autosize minRows={2} maxLength={1000} value={nota} onChange={(e) => setNota(e.currentTarget.value)} />
        <Group justify="flex-end">
          <Button variant="default" onClick={onChiudi}>
            Annulla
          </Button>
          <Button color="red" disabled={!motivo} loading={salva.isPending} onClick={() => salva.mutate()}>
            Segna come rifiutato
          </Button>
        </Group>
      </Stack>
    </Modal>
  );
}
