import { useState } from "react";
import { ActionIcon, Badge, Button, Card, Group, Select, SimpleGrid, Stack, Switch, Text, TextInput, Title } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pagina, Scorre } from "../../core/Pagina";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { aggiungiMembro, creaSquadra, elencoSquadre, modificaSquadra, togliMembro, useUtenti, type Squadra } from "./api";

function SchedaSquadra({ s, nomi, tecnici }: { s: Squadra; nomi: Record<string, string>; tecnici: { value: string; label: string }[] }) {
  const coda = useQueryClient();
  const [nome, setNome] = useState(s.nome);
  const [nuovo, setNuovo] = useState<string | null>(null);
  const aggiorna = () => coda.invalidateQueries({ queryKey: ["cantieri", "squadre"] });
  const esegui = useMutation({ mutationFn: (f: () => Promise<unknown>) => f(), onSuccess: aggiorna, onError: avvisaErrore });
  const sciolta = s.stato === "sciolta";

  return (
    <Card withBorder padding="sm" style={{ opacity: sciolta ? 0.6 : 1 }}>
      <Stack gap="xs">
        <Group gap="xs">
          <TextInput size="xs" value={nome} onChange={(e) => setNome(e.currentTarget.value)} style={{ flex: 1 }} disabled={sciolta} />
          {nome.trim() && nome !== s.nome && (
            <Button size="xs" onClick={() => esegui.mutate(() => modificaSquadra(s.id, { nome: nome.trim() }))}>
              Rinomina
            </Button>
          )}
          {sciolta && <Badge color="gray">sciolta</Badge>}
        </Group>
        <Select
          size="xs"
          label="Caposquadra"
          clearable
          disabled={sciolta}
          data={s.membri.map((m) => ({ value: m, label: nomi[m] ?? "…" }))}
          value={s.caposquadra_id}
          onChange={(v) => esegui.mutate(() => modificaSquadra(s.id, { caposquadra_id: v }))}
        />
        <Stack gap={2}>
          {s.membri.map((m) => (
            <Group key={m} justify="space-between">
              <Text size="sm">
                {nomi[m] ?? "…"} {m === s.caposquadra_id && <Badge size="xs">caposquadra</Badge>}
              </Text>
              {!sciolta && (
                <ActionIcon size="sm" variant="subtle" color="gray" aria-label="Togli" onClick={() => esegui.mutate(() => togliMembro(s.id, m))}>
                  ×
                </ActionIcon>
              )}
            </Group>
          ))}
        </Stack>
        {!sciolta && (
          <Group gap="xs">
            <Select
              size="xs"
              placeholder="Aggiungi tecnico"
              searchable
              data={tecnici.filter((t) => !s.membri.includes(t.value))}
              value={nuovo}
              onChange={setNuovo}
              style={{ flex: 1 }}
            />
            <Button
              size="xs"
              color="green"
              disabled={!nuovo}
              onClick={() => {
                esegui.mutate(() => aggiungiMembro(s.id, nuovo!));
                setNuovo(null);
              }}
            >
              Aggiungi
            </Button>
          </Group>
        )}
        <Group justify="flex-end">
          {sciolta ? (
            <Button size="xs" variant="default" onClick={() => esegui.mutate(() => modificaSquadra(s.id, { sciolta: false }))}>
              Riattiva
            </Button>
          ) : (
            <Button size="xs" variant="default" onClick={() => esegui.mutate(() => modificaSquadra(s.id, { sciolta: true }))}>
              Sciogli
            </Button>
          )}
        </Group>
      </Stack>
    </Card>
  );
}

/** Squadre e tecnici (ruolo Cantiere). Sciogliere una squadra non cancella niente. */
export function Squadre() {
  const coda = useQueryClient();
  const { nomi, tecnici } = useUtenti();
  const { data: squadre = [] } = useQuery({ queryKey: ["cantieri", "squadre"], queryFn: elencoSquadre });
  const [nome, setNome] = useState("");
  const [sciolte, setSciolte] = useState(false);
  const crea = useMutation({
    mutationFn: () => creaSquadra(nome.trim()),
    onSuccess: (s) => {
      avvisaOk(`Squadra ${s.nome} creata`);
      setNome("");
      coda.invalidateQueries({ queryKey: ["cantieri", "squadre"] });
    },
    onError: avvisaErrore,
  });
  const opzioni = tecnici.map((t) => ({ value: t.id, label: nomi[t.id] }));
  const inSquadra = new Set(squadre.filter((s) => s.stato !== "sciolta").flatMap((s) => s.membri));

  return (
    <Pagina
      titolo={<Title order={2}>Squadre e tecnici</Title>}
      azioni={
        <>
          <TextInput size="xs" placeholder="Nome della nuova squadra" value={nome} onChange={(e) => setNome(e.currentTarget.value)} />
          <Button disabled={!nome.trim()} loading={crea.isPending} onClick={() => crea.mutate()}>
            Nuova squadra
          </Button>
        </>
      }
    >
      <Group justify="space-between">
        <Text size="sm">
          Tecnici (utenti con ruolo Cantiere): {tecnici.map((t) => nomi[t.id]).join(", ") || "nessuno, si aggiungono da Utenti"}
          {tecnici.some((t) => !inSquadra.has(t.id)) && ` · senza squadra: ${tecnici.filter((t) => !inSquadra.has(t.id)).map((t) => nomi[t.id]).join(", ")}`}
        </Text>
        <Switch size="xs" label="Mostra sciolte" checked={sciolte} onChange={(e) => setSciolte(e.currentTarget.checked)} />
      </Group>
      <Scorre>
        <SimpleGrid cols={{ base: 1, sm: 2, lg: 4 }}>
          {squadre
            .filter((s) => sciolte || s.stato !== "sciolta")
            .map((s) => (
              <SchedaSquadra key={s.id} s={s} nomi={nomi} tecnici={opzioni} />
            ))}
        </SimpleGrid>
      </Scorre>
    </Pagina>
  );
}
