import { useState } from "react";
import { Badge, Button, Group, Paper, SimpleGrid, Stack, Table, Text, TextInput, Title } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { formattaData, formattaEuro } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { aggiungiMancanza, chiudiCommessa, leggiCommessa, mancanzaFatta, type CommessaDettaglio } from "./api";

export const STATI_COMMESSA: Record<string, { etichetta: string; colore: string }> = {
  aperta: { etichetta: "Aperta", colore: "blue" },
  da_finire: { etichetta: "Da finire", colore: "orange" },
  chiusa: { etichetta: "Chiusa", colore: "green" },
  archiviata: { etichetta: "Archiviata", colore: "gray" },
};

const CATEGORIE: Record<string, string> = {
  ore_officina: "Ore officina",
  ore_cantiere: "Ore cantiere",
  materiali: "Materiali",
  subappalto: "Subappalto",
  trasporti: "Trasporti",
  noleggi: "Noleggi",
  altro: "Altro",
};

const METODI: Record<string, string> = {
  conferma_ufficio: "confermato dall'ufficio",
  email_cliente: "email del cliente",
  pdf_firmato_cliente: "PDF firmato dal cliente",
};

const euro = (v: string | number | null | undefined) => formattaEuro(Number(v ?? 0));

export function useCommessa(id: string | undefined) {
  return useQuery({ queryKey: ["cantieri", "commessa", id], queryFn: () => leggiCommessa(id!), enabled: !!id });
}

function Riga({ etichetta, children }: { etichetta: string; children: React.ReactNode }) {
  return (
    <Group justify="space-between" gap="xs" wrap="nowrap">
      <Text size="sm">{etichetta}</Text>
      <Text size="sm" ta="right">
        {children}
      </Text>
    </Group>
  );
}

/** Dati della commessa e cose da finire, in cima al Riepilogo (Commesse unica, 28/12/2026). */
export function DatiCommessa({ m }: { m: CommessaDettaglio }) {
  const coda = useQueryClient();
  const [nuova, setNuova] = useState("");
  const aggiorna = () => coda.invalidateQueries({ queryKey: ["cantieri"] });
  const aggiungi = useMutation({
    mutationFn: () => aggiungiMancanza(m.id, nuova.trim()),
    onSuccess: () => {
      setNuova("");
      aggiorna();
    },
    onError: avvisaErrore,
  });
  const fatta = useMutation({ mutationFn: mancanzaFatta, onSuccess: aggiorna, onError: avvisaErrore });
  const daFare = m.mancanze.filter((x) => x.stato === "da_fare");
  return (
    <SimpleGrid cols={{ base: 1, md: 2 }} spacing="xs" mb="xs">
      <Paper withBorder p="xs">
        <Stack gap={2}>
          <Riga etichetta="Preventivo">
            <Link to={`/preventivi/${m.preventivo_id}`}>
              Apri il preventivo · accettato il {formattaData(m.data_accettazione)}
              {m.metodo_accettazione && METODI[m.metodo_accettazione] ? ` (${METODI[m.metodo_accettazione]})` : ""}
            </Link>
          </Riga>
          <Riga etichetta="Valore">
            <b>{euro(m.importo_contratto)}</b>
          </Riga>
          {m.data_chiusura && <Riga etichetta="Chiusa il">{formattaData(m.data_chiusura)}</Riga>}
        </Stack>
      </Paper>
      <Paper withBorder p="xs">
        <Text size="sm" fw={700} mb={4}>
          Cosa manca
        </Text>
        <Stack gap={4}>
          {daFare.map((x) => (
            <Group key={x.id} justify="space-between" wrap="nowrap">
              <Text size="sm">{x.descrizione}</Text>
              <Button size="compact-xs" color="green" variant="light" loading={fatta.isPending} onClick={() => fatta.mutate(x.id)}>
                Fatto
              </Button>
            </Group>
          ))}
          {daFare.length === 0 && (
            <Text size="sm" c="dimmed">
              Niente
            </Text>
          )}
          <Group gap="xs" wrap="nowrap">
            <TextInput size="xs" style={{ flex: 1 }} placeholder="Es. manca una zanzariera" value={nuova} onChange={(e) => setNuova(e.currentTarget.value)} />
            <Button size="compact-sm" variant="default" disabled={!nuova.trim()} loading={aggiungi.isPending} onClick={() => aggiungi.mutate()}>
              Aggiungi
            </Button>
          </Group>
        </Stack>
      </Paper>
    </SimpleGrid>
  );
}

export function ChiudiCommessa({ m }: { m: CommessaDettaglio }) {
  const coda = useQueryClient();
  const chiudi = useMutation({
    mutationFn: () => chiudiCommessa(m.id),
    onSuccess: () => {
      avvisaOk(`Commessa ${m.numero} chiusa`);
      coda.invalidateQueries({ queryKey: ["cantieri"] });
    },
    onError: avvisaErrore,
  });
  if (m.stato !== "aperta" && m.stato !== "da_finire") return null;
  return (
    <Button color="green" variant={m.proponi_chiusura ? "filled" : "default"} loading={chiudi.isPending} onClick={() => chiudi.mutate()}>
      Chiudi commessa
    </Button>
  );
}

/** Economia: ricavi, costi e margine. Solo gestionale: i tecnici non la vedono mai. */
export function Economia({ m }: { m: CommessaDettaglio }) {
  const r = m.riepilogo;
  const perc = r.margine_perc === null ? null : Number(r.margine_perc);
  const movimenti = [
    ...m.ricavi.filter((x) => x.stato !== "annullato").map((x) => ({ id: x.id, data: x.data, voce: x.descrizione ?? "Ricavo", da: x.tipo, importo: Number(x.importo) })),
    ...m.costi.filter((x) => x.stato !== "annullato").map((x) => ({ id: x.id, data: x.data, voce: x.descrizione ?? CATEGORIE[x.categoria] ?? x.categoria, da: CATEGORIE[x.categoria] ?? x.categoria, importo: -Number(x.importo) })),
  ].sort((a, b) => b.data.localeCompare(a.data));
  return (
    <SimpleGrid cols={{ base: 1, md: 2 }} spacing="xs">
      <Paper withBorder p="xs">
        <Title order={5} mb={4}>
          Margine
        </Title>
        <Stack gap={2}>
          <Riga etichetta="Ricavi (contratto + varianti)">
            <b>{euro(r.ricavi_totali)}</b>
          </Riga>
          {Object.entries(r.costi_per_categoria).filter(([, v]) => Number(v) !== 0).map(([k, v]) => (
            <Riga key={k} etichetta={`${CATEGORIE[k] ?? k}${r.ore_per_categoria[k] ? ` (${Number(r.ore_per_categoria[k])} h)` : ""}`}>
              {euro(v)}
            </Riga>
          ))}
          <Riga etichetta="Costi totali">{euro(r.costi_totali)}</Riga>
          <Group justify="space-between" mt={4} pt={4} style={{ borderTop: "1px solid var(--mantine-color-gray-3)" }}>
            <Text fw={700}>Margine</Text>
            <Group gap={6}>
              <Text fw={700}>
                {euro(r.margine)}
                {perc !== null ? ` · ${perc.toFixed(0)}%` : ""}
              </Text>
              {perc !== null && (
                <Badge variant="light" color={perc >= 20 ? "green" : "orange"}>
                  {perc >= 20 ? "sopra il 20%" : "sotto il 20%"}
                </Badge>
              )}
            </Group>
          </Group>
        </Stack>
      </Paper>
      <Paper withBorder p="xs">
        <Title order={5} mb={4}>
          Movimenti
        </Title>
        <Table>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Data</Table.Th>
              <Table.Th>Voce</Table.Th>
              <Table.Th ta="right">Importo</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {movimenti.map((x) => (
              <Table.Tr key={x.id}>
                <Table.Td>{formattaData(x.data)}</Table.Td>
                <Table.Td>{x.voce}</Table.Td>
                <Table.Td ta="right" c={x.importo < 0 ? undefined : "green"}>
                  {euro(x.importo)}
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
        {movimenti.length === 0 && (
          <Text size="sm" c="dimmed">
            Ancora nessun movimento
          </Text>
        )}
      </Paper>
    </SimpleGrid>
  );
}
