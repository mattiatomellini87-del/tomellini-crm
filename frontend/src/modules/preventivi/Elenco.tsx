import { useState } from "react";
import { Badge, Button, Checkbox, Group, Modal, MultiSelect, Select, Stack, Table, Text, TextInput, Textarea, Title } from "@mantine/core";
import { useDebouncedValue } from "@mantine/hooks";
import { keepPreviousData, useMutation, useQuery } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { Pagina, Scorre } from "../../core/Pagina";
import { SchedaElenco, useTelefono } from "../../core/Telefono";
import { useUtente } from "../../core/autenticazione";
import { formattaData, formattaEuro } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { creaPreventivo, daControllare, elencoPreventivi, puoGestireTesti, puoLavorare, type StatoPreventivo } from "./api";
import { descriviIndirizzo, nomeReferente, useCliente, useNomiClienti, useRicercaClienti } from "./clienti";
import { STATI_PREVENTIVO, numero, vuotoANull } from "./etichette";

const PER_PAGINA = 50;

function NuovoPreventivo({ onChiudi }: { onChiudi: () => void }) {
  const naviga = useNavigate();
  const ricerca = useRicercaClienti();
  const [clienteId, setClienteId] = useState<string | null>(null);
  const [indirizzoId, setIndirizzoId] = useState<string | null>(null);
  const [referentiId, setReferentiId] = useState<string[]>([]);
  const [numeroManuale, setNumeroManuale] = useState("");
  const [oggetto, setOggetto] = useState("");
  const [note, setNote] = useState("");
  const { data: cliente } = useCliente(clienteId);

  const crea = useMutation({
    mutationFn: () =>
      creaPreventivo({ numero: vuotoANull(numeroManuale), soggetto_id: clienteId!, indirizzo_id: indirizzoId, referenti_id: referentiId, oggetto: vuotoANull(oggetto), note_interne: vuotoANull(note) }),
    onSuccess: (p) => {
      avvisaOk(`Preventivo ${p.numero} creato`);
      naviga(`/preventivi/${p.id}`);
    },
    onError: avvisaErrore,
  });

  return (
    <Stack>
      <Select
        label="Cliente"
        required
        placeholder="Scrivi almeno 2 lettere"
        searchable
        searchValue={ricerca.testo}
        onSearchChange={ricerca.setTesto}
        filter={({ options }) => options}
        data={ricerca.risultati.map((c) => ({ value: c.id, label: c.denominazione || "(senza nome)" }))}
        value={clienteId}
        onChange={(v) => {
          setClienteId(v);
          setIndirizzoId(null);
          setReferentiId([]);
        }}
        nothingFoundMessage={ricerca.cercaAttiva ? "Nessun cliente trovato" : undefined}
      />
      {cliente && (
        <Select
          label="Indirizzo del lavoro"
          clearable
          placeholder={cliente.indirizzi.length ? "Scegli" : "Il cliente non ha indirizzi"}
          data={cliente.indirizzi.map((i) => ({ value: i.id, label: descriviIndirizzo(i) || i.tipo }))}
          value={indirizzoId}
          onChange={setIndirizzoId}
        />
      )}
      {cliente && cliente.referenti.length > 0 && (
        <MultiSelect
          label="Referenti"
          clearable
          data={cliente.referenti.map((r) => ({ value: r.id, label: nomeReferente(r) }))}
          value={referentiId}
          onChange={setReferentiId}
        />
      )}
      <TextInput
        label="Numero"
        description="Facoltativo: lascia vuoto per il numero automatico (anno/progressivo)"
        placeholder="Automatico"
        maxLength={40}
        value={numeroManuale}
        onChange={(e) => setNumeroManuale(e.currentTarget.value)}
      />
      <TextInput label="Oggetto" placeholder="es. Sostituzione finestre piano terra" value={oggetto} onChange={(e) => setOggetto(e.currentTarget.value)} />
      <Textarea label="Note interne" autosize minRows={2} value={note} onChange={(e) => setNote(e.currentTarget.value)} />
      <Group justify="flex-end">
        <Button variant="default" onClick={onChiudi}>
          Annulla
        </Button>
        <Button disabled={!clienteId} loading={crea.isPending} onClick={() => crea.mutate()}>
          Crea preventivo
        </Button>
      </Group>
    </Stack>
  );
}

/** Elenco dei preventivi (spec 04 §4.1). */
export function Elenco() {
  const utente = useUtente();
  const naviga = useNavigate();
  const [testo, setTesto] = useState("");
  const [cerca] = useDebouncedValue(testo, 300);
  const [stato, setStato] = useState<string | null>(null);
  const [archiviati, setArchiviati] = useState(false);
  const telefono = useTelefono();
  const [pagina, setPagina] = useState(0);
  const [nuovo, setNuovo] = useState(false);

  const filtri = { testo: cerca.trim() || undefined, stato: stato as StatoPreventivo | null, archiviati: archiviati || undefined, limite: PER_PAGINA, salta: pagina * PER_PAGINA };
  const { data: preventivi = [], isFetching } = useQuery({
    queryKey: ["preventivi", "elenco", filtri],
    queryFn: () => elencoPreventivi(filtri),
    placeholderData: keepPreviousData,
  });
  const nomi = useNomiClienti(preventivi.map((p) => p.soggetto_id));

  return (
    <Pagina
      titolo={<Title order={2}>Preventivi</Title>}
      principale={puoLavorare(utente.ruolo) && <Button onClick={() => setNuovo(true)}>+ Nuovo</Button>}
      azioni={
        telefono && !puoGestireTesti(utente.ruolo) ? undefined : (
        <>
          {puoGestireTesti(utente.ruolo) && (
            <Button variant="default" component={Link} to="/preventivi/testi-modello">
              Testi modello
            </Button>
          )}
          {puoLavorare(utente.ruolo) && <Button visibleFrom="sm" onClick={() => setNuovo(true)}>Nuovo preventivo</Button>}
        </>)
      }
    >
      <Group align={telefono ? "center" : "flex-end"} gap={telefono ? 8 : undefined}>
        <TextInput
          label={telefono ? undefined : "Cerca"}
          aria-label="Cerca"
          placeholder={telefono ? "Cerca numero o oggetto" : "Numero o oggetto"}
          value={testo}
          onChange={(e) => {
            setTesto(e.currentTarget.value);
            setPagina(0);
          }}
          style={{ flex: telefono ? "1 0 100%" : 1 }}
        />
        <Select
          label={telefono ? undefined : "Stato"}
          aria-label="Stato"
          flex={telefono ? 1 : undefined}
          clearable
          placeholder="Tutti (esclusi eliminati)"
          w={200}
          data={Object.entries(STATI_PREVENTIVO).map(([value, s]) => ({ value, label: s.etichetta }))}
          value={stato}
          onChange={(v) => {
            setStato(v);
            setPagina(0);
          }}
        />
        <Checkbox
          label="Archiviati"
          mb={telefono ? 0 : 4}
          checked={archiviati}
          onChange={(e) => {
            setArchiviati(e.currentTarget.checked);
            setPagina(0);
          }}
        />
      </Group>

      {telefono ? (
        <div>
          {preventivi.map((p) => (
            <SchedaElenco
              key={p.id}
              titolo={nomi[p.soggetto_id] ?? "…"}
              destra={p.totale !== null ? formattaEuro(numero(p.totale)!) : ""}
              sotto={p.oggetto}
              onClick={() => naviga(`/preventivi/${p.id}`)}
              etichette={
                <>
                  <Badge variant="light" size="md" color={STATI_PREVENTIVO[p.stato].colore}>
                    {STATI_PREVENTIVO[p.stato].etichetta}
                  </Badge>
                  {daControllare(p) && <Badge variant="outline" color="orange">Da controllare</Badge>}
                  <Text fz={12} c="dimmed">
                    {p.numero}
                    {p.revisione && p.revisione > 1 ? ` rev.${p.revisione}` : ""} · {formattaData(p.creato_il)}
                  </Text>
                </>
              }
            />
          ))}
          {!preventivi.length && !isFetching && <Text c="dimmed">Nessun preventivo trovato.</Text>}
        </div>
      ) : (
      <Scorre>
        <Table striped highlightOnHover stickyHeader>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Numero</Table.Th>
              <Table.Th>Cliente</Table.Th>
              <Table.Th>Oggetto</Table.Th>
              <Table.Th>Stato</Table.Th>
              <Table.Th ta="right">Totale</Table.Th>
              <Table.Th>Creato il</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {preventivi.map((p) => (
              <Table.Tr key={p.id} style={{ cursor: "pointer" }} onClick={() => naviga(`/preventivi/${p.id}`)}>
                <Table.Td fw={600}>
                  {p.numero}
                  {p.revisione && p.revisione > 1 ? ` rev.${p.revisione}` : ""}
                </Table.Td>
                <Table.Td>{nomi[p.soggetto_id] ?? "…"}</Table.Td>
                <Table.Td>{p.oggetto}</Table.Td>
                <Table.Td>
                  <Badge variant="light" color={STATI_PREVENTIVO[p.stato].colore}>
                    {STATI_PREVENTIVO[p.stato].etichetta}
                  </Badge>
                  {daControllare(p) && <Badge variant="outline" color="orange">Da controllare</Badge>}
                  {p.variante_di_id && (
                    <Badge variant="outline" ml={4}>
                      variante
                    </Badge>
                  )}
                  {p.archiviato_il && (
                    <Badge variant="outline" color="gray" ml={4}>
                      in archivio
                    </Badge>
                  )}
                </Table.Td>
                <Table.Td ta="right">{p.totale !== null ? formattaEuro(numero(p.totale)!) : ""}</Table.Td>
                <Table.Td>{formattaData(p.creato_il)}</Table.Td>
              </Table.Tr>
            ))}
            {!preventivi.length && !isFetching && (
              <Table.Tr>
                <Table.Td colSpan={6}>
                  <Text c="dimmed">Nessun preventivo trovato.</Text>
                </Table.Td>
              </Table.Tr>
            )}
          </Table.Tbody>
        </Table>
      </Scorre>
      )}

      <Group justify="center" display={telefono && pagina === 0 && preventivi.length < PER_PAGINA ? "none" : undefined}>
        <Button variant="default" size="xs" disabled={pagina === 0} onClick={() => setPagina(pagina - 1)}>
          ‹ Precedenti
        </Button>
        <Text size="sm">Pagina {pagina + 1}</Text>
        <Button variant="default" size="xs" disabled={preventivi.length < PER_PAGINA} onClick={() => setPagina(pagina + 1)}>
          Successivi ›
        </Button>
      </Group>

      <Modal opened={nuovo} onClose={() => setNuovo(false)} title="Nuovo preventivo" size="lg">
        {nuovo && <NuovoPreventivo onChiudi={() => setNuovo(false)} />}
      </Modal>
    </Pagina>
  );
}
