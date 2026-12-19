// Vista ridotta delle anagrafiche per il ruolo Cantiere (spec 01 §10, decisione del 18/12/2026):
// nome e cognome o ragione sociale, indirizzi, telefoni fissi e cellulari, referenti e foto. Nient'altro.
import { useEffect, useState } from "react";
import { Alert, Anchor, Badge, Button, Group, Image, Paper, SimpleGrid, Stack, Table, Text, TextInput, Title } from "@mantine/core";
import { useDebouncedValue } from "@mantine/hooks";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Link, useNavigate, useParams } from "react-router-dom";
import { apriDocumento, leggiToken } from "../../core/api";
import { formattaTelefono } from "../../core/formati";
import { avvisaErrore } from "../../core/notifiche";
import {
  cercaSoggettiCantiere,
  fotoSoggetto,
  leggiSoggettoCantiere,
  type Documento,
  type ReferenteCantiere,
  type TelefonoCantiere,
} from "./api";
import { TIPI, TIPI_INDIRIZZO, TIPI_RECAPITO } from "./etichette";

const PER_PAGINA = 50;

export function ElencoCantiere() {
  const naviga = useNavigate();
  const [testo, setTesto] = useState("");
  const [cerca] = useDebouncedValue(testo, 300);
  const [pagina, setPagina] = useState(0);
  const filtri = { testo: cerca.trim() || undefined, limite: PER_PAGINA, salta: pagina * PER_PAGINA };
  const { data: soggetti = [], isFetching } = useQuery({
    queryKey: ["anagrafiche", "cantiere", "soggetti", filtri],
    queryFn: () => cercaSoggettiCantiere(filtri),
    placeholderData: keepPreviousData,
  });

  return (
    <>
      <Title order={2} mb="md">
        Anagrafiche
      </Title>
      <TextInput
        label="Cerca"
        placeholder="Nome, ragione sociale, telefono…"
        value={testo}
        onChange={(e) => {
          setTesto(e.currentTarget.value);
          setPagina(0);
        }}
        mb="md"
      />
      <Table striped highlightOnHover>
        <Table.Thead>
          <Table.Tr>
            <Table.Th>Nome</Table.Th>
            <Table.Th>Tipo</Table.Th>
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {soggetti.map((s) => (
            <Table.Tr key={s.id} style={{ cursor: "pointer" }} onClick={() => naviga(`/anagrafiche/${s.id}`)}>
              <Table.Td fw={500}>{s.denominazione}</Table.Td>
              <Table.Td>{TIPI[s.tipo]}</Table.Td>
            </Table.Tr>
          ))}
          {!soggetti.length && !isFetching && (
            <Table.Tr>
              <Table.Td colSpan={2}>
                <Text c="dimmed">Nessun soggetto trovato.</Text>
              </Table.Td>
            </Table.Tr>
          )}
        </Table.Tbody>
      </Table>
      <Group justify="center" mt="md">
        <Button variant="default" size="xs" disabled={pagina === 0} onClick={() => setPagina(pagina - 1)}>
          ‹ Precedenti
        </Button>
        <Text size="sm">Pagina {pagina + 1}</Text>
        <Button variant="default" size="xs" disabled={soggetti.length < PER_PAGINA} onClick={() => setPagina(pagina + 1)}>
          Successivi ›
        </Button>
      </Group>
    </>
  );
}

function Telefoni({ telefoni }: { telefoni: TelefonoCantiere[] }) {
  if (!telefoni.length) return <Text size="sm" c="dimmed">Nessun numero.</Text>;
  return (
    <Stack gap={4}>
      {telefoni.map((t) => (
        <Group key={t.id} gap="xs">
          <Badge variant="light" size="sm" w={90}>
            {TIPI_RECAPITO[t.tipo]}
          </Badge>
          <Anchor href={`tel:${t.valore}`} size="sm">
            {formattaTelefono(t.valore)}
          </Anchor>
        </Group>
      ))}
    </Stack>
  );
}

const nomeReferente = (r: ReferenteCantiere) => [r.nome, r.cognome].filter(Boolean).join(" ") || "(senza nome)";

/** Miniatura di una foto: il file si scarica col token, poi si mostra dalla memoria del browser. */
function Miniatura({ foto }: { foto: Documento }) {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    let annullato = false;
    let creato: string | null = null;
    const token = leggiToken();
    fetch(`/api/core/documenti/${foto.id}/file`, { headers: token ? { Authorization: `Bearer ${token}` } : {} })
      .then((r) => (r.ok ? r.blob() : null))
      .then((b) => {
        if (b && !annullato) {
          creato = URL.createObjectURL(b);
          setUrl(creato);
        }
      })
      .catch(() => undefined);
    return () => {
      annullato = true;
      if (creato) URL.revokeObjectURL(creato);
    };
  }, [foto.id]);

  return (
    <Paper withBorder p={4} style={{ cursor: "pointer" }} onClick={() => apriDocumento(foto.id).catch(avvisaErrore)}>
      <Image src={url} h={120} fit="cover" radius="sm" alt={foto.nome_originale} />
      <Text size="xs" c="dimmed" truncate mt={4}>
        {foto.nome_originale}
      </Text>
    </Paper>
  );
}

export function SchedaCantiere() {
  const { id = "" } = useParams();
  const { data: s, error } = useQuery({ queryKey: ["anagrafiche", "cantiere", "soggetto", id], queryFn: () => leggiSoggettoCantiere(id) });
  const { data: foto = [] } = useQuery({ queryKey: ["anagrafiche", "cantiere", "foto", id], queryFn: () => fotoSoggetto(id) });

  if (error) return <Alert color="red">{error.message}</Alert>;
  if (!s) return <Text c="dimmed">Caricamento…</Text>;

  const delSoggetto = s.telefoni.filter((t) => !t.referente_id);

  return (
    <>
      <Anchor component={Link} to="/anagrafiche" size="sm">
        ‹ Anagrafiche
      </Anchor>
      <Group gap="xs" mt="xs" mb="md">
        <Title order={2}>{s.denominazione}</Title>
        <Badge variant="light">{TIPI[s.tipo]}</Badge>
      </Group>

      <SimpleGrid cols={{ base: 1, md: 2 }} spacing="md">
        <Paper withBorder p="md">
          <Title order={4} mb="xs">
            Indirizzi
          </Title>
          {!s.indirizzi.length && <Text size="sm" c="dimmed">Nessun indirizzo.</Text>}
          <Stack gap="xs">
            {s.indirizzi.map((i) => (
              <div key={i.id}>
                <Text size="xs" c="dimmed">
                  {TIPI_INDIRIZZO[i.tipo]}
                </Text>
                <Text size="sm">
                  {[i.via, [i.cap, i.comune, i.provincia && `(${i.provincia})`].filter(Boolean).join(" "), i.nazione]
                    .filter(Boolean)
                    .join(", ")}
                </Text>
              </div>
            ))}
          </Stack>
        </Paper>

        <Paper withBorder p="md">
          <Title order={4} mb="xs">
            Telefoni
          </Title>
          <Telefoni telefoni={delSoggetto} />
        </Paper>

        <Paper withBorder p="md">
          <Title order={4} mb="xs">
            Referenti
          </Title>
          {!s.referenti.length && <Text size="sm" c="dimmed">Nessun referente.</Text>}
          <Stack gap="sm">
            {s.referenti.map((r) => (
              <div key={r.id}>
                <Text size="sm" fw={500}>
                  {nomeReferente(r)}
                  {r.ruolo && (
                    <Text span size="sm" c="dimmed">
                      {" "}
                      · {r.ruolo}
                    </Text>
                  )}
                </Text>
                <Telefoni telefoni={s.telefoni.filter((t) => t.referente_id === r.id)} />
              </div>
            ))}
          </Stack>
        </Paper>

        <Paper withBorder p="md">
          <Title order={4} mb="xs">
            Foto
          </Title>
          {!foto.length && <Text size="sm" c="dimmed">Nessuna foto.</Text>}
          <SimpleGrid cols={{ base: 2, sm: 3 }} spacing="xs">
            {foto.map((f) => (
              <Miniatura key={f.id} foto={f} />
            ))}
          </SimpleGrid>
        </Paper>
      </SimpleGrid>
    </>
  );
}
