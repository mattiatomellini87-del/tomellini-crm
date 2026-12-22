// Catalogo e listini (spec 03, §4.5). Prodotti divisi per i gruppi del listino importato, ognuno con
// "Modifica" che apre la scheda della sezione Articoli (Allegato R, 17/12/2026).
import { Accordion, Badge, Button, Group, Table, Text, Title } from "@mantine/core";
import { useQuery } from "@tanstack/react-query";
import { Link, Navigate } from "react-router-dom";
import { Pagina, Scorre } from "../../core/Pagina";
import { useUtente } from "../../core/autenticazione";
import { formattaData } from "../../core/formati";
import { elencoCategorie, elencoListini, elencoProdotti, type Categoria, type Prodotto } from "./api";
import { nomeUnita } from "./apiArticoli";

/** Gruppi del listino Tomellini (codice TOM_) per primi, nell'ordine del listino; poi quelli creati prima nel CRM. */
const ordinaGruppi = (a: Categoria, b: Categoria) =>
  Number(!a.codice.startsWith("TOM_")) - Number(!b.codice.startsWith("TOM_")) || a.ordine - b.ordine || a.nome.localeCompare(b.nome);

/** Catalogo e listini solo per l'Amministratore (Allegato H, 09/12/2026): gli altri tornano all'elenco. */
export function Catalogo() {
  if (useUtente().ruolo !== "amministratore") return <Navigate to="/configuratore" replace />;
  return <CatalogoListini />;
}

/** Prodotti del catalogo divisi per gruppo, e listini con la loro validità. */
function CatalogoListini() {
  const { data: categorie = [] } = useQuery({ queryKey: ["configuratore", "categorie"], queryFn: elencoCategorie });
  const { data: prodotti = [] } = useQuery({ queryKey: ["configuratore", "prodotti"], queryFn: elencoProdotti });
  const { data: listini = [] } = useQuery({ queryKey: ["configuratore", "listini"], queryFn: elencoListini });
  const perGruppo = (id: string): Prodotto[] => prodotti.filter((p) => p.categoria_id === id);
  const gruppi = [...categorie].sort(ordinaGruppi).filter((c) => perGruppo(c.id).length > 0);

  return (
    <Pagina
      titolo={<Title order={2}>Catalogo e listini</Title>}
      azioni={
        <>
          <Button variant="default" component={Link} to="/configuratore">
            Configurazioni
          </Button>
          <Button component={Link} to="/configuratore/articoli/nuovo">
            Nuovo articolo
          </Button>
        </>
      }
    >
      <Scorre>
        <Title order={4} mb="xs">
          Prodotti per gruppo
        </Title>
        <Accordion variant="separated" multiple mb="xl">
          {gruppi.map((g) => (
            <Accordion.Item key={g.id} value={g.id}>
              <Accordion.Control>
                <Group gap="sm">
                  <Text fw={600}>{g.nome}</Text>
                  <Badge variant="light" color="gray">
                    {perGruppo(g.id).length}
                  </Badge>
                </Group>
              </Accordion.Control>
              <Accordion.Panel>
                <Table striped fz="sm">
                  <Table.Tbody>
                    {perGruppo(g.id).map((p) => (
                      <Table.Tr key={p.id}>
                        <Table.Td w={220}>{p.codice_esterno ?? p.codice}</Table.Td>
                        <Table.Td>{p.nome}</Table.Td>
                        <Table.Td w={140}>{nomeUnita(p.unita_misura)}</Table.Td>
                        <Table.Td w={100} ta="right">
                          <Button size="compact-sm" variant="light" component={Link} to={`/configuratore/articoli/${p.id}`}>
                            Modifica
                          </Button>
                        </Table.Td>
                      </Table.Tr>
                    ))}
                  </Table.Tbody>
                </Table>
              </Accordion.Panel>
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
      </Scorre>
    </Pagina>
  );
}
