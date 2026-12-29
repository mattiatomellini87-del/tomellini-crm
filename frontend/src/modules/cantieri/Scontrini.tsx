import { useState } from "react";
import { Badge, Button, FileButton, Group, Modal, NumberInput, Select, Stack, Table, Text, TextInput, Title } from "@mantine/core";
import { DatePickerInput } from "@mantine/dates";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { SchedaElenco, useTelefono } from "../../core/Telefono";
import { Pagina, Scorre } from "../../core/Pagina";
import { apriDocumento } from "../../core/api";
import { formattaEuro } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import {
  caricaScontrino,
  confermaScontrino,
  correggiScontrino,
  elencoCantieri,
  elencoScontrini,
  rileggiScontrino,
  scartaScontrino,
  type Scontrino,
} from "./api";
import { STATI_SCONTRINO, dataBreve, numero } from "./etichette";

const euro = (v: string | number | null) => (v === null || v === "" ? "" : formattaEuro(Number(v)));

function Controlla({ s, onFatto }: { s: Scontrino; onFatto: () => void }) {
  const [dati, setDati] = useState({
    data: s.data,
    fornitore: s.fornitore ?? "",
    fornitore_partita_iva: s.fornitore_partita_iva ?? "",
    numero: s.numero ?? "",
    totale: s.totale ?? "",
    imponibile: s.imponibile ?? "",
    iva: s.iva ?? "",
    descrizione: s.descrizione ?? "",
  });
  const imposta = (campo: string, v: unknown) => setDati((d) => ({ ...d, [campo]: v }));
  const vuoto = (v: unknown) => (v === "" ? null : v);
  const salvaEConferma = useMutation({
    mutationFn: async () => {
      await correggiScontrino(s.id, Object.fromEntries(Object.entries(dati).map(([k, v]) => [k, vuoto(v)])));
      return confermaScontrino(s.id);
    },
    onSuccess: () => {
      avvisaOk("Scontrino confermato: l'imponibile va alla commessa");
      onFatto();
    },
    onError: avvisaErrore,
  });
  const scarta = useMutation({
    mutationFn: () => scartaScontrino(s.id, null),
    onSuccess: () => {
      avvisaOk("Scontrino scartato");
      onFatto();
    },
    onError: avvisaErrore,
  });
  return (
    <Stack gap="xs">
      {s.motivi_controllo?.length ? <Text c="orange">Da controllare: {s.motivi_controllo.join(", ")}</Text> : null}
      <Button variant="default" onClick={() => apriDocumento(s.cor_doc_id)}>
        Apri la foto
      </Button>
      <Group grow>
        <DatePickerInput label="Data" value={dati.data} onChange={(v) => imposta("data", v)} />
        <TextInput label="Numero" value={dati.numero} onChange={(e) => imposta("numero", e.currentTarget.value)} />
      </Group>
      <Group grow>
        <TextInput label="Fornitore" value={dati.fornitore} onChange={(e) => imposta("fornitore", e.currentTarget.value)} />
        <TextInput label="Partita IVA" value={dati.fornitore_partita_iva} onChange={(e) => imposta("fornitore_partita_iva", e.currentTarget.value)} />
      </Group>
      <Group grow>
        <NumberInput label="Imponibile (va in commessa)" decimalScale={2} decimalSeparator="," value={dati.imponibile} onChange={(v) => imposta("imponibile", v)} />
        <NumberInput label="IVA" decimalScale={2} decimalSeparator="," value={dati.iva} onChange={(v) => imposta("iva", v)} />
        <NumberInput label="Totale" decimalScale={2} decimalSeparator="," value={dati.totale} onChange={(v) => imposta("totale", v)} />
      </Group>
      <TextInput label="Descrizione" value={dati.descrizione} onChange={(e) => imposta("descrizione", e.currentTarget.value)} />
      <Group justify="space-between">
        <Group gap="xs">
          <Button variant="light" color="red" loading={scarta.isPending} onClick={() => scarta.mutate()}>
            Scarta
          </Button>
          <Button variant="default" onClick={() => rileggiScontrino(s.id).then(onFatto, avvisaErrore)}>
            Rileggi
          </Button>
        </Group>
        <Button color="green" loading={salvaEConferma.isPending} onClick={() => salvaEConferma.mutate()}>
          Conferma
        </Button>
      </Group>
    </Stack>
  );
}

/** Scontrini: l'ufficio controlla solo i dubbi della lettura automatica e può caricarne di nuovi. */
export function Scontrini({ cantiereId }: { cantiereId?: string }) {
  const telefono = useTelefono();
  const coda = useQueryClient();
  const [stato, setStato] = useState<string | null>(cantiereId ? null : "da_controllare");
  const [cantiere, setCantiere] = useState<string | null>(cantiereId ?? null);
  const [aperto, setAperto] = useState<Scontrino | null>(null);
  const { data: cantieri = [] } = useQuery({ queryKey: ["cantieri", "elenco", null], queryFn: () => elencoCantieri({}) });
  const filtri = { stato, can_can_id: cantiere ?? undefined };
  const { data: scontrini = [] } = useQuery({ queryKey: ["cantieri", "scontrini", filtri], queryFn: () => elencoScontrini(filtri) });
  const perId = Object.fromEntries(cantieri.map((c) => [c.id, c]));
  const aggiorna = () => coda.invalidateQueries({ queryKey: ["cantieri", "scontrini"] });
  const carica = useMutation({
    mutationFn: (file: File) => caricaScontrino(cantiere!, file),
    onSuccess: () => {
      avvisaOk("Scontrino caricato: la lettura parte da sola");
      aggiorna();
    },
    onError: avvisaErrore,
  });

  const filtriECarica = (
    <Group align="flex-end" gap="xs">
      {!cantiereId && (
        <Select
          label="Cantiere"
          clearable
          searchable
          w={telefono ? "100%" : 260}
          data={cantieri.map((c) => ({ value: c.id, label: `${numero(c)} · ${c.nome}` }))}
          value={cantiere}
          onChange={setCantiere}
        />
      )}
      <Select
        label="Stato"
        clearable
        placeholder="Tutti"
        w={180}
        data={Object.entries(STATI_SCONTRINO).map(([value, s]) => ({ value, label: s.etichetta }))}
        value={stato}
        onChange={setStato}
      />
      <FileButton accept="image/*,application/pdf" onChange={(f) => f && carica.mutate(f)}>
        {(p) => (
          <Button {...p} disabled={!cantiere} loading={carica.isPending} title={cantiere ? undefined : "Scegli prima il cantiere"}>
            Carica scontrino
          </Button>
        )}
      </FileButton>
    </Group>
  );

  const tabella = telefono ? (
    <div>
      {scontrini.map((s) => (
        <SchedaElenco
          key={s.id}
          titolo={s.fornitore ?? "Fornitore da leggere"}
          destra={euro(s.totale)}
          sotto={[s.descrizione, s.imponibile !== null && `imponibile ${euro(s.imponibile)}`].filter(Boolean).join(" · ")}
          onClick={() => setAperto(s)}
          etichette={
            <>
              <Badge size="md" variant="light" color={STATI_SCONTRINO[s.stato].colore}>
                {STATI_SCONTRINO[s.stato].etichetta}
              </Badge>
              <Text fz={12} c="dimmed">
                {[s.data && dataBreve(s.data), !cantiereId && perId[s.can_can_id] && numero(perId[s.can_can_id])].filter(Boolean).join(" · ")}
              </Text>
            </>
          }
        />
      ))}
      {!scontrini.length && <Text c="dimmed">Nessuno scontrino</Text>}
    </div>
  ) : (
    <Table striped highlightOnHover stickyHeader>
      <Table.Thead>
        <Table.Tr>
          <Table.Th>Data</Table.Th>
          {!cantiereId && <Table.Th>Cantiere</Table.Th>}
          <Table.Th>Fornitore</Table.Th>
          <Table.Th>Descrizione</Table.Th>
          <Table.Th ta="right">Imponibile</Table.Th>
          <Table.Th ta="right">Totale</Table.Th>
          <Table.Th>Stato</Table.Th>
        </Table.Tr>
      </Table.Thead>
      <Table.Tbody>
        {scontrini.map((s) => (
          <Table.Tr key={s.id} style={{ cursor: "pointer" }} onClick={() => setAperto(s)}>
            <Table.Td>{s.data ? dataBreve(s.data) : ""}</Table.Td>
            {!cantiereId && <Table.Td>{(perId[s.can_can_id] && numero(perId[s.can_can_id])) ?? "…"}</Table.Td>}
            <Table.Td>{s.fornitore}</Table.Td>
            <Table.Td>{s.descrizione}</Table.Td>
            <Table.Td ta="right" fw={600}>
              {euro(s.imponibile)}
            </Table.Td>
            <Table.Td ta="right">{euro(s.totale)}</Table.Td>
            <Table.Td>
              <Badge variant="light" color={STATI_SCONTRINO[s.stato].colore}>
                {STATI_SCONTRINO[s.stato].etichetta}
              </Badge>
            </Table.Td>
          </Table.Tr>
        ))}
      </Table.Tbody>
    </Table>
  );

  const finestra = (
    <Modal opened={!!aperto} onClose={() => setAperto(null)} title="Scontrino" size="lg">
      {aperto && (
        <Controlla
          s={aperto}
          onFatto={() => {
            setAperto(null);
            aggiorna();
          }}
        />
      )}
    </Modal>
  );

  if (cantiereId)
    return (
      <Stack gap="xs">
        {filtriECarica}
        {tabella}
        {finestra}
      </Stack>
    );
  return (
    <Pagina titolo={<Title order={2}>Scontrini da controllare</Title>}>
      {filtriECarica}
      <Scorre>{tabella}</Scorre>
      {finestra}
    </Pagina>
  );
}
