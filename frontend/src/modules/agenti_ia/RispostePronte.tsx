import type { ReactNode } from "react";
import { Stack, Text } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useUtente } from "../../core/autenticazione";
import { BozzaMessaggio } from "../../core/BozzaMessaggio";
import { avvisaErrore } from "../../core/notifiche";
import { rispostaInviata, risposteProntePercorsi, saltaRisposta, type Percorso, type RispostaPronta as Risposta } from "./api";
import { CHIAVE, Cliente, LAVORI } from "./comuni";

/** Prima risposta preparata dal CRM: la invia una persona da WhatsApp (spec 08 §4.6). */
export function RispostaPronta({ p, r, titolo }: { p: Percorso; r: Risposta; titolo?: ReactNode }) {
  const qc = useQueryClient();
  const registra = useMutation({
    mutationFn: (testo: string | null) => (testo === null ? saltaRisposta(p.id) : rispostaInviata(p.id, { passo: r.passo, testo })),
    onSettled: () => {
      qc.invalidateQueries({ queryKey: CHIAVE });
      qc.invalidateQueries({ queryKey: ["anagrafiche"] });
    },
    onError: avvisaErrore,
  });
  return (
    <BozzaMessaggio
      titolo={titolo}
      tipo="Prima risposta"
      canale={r.canale}
      destinatario={p.numero}
      testo={r.testo}
      occupato={registra.isPending}
      onInviato={(testo) => registra.mutate(testo)}
      onSalta={() => registra.mutate(null)}
    />
  );
}

/** Prime risposte in Anagrafiche, "Da inviare". L'Agente vede la pagina ma non queste. */
export function usaRispostePronte() {
  const { ruolo } = useUtente();
  return useQuery({
    queryKey: [...CHIAVE, "pronte"],
    queryFn: risposteProntePercorsi,
    enabled: ruolo === "amministratore" || ruolo === "ufficio",
    refetchInterval: 30_000,
  });
}

export function RispostePronte() {
  const { data = [], isError } = usaRispostePronte();
  if (isError) return <Text c="red">Le prime risposte non si caricano: riprova tra poco.</Text>;
  if (!data.length) return null;
  return (
    <Stack gap={8}>
      {data.map(
        (p) =>
          p.risposta && (
            <RispostaPronta
              key={p.id + p.risposta.testo}
              p={p}
              r={p.risposta}
              titolo={
                <Text size="sm">
                  <Cliente p={p} />
                  {p.lavoro && ` · ${LAVORI[p.lavoro]}`}
                </Text>
              }
            />
          ),
      )}
    </Stack>
  );
}
