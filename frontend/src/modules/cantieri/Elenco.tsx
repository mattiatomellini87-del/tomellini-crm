import { useEffect, useState } from "react";
import { Anchor, Badge, Button, Group, Select, SimpleGrid, Table, Text, TextInput, Title } from "@mantine/core";
import { useDebouncedValue } from "@mantine/hooks";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { SchedaElenco, useTelefono } from "../../core/Telefono";
import { Pagina, Scorre } from "../../core/Pagina";
import { formattaData, formattaEuro } from "../../core/formati";
import { avvisaErrore } from "../../core/notifiche";
import { apriCantiereDiCommessa, elencoCantieri, elencoCommesse, noteDaFare, cerca, type Commessa, type StatoCantiere } from "./api";
import { STATI_COMMESSA } from "./Commessa";
import { STATI_CANTIERE, indirizzo, linkMaps, numero } from "./etichette";

const ETICHETTE_RISULTATO: Record<string, string> = {
  cantiere: "Commessa",
  presenza: "Ore",
  lavoro: "Lavoro non in elenco",
  pianificazione: "Uscita",
  scontrino: "Scontrino",
};

/** "Commesse": commesse e cantieri in un solo elenco (Mattia, 28/12/2026). /commesse?preventivo=<id> apre la commessa. */
export function Elenco() {
  const naviga = useNavigate();
  const telefono = useTelefono();
  const [testo, setTesto] = useState("");
  const [cercato] = useDebouncedValue(testo.trim(), 300);
  const [stato, setStato] = useState<string | null>(null);
  const [parametri] = useSearchParams();
  const daPreventivo = parametri.get("preventivo");
  const coda = useQueryClient();
  // Dopo "Trasforma in commessa" commessa e cantiere arrivano in pochi secondi: si ricontrolla finché ci sono.
  const attesa = daPreventivo ? 2000 : false;
  const { data: commesse = [] } = useQuery({ queryKey: ["cantieri", "commesse"], queryFn: elencoCommesse, refetchInterval: attesa });
  const { data: cantieri = [] } = useQuery({
    queryKey: ["cantieri", "elenco", stato],
    queryFn: () => elencoCantieri({ stato }),
    placeholderData: keepPreviousData,
    refetchInterval: daPreventivo ? 2000 : false,
  });
  const { data: risultati = [] } = useQuery({
    queryKey: ["cantieri", "cerca", cercato],
    queryFn: () => cerca(cercato),
    enabled: cercato.length >= 2,
  });
  const { data: note = [] } = useQuery({ queryKey: ["cantieri", "note-da-fare"], queryFn: noteDaFare });
  const perCommessa = Object.fromEntries(commesse.map((m) => [m.id, m])) as Record<string, Commessa>;
  const conCantiere = new Set(cantieri.map((c) => c.com_com_id));
  const senzaCantiere = commesse.filter((m) => !conCantiere.has(m.id) && (m.stato === "aperta" || m.stato === "da_finire"));
  const apri = useMutation({
    mutationFn: apriCantiereDiCommessa,
    onSuccess: (c) => {
      coda.invalidateQueries({ queryKey: ["cantieri"] });
      naviga(`/commesse/${c.id}`);
    },
    onError: avvisaErrore,
  });
  useEffect(() => {
    if (!daPreventivo || !commesse.length) return;
    const m = commesse.find((x) => x.preventivo_id === daPreventivo);
    const c = m && cantieri.find((x) => x.com_com_id === m.id);
    if (c) naviga(`/commesse/${c.id}`, { replace: true });
  }, [daPreventivo, commesse, cantieri, naviga]);
  const idTrovati = new Set(risultati.map((r) => r.can_can_id));
  const mostrati = cercato.length >= 2 ? cantieri.filter((c) => idTrovati.has(c.id)) : cantieri;
  const altri = cercato.length >= 2 ? risultati.filter((r) => r.tipo !== "cantiere") : [];

  return (
    <Pagina
      titolo={<Title order={2}>Commesse</Title>}
      azioni={telefono ? undefined : (
        <>
          {note.length > 0 && (
            <Button color="orange" component={Link} to="/commesse/da-fare">
              Da fare ({note.length})
            </Button>
          )}
          <Button variant="default" component={Link} to="/commesse/pianificazione">
            Pianificazione
          </Button>
          <Button variant="default" component={Link} to="/commesse/presenze">
            Ore
          </Button>
          <Button variant="default" component={Link} to="/commesse/squadre">
            Squadre
          </Button>
          <Button variant="default" component={Link} to="/commesse/foto">
            Foto e video
          </Button>
          <Button variant="default" component={Link} to="/commesse/scontrini">
            Scontrini
          </Button>
        </>
      )}
    >
      {telefono && (
        <SimpleGrid cols={3} spacing={6}>
          {[
            ["Pianificazione", "pianificazione"],
            ["Ore", "presenze"],
            ["Foto e video", "foto"],
            ["Squadre", "squadre"],
            ["Scontrini", "scontrini"],
            ...(note.length ? [[`Da fare (${note.length})`, "da-fare"]] : []),
          ].map(([nome, a]) => (
            <Button key={a} variant={a === "da-fare" ? "filled" : "light"} color={a === "da-fare" ? "orange" : undefined} px={4} component={Link} to={`/commesse/${a}`}>
              {nome}
            </Button>
          ))}
        </SimpleGrid>
      )}
      <Group align="flex-end" gap={telefono ? 8 : undefined} wrap={telefono ? "nowrap" : undefined}>
        <TextInput
          label={telefono ? undefined : "Cerca"}
          aria-label="Cerca"
          placeholder={telefono ? "Cerca" : "Numero, cliente, lavoro, indirizzo, tecnico, note, lavori non in elenco"}
          value={testo}
          onChange={(e) => setTesto(e.currentTarget.value)}
          style={{ flex: 1 }}
        />
        <Select
          label={telefono ? undefined : "Stato"}
          aria-label="Stato"
          clearable
          placeholder={telefono ? "Tutti gli stati" : "Tutti"}
          w={telefono ? 160 : 180}
          data={Object.entries(STATI_CANTIERE).map(([value, s]) => ({ value, label: s.etichetta }))}
          value={stato}
          onChange={setStato}
        />
      </Group>
      <Scorre>
        {telefono ? (
          <>
            {mostrati.map((c) => (
              <SchedaElenco
                key={c.id}
                titolo={c.cliente ?? c.nome}
                destra={perCommessa[c.com_com_id] ? formattaEuro(Number(perCommessa[c.com_com_id].importo_contratto)) : ""}
                sotto={
                  <>
                    {c.nome}
                    <br />
                    {indirizzo(c)}
                  </>
                }
                onClick={() => naviga(`/commesse/${c.id}`)}
                etichette={
                  <>
                    <Badge size="md" variant="light" color={STATI_CANTIERE[c.stato as StatoCantiere].colore}>
                      Cantiere {STATI_CANTIERE[c.stato as StatoCantiere].etichetta.toLowerCase()}
                    </Badge>
                    <Text fz={12} c="dimmed">
                      {numero(c)}
                      {c.data_inizio_prevista ? ` · dal ${formattaData(c.data_inizio_prevista)}` : ""}
                    </Text>
                  </>
                }
                azioni={
                  <Button variant="default" component="a" href={linkMaps(c)} target="_blank" rel="noreferrer">
                    Apri in Maps
                  </Button>
                }
              />
            ))}
            {cercato.length < 2 &&
              senzaCantiere.map((m) => (
                <SchedaElenco
                  key={m.id}
                  titolo={m.titolo ?? m.numero}
                  destra={formattaEuro(Number(m.importo_contratto))}
                  sotto={`${m.numero} · cantiere non ancora aperto`}
                  azioni={<Button loading={apri.isPending && apri.variables === m.id} onClick={() => apri.mutate(m.id)}>Apri cantiere</Button>}
                />
              ))}
          </>
        ) : (
        <Table striped highlightOnHover stickyHeader>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Numero</Table.Th>
              <Table.Th>Cliente</Table.Th>
              <Table.Th>Lavoro</Table.Th>
              <Table.Th>Indirizzo del cantiere</Table.Th>
              <Table.Th>Commessa</Table.Th>
              <Table.Th>Cantiere</Table.Th>
              <Table.Th ta="right">Valore</Table.Th>
              <Table.Th>Inizio previsto</Table.Th>
              <Table.Th />
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {mostrati.map((c) => (
              <Table.Tr key={c.id} style={{ cursor: "pointer" }} onClick={() => naviga(`/commesse/${c.id}`)}>
                <Table.Td fw={600}>{numero(c)}</Table.Td>
                <Table.Td>{c.cliente ?? ""}</Table.Td>
                <Table.Td>{c.nome}</Table.Td>
                <Table.Td>{indirizzo(c)}</Table.Td>
                <Table.Td>
                  {perCommessa[c.com_com_id] && (
                    <Badge variant="light" color={STATI_COMMESSA[perCommessa[c.com_com_id].stato]?.colore}>
                      {STATI_COMMESSA[perCommessa[c.com_com_id].stato]?.etichetta}
                    </Badge>
                  )}
                </Table.Td>
                <Table.Td>
                  <Badge variant="light" color={STATI_CANTIERE[c.stato as StatoCantiere].colore}>
                    {STATI_CANTIERE[c.stato as StatoCantiere].etichetta}
                  </Badge>
                </Table.Td>
                <Table.Td ta="right">{perCommessa[c.com_com_id] ? formattaEuro(Number(perCommessa[c.com_com_id].importo_contratto)) : ""}</Table.Td>
                <Table.Td>{c.data_inizio_prevista ? formattaData(c.data_inizio_prevista) : ""}</Table.Td>
                <Table.Td>
                  <Anchor href={linkMaps(c)} target="_blank" rel="noreferrer" size="sm" onClick={(e) => e.stopPropagation()}>
                    Apri in Maps
                  </Anchor>
                </Table.Td>
              </Table.Tr>
            ))}
            {cercato.length < 2 &&
              senzaCantiere.map((m) => (
                <Table.Tr key={m.id}>
                  <Table.Td fw={600}>{m.numero}</Table.Td>
                  <Table.Td />
                  <Table.Td>{m.titolo}</Table.Td>
                  <Table.Td c="dimmed">Cantiere non ancora aperto</Table.Td>
                  <Table.Td>
                    <Badge variant="light" color={STATI_COMMESSA[m.stato]?.colore}>
                      {STATI_COMMESSA[m.stato]?.etichetta}
                    </Badge>
                  </Table.Td>
                  <Table.Td />
                  <Table.Td ta="right">{formattaEuro(Number(m.importo_contratto))}</Table.Td>
                  <Table.Td />
                  <Table.Td>
                    <Button size="compact-xs" loading={apri.isPending && apri.variables === m.id} onClick={() => apri.mutate(m.id)}>
                      Apri cantiere
                    </Button>
                  </Table.Td>
                </Table.Tr>
              ))}
          </Table.Tbody>
        </Table>
        )}
        {mostrati.length === 0 && senzaCantiere.length === 0 && (
          <Text c="dimmed" ta="center" mt="md">
            Nessuna commessa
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
                    onClick={() => (r.can_can_id ? naviga(`/commesse/${r.can_can_id}`) : naviga("/commesse/presenze"))}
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
    </Pagina>
  );
}
