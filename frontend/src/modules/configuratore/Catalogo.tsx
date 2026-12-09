// Catalogo e listini (spec 03, §4.5). Per ora in sola lettura: le schermate per modificare
// prodotti, opzioni, regole e listini arriveranno con i prossimi prodotti.
import { useState } from "react";
import { Accordion, Badge, Button, Group, Stack, Table, Text, Title } from "@mantine/core";
import { useQuery } from "@tanstack/react-query";
import { Link, Navigate } from "react-router-dom";
import { useUtente } from "../../core/autenticazione";
import { formattaData } from "../../core/formati";
import { elencoCategorie, elencoListini, elencoProdotti, leggiProdotto, type Prodotto } from "./api";

const TIPI: Record<string, string> = {
  scelta_singola: "Scelta singola",
  scelta_multipla: "Scelta multipla",
  numero: "Numero",
  testo: "Testo",
};

const limite = (min: number | null, max: number | null) =>
  min === null && max === null ? "—" : `${min ?? "—"} – ${max ?? "—"} mm`;

function DettaglioProdotto({ prodotto }: { prodotto: Prodotto }) {
  const { data } = useQuery({ queryKey: ["configuratore", "prodotto", prodotto.id], queryFn: () => leggiProdotto(prodotto.id) });
  return (
    <Stack gap="xs">
      <Text size="sm">{prodotto.descrizione}</Text>
      <Text size="sm" c="dimmed">
        Sistema {prodotto.sistema ?? "—"} · materiale {prodotto.materiale ?? "—"} · larghezza {limite(prodotto.larghezza_min_mm, prodotto.larghezza_max_mm)} ·
        altezza {limite(prodotto.altezza_min_mm, prodotto.altezza_max_mm)}
        {prodotto.peso_anta_max_kg ? ` · peso anta max ${Number(prodotto.peso_anta_max_kg)} kg` : ""}
      </Text>
      <Table fz="sm">
        <Table.Thead>
          <Table.Tr>
            <Table.Th>Opzione</Table.Th>
            <Table.Th>Tipo</Table.Th>
            <Table.Th>Valori</Table.Th>
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {(data?.opzioni ?? []).map((o) => (
            <Table.Tr key={o.id}>
              <Table.Td>
                {o.nome}
                {o.obbligatoria && <Text span c="red"> *</Text>}
              </Table.Td>
              <Table.Td>{TIPI[o.tipo] ?? o.tipo}</Table.Td>
              <Table.Td>
                <Group gap={4}>
                  {o.valori.map((v) => (
                    <Badge key={v.id} tt="none" variant={v.id === o.predefinito_id ? "filled" : "light"} color="gray">
                      {v.nome}
                    </Badge>
                  ))}
                </Group>
              </Table.Td>
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
    </Stack>
  );
}

/** Catalogo e listini solo per l'Amministratore (Allegato H, 09/12/2026): gli altri tornano all'elenco. */
export function Catalogo() {
  if (useUtente().ruolo !== "amministratore") return <Navigate to="/configuratore" replace />;
  return <CatalogoListini />;
}

/** Prodotti del catalogo con opzioni e valori, e listini con la loro validità. */
function CatalogoListini() {
  const { data: categorie = [] } = useQuery({ queryKey: ["configuratore", "categorie"], queryFn: elencoCategorie });
  const { data: prodotti = [] } = useQuery({ queryKey: ["configuratore", "prodotti"], queryFn: elencoProdotti });
  const { data: listini = [] } = useQuery({ queryKey: ["configuratore", "listini"], queryFn: elencoListini });
  const [aperto, setAperto] = useState<string | null>(null);
  const nomeCategoria = (id: string) => categorie.find((c) => c.id === id)?.nome ?? "";

  return (
    <>
      <Group justify="space-between" mb="md">
        <Title order={2}>Catalogo e listini</Title>
        <Button variant="default" component={Link} to="/configuratore">
          Configurazioni
        </Button>
      </Group>

      <Title order={4} mb="xs">
        Prodotti
      </Title>
      <Accordion variant="separated" value={aperto} onChange={setAperto} mb="xl">
        {prodotti.map((p) => (
          <Accordion.Item key={p.id} value={p.id}>
            <Accordion.Control>
              <Group gap="sm">
                <Text fw={600}>{p.nome}</Text>
                <Text size="sm" c="dimmed">
                  {p.codice} · {nomeCategoria(p.categoria_id)}
                </Text>
              </Group>
            </Accordion.Control>
            <Accordion.Panel>{aperto === p.id && <DettaglioProdotto prodotto={p} />}</Accordion.Panel>
          </Accordion.Item>
        ))}
      </Accordion>

      <Title order={4} mb="xs">
        Listini
      </Title>
      <Table>
        <Table.Thead>
          <Table.Tr>
            <Table.Th>Codice</Table.Th>
            <Table.Th>Nome</Table.Th>
            <Table.Th>Valido dal</Table.Th>
            <Table.Th>Valido al</Table.Th>
            <Table.Th>Stato</Table.Th>
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {listini.map((l) => (
            <Table.Tr key={l.id}>
              <Table.Td>{l.codice}</Table.Td>
              <Table.Td>{l.nome}</Table.Td>
              <Table.Td>{formattaData(l.valido_dal)}</Table.Td>
              <Table.Td>{l.valido_al ? formattaData(l.valido_al) : "—"}</Table.Td>
              <Table.Td>
                <Badge variant="light" color={l.stato === "pubblicato" ? "green" : "gray"}>
                  {l.stato}
                </Badge>
              </Table.Td>
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
      <Text size="sm" c="dimmed" mt="md">
        La modifica di prodotti, regole e listini dalle schermate arriverà con i prossimi prodotti.
      </Text>
    </>
  );
}
