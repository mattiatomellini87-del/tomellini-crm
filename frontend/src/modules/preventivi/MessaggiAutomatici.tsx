import { Button, Group, Paper, Text } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { formattaData } from "../../core/formati";
import { avvisaErrore } from "../../core/notifiche";
import { fermaMessaggi, leggiMessaggi } from "./api";
import { TIPI_INVIO } from "./etichette";

/** Prossimo messaggio automatico al cliente, o perché non ne partono (spec 04 §4.10). */
export function MessaggiAutomatici({ preventivoId }: { preventivoId: string }) {
  const qc = useQueryClient();
  const chiave = ["preventivi", "messaggi", preventivoId];
  const { data: m } = useQuery({ queryKey: chiave, queryFn: () => leggiMessaggi(preventivoId) });
  const ferma = useMutation({
    mutationFn: (fermi: boolean) => fermaMessaggi(preventivoId, fermi),
    onSuccess: (r) => qc.setQueryData(chiave, r),
    onError: avvisaErrore,
  });
  if (!m?.visibile) return null;
  return (
    <Paper withBorder p="xs">
      <Group justify="space-between">
        <Text size="sm">
          <b>Messaggi automatici:</b>{" "}
          {m.prossimo && m.prossimo_il ? `${TIPI_INVIO[m.prossimo]} il ${formattaData(m.prossimo_il)}` : m.motivo}
        </Text>
        {m.fermati_il ? (
          <Button size="xs" variant="default" loading={ferma.isPending} onClick={() => ferma.mutate(false)}>
            Riprendi i messaggi
          </Button>
        ) : (
          m.prossimo && (
            <Button size="xs" variant="default" loading={ferma.isPending} onClick={() => ferma.mutate(true)}>
              Ferma i messaggi
            </Button>
          )
        )}
      </Group>
    </Paper>
  );
}
