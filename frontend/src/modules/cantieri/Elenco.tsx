import { useState } from "react";
import { Anchor, Badge, Button, Group, Modal, Select, Stack, Table, Text, TextInput, Title } from "@mantine/core";
import { useDebouncedValue } from "@mantine/hooks";
import { keepPreviousData, useMutation, useQuery } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { Pagina, Scorre } from "../../core/Pagina";
import { formattaData } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { commesseLibere, creaCantiere, elencoCantieri, leggiCliente, noteDaFare, cerca, type StatoCantiere } from "./api";
import { STATI_CANTIERE, indirizzo, linkMaps } from "./etichette";

function NuovoCantiere({ onChiudi }: { onChiudi: () => void }) {
  const naviga = useNavigate();
  const { data: commesse = [], error } = useQuery({ queryKey: ["cantieri", "commesse-libere"], queryFn: commesseLibere });
  const [commessaId, setCommessaId] = useState<string | null>(null);
  const [nome, setNome] = useState("");
  const scelta = commesse.find((c) => c.com_com_id === commessaId);
  const { data: cliente } = useQuery({
    queryKey: ["cantieri", "cliente", scelta?.dati.cliente_id],
    queryFn: () => leggiCliente(scelta!.dati.cliente_id!),
    enabled: !!scelta?.dati.cliente_id,
  });
  const [indirizzoId, setIndirizzoId] = useState<string | null>(null);
  const ind = cliente?.indirizzi.find((i) => i.id === (indirizzoId ?? scelta?.dati.indirizzo_id));

  const crea = useMutation({
    mutationFn: () =>
      creaCantiere({
        com_com_id: commessaId,
        nome: nome.trim() || scelta?.dati.titolo || "Cantiere",
        ana_sog_id: scelta?.dati.cliente_id ?? null,
        ana_ind_id: ind?.id ?? null,
        via: ind?.via ?? null,
        cap: ind?.cap ?? null,
        comune: ind?.comune ?? null,
        provincia: ind?.provincia ?? null,
        lat: ind?.lat ?? null,
        lng: ind?.lng ?? null,
      }),
    onSuccess: (c) => {
      avvisaOk(`Cantiere ${c.codice} creato`);
      naviga(`/cantieri/${c.id}`);
    },
    onError: avvisaErrore,
  });

  return (
    <Stack>
      {error && <Text c="red">{(error as Error).message}</Text>}
      <Select
        label="Commessa"
        required
        searchable
        placeholder={commesse.length ? "Scegli la commessa" : "Nessuna commessa aperta senza cantiere"}
        data={commesse.map((c) => ({ value: c.com_com_id, label: `${c.dati.numero ?? ""} · ${c.dati.titolo ?? ""}` }))}
        value={commessaId}
        onChange={(v) => {
          setCommessaId(v);
          setIndirizzoId(null);
          setNome(commesse.find((c) => c.com_com_id === v)?.dati.titolo ?? "");
        }}
      />
      <TextInput label="Nome del cantiere" value={nome} onChange={(e) => setNome(e.currentTarget.value)} />
      {cliente && (
        <>
          <Text size="sm">
            Cliente: <b>{cliente.denominazione}</b>
          </Text>
          <Select
            label="Indirizzo del cantiere"
            description="Solo questo indirizzo lo vedranno i tecnici"
            placeholder={cliente.indirizzi.length ? "Scegli l'indirizzo dei lavori" : "Il cliente non ha indirizzi: scrivilo nella scheda del cantiere"}
            data={cliente.indirizzi.map((i) => ({ value: i.id, label: `${indirizzo(i) || i.tipo} (${i.tipo})` }))}
            value={ind?.id ?? null}
            onChange={setIndirizzoId}
          />
        </>
      )}
      <Group justify="flex-end">
        <Button variant="default" onClick={onChiudi}>
          Annulla
        </Button>
        <Button color="green" disabled={!commessaId} loading={crea.isPending} onClick={() => crea.mutate()}>
          Crea cantiere
        </Button>
      </Group>
    </Stack>
  );
}

const ETICHETTE_RISULTATO: Record<string, string> = {
  cantiere: "Cantiere",
  presenza: "Ore",
  lavoro: "Lavoro non in elenco",
  pianificazione: "Uscita",
  scontrino: "Scontrino",
};

/** Elenco dei cantieri con la ricerca generale (proposta approvata il 26/12/2026). */
export function Elenco() {
  const naviga = useNavigate();
  const [testo, setTesto] = useState("");
  const [cercato] = useDebouncedValue(testo.trim(), 300);
  const [stato, setStato] = useState<string | null>(null);
  const [nuovo, setNuovo] = useState(false);
  const { data: cantieri = [] } = useQuery({
    queryKey: ["cantieri", "elenco", stato],
    queryFn: () => elencoCantieri({ stato }),
    placeholderData: keepPreviousData,
  });
  const { data: risultati = [] } = useQuery({
    queryKey: ["cantieri", "cerca", cercato],
    queryFn: () => cerca(cercato),
    enabled: cercato.length >= 2,
  });
  const { data: note = [] } = useQuery({ queryKey: ["cantieri", "note-da-fare"], queryFn: noteDaFare });
  const idTrovati = new Set(risultati.map((r) => r.can_can_id));
  const mostrati = cercato.length >= 2 ? cantieri.filter((c) => idTrovati.has(c.id)) : cantieri;
  const altri = cercato.length >= 2 ? risultati.filter((r) => r.tipo !== "cantiere") : [];

  return (
    <Pagina
      titolo={<Title order={2}>Cantieri</Title>}
      azioni={
        <>
          {note.length > 0 && (
            <Button color="orange" component={Link} to="/cantieri/da-fare">
              Da fare ({note.length})
            </Button>
          )}
          <Button variant="default" component={Link} to="/cantieri/pianificazione">
            Squadre e pianificazione
          </Button>
          <Button variant="default" component={Link} to="/cantieri/presenze">
            Presenze
          </Button>
          <Button variant="default" component={Link} to="/cantieri/foto">
            Foto e video
          </Button>
          <Button variant="default" component={Link} to="/cantieri/scontrini">
            Scontrini da controllare
          </Button>
          <Button onClick={() => setNuovo(true)}>Nuovo cantiere</Button>
        </>
      }
    >
      <Group align="flex-end">
        <TextInput
          label="Cerca"
          placeholder="Cantiere, cliente, indirizzo, tecnico, note, lavori non in elenco"
          value={testo}
          onChange={(e) => setTesto(e.currentTarget.value)}
          style={{ flex: 1 }}
        />
        <Select
          label="Stato"
          clearable
          placeholder="Tutti"
          w={180}
          data={Object.entries(STATI_CANTIERE).map(([value, s]) => ({ value, label: s.etichetta }))}
          value={stato}
          onChange={setStato}
        />
      </Group>
      <Scorre>
        <Table striped highlightOnHover stickyHeader>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Codice</Table.Th>
              <Table.Th>Cantiere</Table.Th>
              <Table.Th>Cliente</Table.Th>
              <Table.Th>Commessa</Table.Th>
              <Table.Th>Indirizzo</Table.Th>
              <Table.Th>Stato</Table.Th>
              <Table.Th>Inizio previsto</Table.Th>
              <Table.Th />
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {mostrati.map((c) => (
              <Table.Tr key={c.id} style={{ cursor: "pointer" }} onClick={() => naviga(`/cantieri/${c.id}`)}>
                <Table.Td fw={600}>{c.codice}</Table.Td>
                <Table.Td>{c.nome}</Table.Td>
                <Table.Td>{c.cliente ?? ""}</Table.Td>
                <Table.Td>{c.commessa_numero ?? ""}</Table.Td>
                <Table.Td>{indirizzo(c)}</Table.Td>
                <Table.Td>
                  <Badge variant="light" color={STATI_CANTIERE[c.stato as StatoCantiere].colore}>
                    {STATI_CANTIERE[c.stato as StatoCantiere].etichetta}
                  </Badge>
                </Table.Td>
                <Table.Td>{c.data_inizio_prevista ? formattaData(c.data_inizio_prevista) : ""}</Table.Td>
                <Table.Td>
                  <Anchor href={linkMaps(c)} target="_blank" rel="noreferrer" size="sm" onClick={(e) => e.stopPropagation()}>
                    Apri in Maps
                  </Anchor>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
        {mostrati.length === 0 && (
          <Text c="dimmed" ta="center" mt="md">
            Nessun cantiere
          </Text>
        )}
        {altri.length > 0 && (
          <>
            <Title order={5} mt="md">
              Trovato anche in
            </Title>
            <Table>
              <Table.Tbody>
                {altri.map((r) => (
                  <Table.Tr
                    key={`${r.tipo}-${r.id}`}
                    style={{ cursor: r.can_can_id ? "pointer" : undefined }}
                    onClick={() => (r.can_can_id ? naviga(`/cantieri/${r.can_can_id}`) : naviga("/cantieri/presenze"))}
                  >
                    <Table.Td w={170}>
                      <Badge variant="light">{ETICHETTE_RISULTATO[r.tipo] ?? r.tipo}</Badge>
                    </Table.Td>
                    <Table.Td fw={600}>{r.titolo}</Table.Td>
                    <Table.Td>{r.dettaglio}</Table.Td>
                    <Table.Td w={110}>{r.data ? formattaData(r.data) : ""}</Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          </>
        )}
      </Scorre>
      <Modal opened={nuovo} onClose={() => setNuovo(false)} title="Nuovo cantiere">
        <NuovoCantiere onChiudi={() => setNuovo(false)} />
      </Modal>
    </Pagina>
  );
}
