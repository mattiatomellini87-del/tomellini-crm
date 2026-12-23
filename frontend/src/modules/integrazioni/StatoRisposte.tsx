import { useEffect, useRef } from "react";
import { Button, Group, Text } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { formattaOra } from "../../core/formati";
import { avvisaErrore } from "../../core/notifiche";
import { risposteWhatsApp, riprovaRisposta } from "./api";

const ETICHETTE: Record<string, string> = { inviato: "inviato", consegnato: "consegnato", letto: "letto" };

/** Risposte dal CRM a un numero: in partenza, non riuscite (con Riprova) e consegna dell'ultima (spec 07 §4.3). */
export function StatoRisposte({ numero }: { numero: string }) {
  const qc = useQueryClient();
  const chiave = ["integrazioni", "risposte", numero];
  const { data = [] } = useQuery({
    queryKey: chiave,
    queryFn: () => risposteWhatsApp(numero),
    refetchInterval: (q) => (q.state.data?.some((r) => r.stato === "in_coda") ? 3_000 : 30_000),
  });
  const riprova = useMutation({
    mutationFn: riprovaRisposta,
    onSettled: () => qc.invalidateQueries({ queryKey: chiave }),
    onError: avvisaErrore,
  });

  // Appena un messaggio parte, compare nella conversazione.
  const inCoda = data.filter((r) => r.stato === "in_coda").length;
  const prima = useRef(inCoda);
  useEffect(() => {
    if (inCoda < prima.current) qc.invalidateQueries({ queryKey: ["anagrafiche"] });
    prima.current = inCoda;
  }, [inCoda, qc]);

  const contenuto = (r: { testo: string | null; allegati: number }) => r.testo || (r.allegati ? "Allegato" : "");
  const ultima = data[0];
  return (
    <>
      {data
        .filter((r) => r.stato === "in_coda" || r.stato === "errore")
        .map((r) => (
          <Group key={r.id} gap={8} wrap="nowrap">
            <Text size="xs" fw={600} c={r.stato === "errore" ? "red" : "dimmed"} style={{ whiteSpace: "nowrap" }}>
              {r.stato === "errore" ? "Non inviato" : "In partenza…"}
            </Text>
            <Text size="xs" truncate flex={1} title={contenuto(r)}>
              {contenuto(r)}
            </Text>
            {r.errore && (
              <Text size="xs" c="dimmed" truncate maw="40%" title={r.errore}>
                {r.errore}
              </Text>
            )}
            {r.stato === "errore" && (
              <Button size="compact-xs" variant="default" loading={riprova.isPending} onClick={() => riprova.mutate(r.id)}>
                Riprova
              </Button>
            )}
          </Group>
        ))}
      {ultima && ETICHETTE[ultima.stato] && (
        <Text size="xs" c="dimmed" ta="right">
          Ultima risposta delle {formattaOra(ultima.creato_il)}: {ETICHETTE[ultima.stato]}
        </Text>
      )}
    </>
  );
}
