import { Button, Group, Paper, Text } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { formattaData } from "../../core/formati";
import { avvisaErrore } from "../../core/notifiche";
import { fermaMessaggi, leggiMessaggi } from "./api";
import { TIPI_INVIO } from "./etichette";
import { MessaggioPronto } from "./MessaggiPronti";

/** Messaggio pronto per il cliente, prossimo previsto o perché non ce ne sono (spec 04 §4.10). */
export function MessaggiPreventivo({ preventivoId }: { preventivoId: string }) {
  const qc = useQueryClient();
  const chiave = ["preventivi", "messaggi", preventivoId];
  const { data: m } = useQuery({ queryKey: chiave, queryFn: () => leggiMessaggi(preventivoId) });
  const ferma = useMutation({
    mutationFn: (fermi: boolean) => fermaMessaggi(preventivoId, fermi),
    onSuccess: (r) => qc.setQueryData(chiave, r),
    onError: avvisaErrore,
  });
  if (!m?.visibile) return null;
  if (m.pronto) return <MessaggioPronto key={m.pronto.tipo + m.pronto.testo} m={m.pronto} />;
  return (
    <Paper withBorder p="xs">
      <Group justify="space-between">
        <Text size="sm">
          <b>Messaggi da inviare:</b>{" "}
          {m.prossimo && m.prossimo_il ? `${TIPI_INVIO[m.prossimo]}, pronto il ${formattaData(m.prossimo_il)}` : m.motivo}
        </Text>
        {m.fermati_il ? (
          <Button size="xs" variant="default" loading={ferma.isPending} onClick={() => ferma.mutate(false)}>
            Prepara di nuovo
          </Button>
        ) : (
          m.prossimo && (
            <Button size="xs" variant="default" loading={ferma.isPending} onClick={() => ferma.mutate(true)}>
              Non preparare altri messaggi
            </Button>
          )
        )}
      </Group>
    </Paper>
  );
}
