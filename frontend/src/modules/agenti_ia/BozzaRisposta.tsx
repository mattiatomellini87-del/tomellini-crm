import { useEffect, useRef, useState } from "react";
import { Badge, Button, Loader, Text, TextInput } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { avvisaErrore } from "../../core/notifiche";
import { chiediBozza, percorsi, type BozzaRisposta as Bozza } from "./api";
import { CHIAVE, finito } from "./comuni";

/** Bozza dell'IA per rispondere a un cliente (spec 08 §4.4). Scrive nella casella di Anagrafiche, non invia niente. */
export function BozzaRisposta({
  soggettoId,
  numero,
  ultimoId,
  daRispondere,
  testo,
  onBozza,
}: {
  soggettoId: string | null;
  numero: string;
  ultimoId: string;
  daRispondere: boolean;
  testo: string;
  onBozza: (testo: string, sostituisci: boolean) => void;
}) {
  const qc = useQueryClient();
  const [istruzioni, setIstruzioni] = useState("");
  // Per un cliente nuovo il testo lo prepara la Prima risposta: qui la bozza si fa solo se richiesta.
  const { data: richieste, isError: senzaRichieste } = useQuery({ queryKey: [...CHIAVE, numero], queryFn: () => percorsi(numero), refetchInterval: 15_000 });
  const richiesta = richieste?.[0];
  const libera = senzaRichieste || (richieste !== undefined && !(richiesta && (richiesta.risposta || !finito(richiesta))));
  const chiave = ["agenti_ia", "bozza-risposta", soggettoId, numero, ultimoId];
  const { data, isFetching, isError } = useQuery({
    queryKey: chiave,
    queryFn: () => chiediBozza({ soggetto_id: soggettoId, numero }),
    enabled: daRispondere && libera,
    staleTime: Infinity, // vale finché il cliente non scrive altro
    gcTime: Infinity,
    retry: false,
    refetchOnWindowFocus: false,
  });

  const consegna = useRef(onBozza);
  consegna.current = onBozza;
  const proposta = data?.esito === "bozza" ? data.testo : null;
  useEffect(() => {
    if (proposta) consegna.current(proposta, false);
  }, [proposta]);

  const rifai = useMutation({
    mutationFn: () =>
      chiediBozza({ soggetto_id: soggettoId, numero, rifai: true, istruzioni: istruzioni.trim() || null, bozza_attuale: testo.trim() || null }),
    onSuccess: (b: Bozza) => {
      if (b.esito === "bozza") {
        onBozza(b.testo, true);
        setIstruzioni("");
      }
      qc.setQueryData(chiave, b);
    },
    onError: avvisaErrore,
  });

  const lavora = isFetching || rifai.isPending;
  const avviso = isError ? "La bozza dell'IA non è disponibile ora: scrivi tu la risposta." : data?.motivo;
  return (
    <>
      <Badge variant="light">{proposta !== null && proposta === testo ? "Bozza IA" : "IA"}</Badge>
      {data?.telefonare && (
        <Badge color="orange" variant="filled">
          Meglio telefonare
        </Badge>
      )}
      {lavora ? (
        <>
          <Loader size="xs" />
          <Text size="xs" c="dimmed">
            L'IA scrive la bozza…
          </Text>
        </>
      ) : (
        <>
          {avviso && data?.esito !== "bozza" && (
            <Text size="xs" c="dimmed">
              {avviso}
            </Text>
          )}
          <TextInput
            aria-label="Indicazioni per l'IA"
            placeholder="Di' all'IA cosa scrivere o cambiare…"
            w={280}
            maxLength={1000}
            value={istruzioni}
            onChange={(e) => setIstruzioni(e.currentTarget.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") rifai.mutate();
            }}
          />
          <Button variant="default" onClick={() => rifai.mutate()}>
            {testo.trim() ? "Rifai bozza" : "Scrivi bozza"}
          </Button>
        </>
      )}
    </>
  );
}
