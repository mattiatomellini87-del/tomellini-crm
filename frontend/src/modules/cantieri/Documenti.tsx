import { useState } from "react";
import { Badge, Button, Checkbox, FileButton, Group, Modal, Select, Stack, Table, Text } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apriDocumento } from "../../core/api";
import { formattaData } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { caricaDocumento, collegaDocumento, documentiCantiere, documentiCliente, visibileTecnici, type Cantiere } from "./api";
import { CATEGORIE_DOCUMENTO, MAI_AI_TECNICI } from "./etichette";

const CATEGORIE = Object.entries(CATEGORIE_DOCUMENTO).map(([value, label]) => ({ value, label }));

function DaCliente({ cantiere, onFatto }: { cantiere: Cantiere; onFatto: () => void }) {
  const { data = [] } = useQuery({
    queryKey: ["cantieri", "documenti-cliente", cantiere.ana_sog_id],
    queryFn: () => documentiCliente(cantiere.ana_sog_id!),
    enabled: !!cantiere.ana_sog_id,
  });
  const [scelto, setScelto] = useState<string | null>(null);
  const [categoria, setCategoria] = useState<string | null>("progetto");
  const collega = useMutation({
    mutationFn: () => collegaDocumento(cantiere.id, scelto!, categoria!),
    onSuccess: () => {
      avvisaOk("Documento collegato alla commessa, senza copie");
      onFatto();
    },
    onError: avvisaErrore,
  });
  return (
    <Stack>
      <Select
        label="Documento della scheda cliente"
        searchable
        data={data.map((d) => ({ value: d.id, label: d.nome_originale }))}
        value={scelto}
        onChange={setScelto}
        nothingFoundMessage="Nessun documento"
      />
      <Select label="Tipo" data={CATEGORIE} value={categoria} onChange={setCategoria} />
      <Group justify="flex-end">
        <Button color="green" disabled={!scelto || !categoria} loading={collega.isPending} onClick={() => collega.mutate()}>
          Collega
        </Button>
      </Group>
    </Stack>
  );
}

/** Documenti della commessa visti dal cantiere: niente copie; la spunta decide cosa vedono i tecnici. */
export function Documenti({ cantiere }: { cantiere: Cantiere }) {
  const coda = useQueryClient();
  const { data = [], error } = useQuery({ queryKey: ["cantieri", "documenti", cantiere.id], queryFn: () => documentiCantiere(cantiere.id) });
  const [categoria, setCategoria] = useState<string | null>("progetto");
  const [daCliente, setDaCliente] = useState(false);
  const aggiorna = () => coda.invalidateQueries({ queryKey: ["cantieri", "documenti", cantiere.id] });
  const carica = useMutation({
    mutationFn: (file: File) => caricaDocumento(cantiere.id, categoria!, file),
    onSuccess: () => {
      avvisaOk("Documento caricato nella commessa");
      aggiorna();
    },
    onError: avvisaErrore,
  });
  const spunta = useMutation({
    mutationFn: ({ id, visibile }: { id: string; visibile: boolean }) => visibileTecnici(cantiere.id, id, visibile),
    onSuccess: aggiorna,
    onError: avvisaErrore,
  });

  return (
    <Stack gap="xs">
      <Group gap="xs" align="flex-end">
        <Select label="Tipo" w={200} data={CATEGORIE} value={categoria} onChange={setCategoria} />
        <FileButton onChange={(f) => f && carica.mutate(f)}>
          {(p) => (
            <Button {...p} loading={carica.isPending}>
              Carica
            </Button>
          )}
        </FileButton>
        {cantiere.ana_sog_id && (
          <Button variant="default" onClick={() => setDaCliente(true)}>
            Collega dalla scheda cliente
          </Button>
        )}
        <Text size="xs" c="dimmed">
          I disegni li vedono sempre i tecnici; fatture, ordini e accettazione mai.
        </Text>
      </Group>
      {error && <Text c="red">{(error as Error).message}</Text>}
      <Table striped>
        <Table.Thead>
          <Table.Tr>
            <Table.Th>Nome</Table.Th>
            <Table.Th>Tipo</Table.Th>
            <Table.Th>Caricato il</Table.Th>
            <Table.Th>Visibile ai tecnici</Table.Th>
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {data.map((d) => {
            const mai = MAI_AI_TECNICI.includes(d.categoria);
            const sempre = d.categoria === "progetto";
            return (
              <Table.Tr key={d.id}>
                <Table.Td>
                  <Button variant="subtle" size="compact-sm" onClick={() => apriDocumento(d.documento_id)}>
                    {d.nome_originale ?? "documento"}
                  </Button>
                </Table.Td>
                <Table.Td>
                  <Badge variant="light" color="gray">
                    {CATEGORIE_DOCUMENTO[d.categoria] ?? d.categoria}
                  </Badge>
                </Table.Td>
                <Table.Td>{d.creato_il ? formattaData(d.creato_il) : ""}</Table.Td>
                <Table.Td>
                  {mai ? (
                    <Text size="xs" c="dimmed">
                      mai
                    </Text>
                  ) : sempre ? (
                    <Text size="xs">sempre (disegno)</Text>
                  ) : (
                    <Checkbox checked={d.visibile_tecnici} onChange={(e) => spunta.mutate({ id: d.id, visibile: e.currentTarget.checked })} />
                  )}
                </Table.Td>
              </Table.Tr>
            );
          })}
        </Table.Tbody>
      </Table>
      <Modal opened={daCliente} onClose={() => setDaCliente(false)} title="Collega dalla scheda cliente">
        <DaCliente
          cantiere={cantiere}
          onFatto={() => {
            setDaCliente(false);
            aggiorna();
          }}
        />
      </Modal>
    </Stack>
  );
}
