import { useState } from "react";
import { numero } from "./etichette";
import { Anchor, Button, Group, SegmentedControl, Select, Table, Text, Title } from "@mantine/core";
import { useDebouncedValue } from "@mantine/hooks";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pagina, Scorre } from "../../core/Pagina";
import { apriDocumento } from "../../core/api";
import { formattaDataOra } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { cercaClienti, collegaFoto, elencoCantieri, fotoDaCollegare, scartaFoto, useUtenti, type FotoDaCollegare as Foto } from "./api";

function Riga({ f, cantieri, nomi }: { f: Foto; cantieri: { value: string; label: string }[]; nomi: Record<string, string> }) {
  const coda = useQueryClient();
  const [verso, setVerso] = useState<"cantiere" | "cliente">("cantiere");
  const [scelta, setScelta] = useState<string | null>(null);
  const [fase, setFase] = useState("durante");
  const [testo, setTesto] = useState("");
  const [cercato] = useDebouncedValue(testo.trim(), 300);
  const { data: clienti = [] } = useQuery({ queryKey: ["cantieri", "clienti", cercato], queryFn: () => cercaClienti(cercato), enabled: verso === "cliente" && cercato.length >= 2 });
  const esegui = useMutation({
    mutationFn: ({ f: azione }: { f: () => Promise<unknown>; ok: string }) => azione(),
    onSuccess: (_, { ok }) => {
      avvisaOk(ok);
      coda.invalidateQueries({ queryKey: ["cantieri", "foto-da-collegare"] });
    },
    onError: avvisaErrore,
  });
  const luogo = f.lat !== null && f.lng !== null ? `https://www.google.com/maps/search/?api=1&query=${f.lat},${f.lng}` : null;
  return (
    <Table.Tr>
      <Table.Td>
        <Anchor size="sm" onClick={() => apriDocumento(f.documento_id)}>
          {f.tipo === "video" ? "Video" : "Foto"}
        </Anchor>
      </Table.Td>
      <Table.Td>{formattaDataOra(f.scattata_il)}</Table.Td>
      <Table.Td>{nomi[f.cor_ute_id] ?? "…"}</Table.Td>
      <Table.Td>
        {luogo ? (
          <Anchor href={luogo} target="_blank" rel="noreferrer" size="sm">
            Vedi il luogo
          </Anchor>
        ) : (
          <Text size="sm" c="dimmed">
            —
          </Text>
        )}
      </Table.Td>
      <Table.Td>
        <Group gap={4} wrap="nowrap">
          <SegmentedControl
            size="xs"
            value={verso}
            onChange={(v) => {
              setVerso(v as "cantiere" | "cliente");
              setScelta(null);
            }}
            data={[
              { value: "cantiere", label: "Cantiere" },
              { value: "cliente", label: "Cliente" },
            ]}
          />
          {verso === "cantiere" ? (
            <>
              <Select size="xs" w={240} searchable data={cantieri} value={scelta} onChange={setScelta} placeholder="Cantiere" />
              <Select size="xs" w={100} data={[{ value: "prima", label: "Prima" }, { value: "durante", label: "Durante" }, { value: "dopo", label: "Dopo" }]} value={fase} onChange={(v) => setFase(v ?? "durante")} />
            </>
          ) : (
            <Select
              size="xs"
              w={240}
              searchable
              placeholder="Scrivi almeno 2 lettere"
              searchValue={testo}
              onSearchChange={setTesto}
              filter={({ options }) => options}
              data={clienti.map((c) => ({ value: c.id, label: c.denominazione || "(senza nome)" }))}
              value={scelta}
              onChange={setScelta}
            />
          )}
          <Button
            size="xs"
            color="green"
            disabled={!scelta}
            onClick={() =>
              esegui.mutate({
                f: () => collegaFoto(f.id, verso === "cantiere" ? { can_can_id: scelta, fase } : { ana_sog_id: scelta }),
                ok: "Collegata, senza copie",
              })
            }
          >
            Collega
          </Button>
          <Button size="xs" variant="subtle" color="gray" onClick={() => esegui.mutate({ f: () => scartaFoto(f.id), ok: "Scartata" })}>
            Scarta
          </Button>
        </Group>
      </Table.Td>
    </Table.Tr>
  );
}

/** Foto e video salvati con "Più tardi": l'ufficio li collega a un cantiere o a un cliente. */
export function FotoDaCollegare() {
  const { nomi } = useUtenti();
  const { data = [] } = useQuery({ queryKey: ["cantieri", "foto-da-collegare"], queryFn: fotoDaCollegare });
  const { data: cantieri = [] } = useQuery({ queryKey: ["cantieri", "elenco", null], queryFn: () => elencoCantieri({}) });
  const opzioni = cantieri.filter((c) => c.stato !== "archiviato").map((c) => ({ value: c.id, label: `${numero(c)} · ${c.nome}` }));
  return (
    <Pagina titolo={<Title order={2}>Foto da collegare ({data.length})</Title>}>
      <Scorre>
        <Table striped>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>File</Table.Th>
              <Table.Th>Quando</Table.Th>
              <Table.Th>Chi</Table.Th>
              <Table.Th>Dove</Table.Th>
              <Table.Th>Collega a</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {data.map((f) => (
              <Riga key={f.id} f={f} cantieri={opzioni} nomi={nomi} />
            ))}
          </Table.Tbody>
        </Table>
        {data.length === 0 && (
          <Text c="dimmed" ta="center" mt="md">
            Nessuna foto da collegare
          </Text>
        )}
      </Scorre>
    </Pagina>
  );
}
