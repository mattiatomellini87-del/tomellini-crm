import { Loader, Stack, Text } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { BozzaMessaggio } from "../../core/BozzaMessaggio";
import { avvisaErrore } from "../../core/notifiche";
import { messaggiDaInviare, registraMessaggio, type MessaggioPronto as Pronto } from "./api";
import { TIPI_INVIO } from "./etichette";

const CHIAVE = ["preventivi", "da-inviare"];

export function MessaggioPronto({ m, conCliente }: { m: Pronto; conCliente?: boolean }) {
  const qc = useQueryClient();
  const registra = useMutation({
    mutationFn: (d: { inviato: boolean; testo?: string }) => registraMessaggio(m.versione_id, { tipo: m.tipo, ...d }),
    onSettled: () => qc.invalidateQueries({ queryKey: ["preventivi"] }),
    onError: avvisaErrore,
  });
  return (
    <BozzaMessaggio
      titolo={
        conCliente && (
          <Text size="sm">
            <Link to={`/anagrafiche/${m.soggetto_id}`}>
              <b>{m.cliente}</b>
            </Link>{" "}
            · <Link to={`/preventivi/${m.preventivo_id}`}>Preventivo {m.numero}</Link>
          </Text>
        )
      }
      tipo={TIPI_INVIO[m.tipo]}
      canale={m.canale === "a_mano" ? null : m.canale}
      destinatario={m.destinatario}
      oggetto={m.oggetto}
      testo={m.testo}
      occupato={registra.isPending}
      onInviato={(testo) => registra.mutate({ inviato: true, testo })}
      onSalta={() => registra.mutate({ inviato: false })}
    />
  );
}

export const usaMessaggiPronti = () => useQuery({ queryKey: CHIAVE, queryFn: messaggiDaInviare, refetchInterval: 60_000 });

/** Messaggi sui preventivi in Anagrafiche, "Da inviare" (spec 04 §4.10). */
export function MessaggiPronti() {
  const { data, isError } = usaMessaggiPronti();
  if (isError) return <Text c="red">I messaggi sui preventivi non si caricano: riprova tra poco.</Text>;
  if (!data) return <Loader size="sm" />;
  if (!data.length) return <Text c="dimmed">Nessun messaggio da inviare sui preventivi.</Text>;
  return (
    <Stack gap={8}>
      {data.map((m) => (
        <MessaggioPronto key={`${m.versione_id}${m.tipo}${m.testo}`} m={m} conCliente />
      ))}
    </Stack>
  );
}
