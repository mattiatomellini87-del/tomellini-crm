import { useState } from "react";
import { ActionIcon, Badge, Button, Group, Paper, Stack, Text, TextInput, Textarea } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { formattaTelefono } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { chiamateInArrivo, creaSoggettoDaChiamata, mieiInterni, salvaNotaChiamata, type ChiamataInArrivo } from "./api";

const CHIAVE_CHIUSE = "tomellini.chiamate-chiuse";
const TITOLI = {
  squilla: "Chiamata in arrivo",
  in_corso: "Chiamata in corso",
  finita: "Chiamata finita",
} as const;

function leggiChiuse(): string[] {
  try {
    return JSON.parse(sessionStorage.getItem(CHIAVE_CHIUSE) ?? "[]");
  } catch {
    return [];
  }
}

/**
 * Finestra delle chiamate in arrivo (specifica 07, §4.2): mentre squilla la vedono tutti gli utenti
 * dei telefoni che squillano, poi solo chi risponde. Si mostra solo a chi ha un interno con gli avvisi.
 */
export function FinestraChiamata() {
  const { data: interni = [] } = useQuery({
    queryKey: ["integrazioni", "miei-interni"],
    queryFn: mieiInterni,
    staleTime: 5 * 60_000,
  });
  const attiva = interni.some((i) => i.avvisi);
  const { data: chiamate = [] } = useQuery({
    queryKey: ["integrazioni", "in-arrivo"],
    queryFn: chiamateInArrivo,
    enabled: attiva,
    refetchInterval: 2000,
    refetchIntervalInBackground: true,
  });
  const [chiuse, setChiuse] = useState<string[]>(leggiChiuse);
  const chiudi = (callid: string) => {
    const nuove = [...chiuse, callid].slice(-50);
    sessionStorage.setItem(CHIAVE_CHIUSE, JSON.stringify(nuove));
    setChiuse(nuove);
  };

  const visibili = chiamate.filter((c) => !chiuse.includes(c.callid)).slice(-3);
  if (!attiva || visibili.length === 0) return null;
  return (
    <Stack
      gap="xs"
      style={{
        position: "fixed",
        right: 16,
        bottom: 16,
        width: 340,
        zIndex: 300,
      }}
    >
      {visibili.map((c) => (
        <Chiamata key={c.callid} chiamata={c} onChiudi={() => chiudi(c.callid)} />
      ))}
    </Stack>
  );
}

function Chiamata({ chiamata: c, onChiudi }: { chiamata: ChiamataInArrivo; onChiudi: () => void }) {
  const naviga = useNavigate();
  const qc = useQueryClient();
  const [dati, setDati] = useState({ nome: "", cognome: "", ditta: "" });
  const [nota, setNota] = useState("");
  const aggiorna = () => qc.invalidateQueries({ queryKey: ["integrazioni", "in-arrivo"] });

  const crea = useMutation({
    mutationFn: () => creaSoggettoDaChiamata(c.numero ?? "", dati),
    onSuccess: () => {
      avvisaOk("Anagrafica creata");
      aggiorna();
    },
    onError: avvisaErrore,
  });
  const salvaNota = useMutation({
    mutationFn: () => salvaNotaChiamata(c.soggetto_id!, nota.trim()),
    onSuccess: () => {
      avvisaOk("Nota salvata");
      onChiudi();
    },
    onError: avvisaErrore,
  });
  const compilato = Object.values(dati).some((v) => v.trim());

  return (
    <Paper shadow="lg" withBorder p="sm" radius="md">
      <Stack gap="xs">
        <Group justify="space-between" wrap="nowrap">
          <Badge color={c.stato === "squilla" ? "orange" : c.stato === "in_corso" ? "green" : "gray"}>
            {TITOLI[c.stato]}
          </Badge>
          <ActionIcon variant="subtle" color="gray" onClick={onChiudi} aria-label="Chiudi">
            ✕
          </ActionIcon>
        </Group>
        <Text fw={700}>{c.numero ? formattaTelefono(c.numero) : "Numero nascosto"}</Text>

        {c.soggetto_id ? (
          <Group justify="space-between" wrap="nowrap">
            <Text>{c.soggetto_nome}</Text>
            <Button size="xs" variant="light" onClick={() => naviga(`/anagrafiche/${c.soggetto_id}`)}>
              Apri scheda
            </Button>
          </Group>
        ) : c.numero ? (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              crea.mutate();
            }}
          >
            <Stack gap={6}>
              <Text size="sm" c="dimmed">
                Numero nuovo: chi chiama?
              </Text>
              <Group grow gap={6}>
                <TextInput
                  size="xs"
                  placeholder="Nome"
                  value={dati.nome}
                  onChange={(e) => setDati({ ...dati, nome: e.currentTarget.value })}
                />
                <TextInput
                  size="xs"
                  placeholder="Cognome"
                  value={dati.cognome}
                  onChange={(e) => setDati({ ...dati, cognome: e.currentTarget.value })}
                />
              </Group>
              <TextInput
                size="xs"
                placeholder="Ditta"
                value={dati.ditta}
                onChange={(e) => setDati({ ...dati, ditta: e.currentTarget.value })}
              />
              <Button size="xs" type="submit" disabled={!compilato} loading={crea.isPending}>
                Salva
              </Button>
            </Stack>
          </form>
        ) : null}

        {c.stato === "finita" && c.soggetto_id && (
          <Stack gap={6}>
            <Textarea
              size="xs"
              autosize
              minRows={2}
              placeholder="Esito della chiamata (es. vuole un preventivo)"
              value={nota}
              onChange={(e) => setNota(e.currentTarget.value)}
            />
            <Button size="xs" disabled={!nota.trim()} loading={salvaNota.isPending} onClick={() => salvaNota.mutate()}>
              Salva nota
            </Button>
          </Stack>
        )}
      </Stack>
    </Paper>
  );
}
