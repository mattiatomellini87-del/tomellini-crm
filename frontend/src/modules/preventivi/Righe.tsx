import { useEffect, useState } from "react";
import { ActionIcon, Button, Checkbox, Group, NumberInput, Paper, Select, Stack, Table, Text, TextInput, Textarea, Title } from "@mantine/core";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { formattaEuro } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { salvaRighe, type DatiRiga, type RegimeIva, type Versione } from "./api";
import { REGIMI_IVA, TIPI_RIGA, numero, opzioni } from "./etichette";

const nuovaRiga = (tipo: DatiRiga["tipo"]): DatiRiga => ({
  tipo,
  codice: null,
  descrizione: "",
  unita_misura: tipo === "libera" ? "pz" : null,
  quantita: tipo === "libera" ? 1 : null,
  prezzo_listino: null,
  prezzo_unitario: tipo === "libera" ? 0 : null,
  sconto_percentuale: null,
  regime_iva: tipo === "libera" ? "ordinaria_22" : null,
  bene_significativo: false,
  valore_bene_significativo: null,
});

// Solo i campi che il backend accetta in scrittura.
const datiDi = (r: DatiRiga): DatiRiga => ({
  tipo: r.tipo,
  codice: r.codice,
  descrizione: r.descrizione,
  unita_misura: r.unita_misura,
  quantita: numero(r.quantita),
  prezzo_listino: numero(r.prezzo_listino),
  prezzo_unitario: numero(r.prezzo_unitario),
  sconto_percentuale: numero(r.sconto_percentuale),
  regime_iva: r.regime_iva,
  bene_significativo: r.bene_significativo,
  valore_bene_significativo: numero(r.valore_bene_significativo),
});

const num = (v: string | number) => (v === "" ? null : Number(v));

/** Righe della versione (spec 04 §4.2, 4.2-bis, 4.2-ter). Modificabili solo in bozza; i totali li calcola il backend. */
export function Righe({ versione, modificabile }: { versione: Versione; modificabile: boolean }) {
  const qc = useQueryClient();
  const [righe, setRighe] = useState<DatiRiga[]>(() => versione.righe.map(datiDi));
  const [modificate, setModificate] = useState(false);

  useEffect(() => {
    setRighe(versione.righe.map(datiDi));
    setModificate(false);
  }, [versione]);

  const salva = useMutation({
    mutationFn: () => salvaRighe(versione.id, righe),
    onSuccess: () => {
      avvisaOk("Righe salvate, totali ricalcolati");
      qc.invalidateQueries({ queryKey: ["preventivi"] });
    },
    onError: avvisaErrore,
  });

  const cambia = (i: number, d: Partial<DatiRiga>) => {
    setRighe(righe.map((r, j) => (j === i ? { ...r, ...d } : r)));
    setModificate(true);
  };
  const sposta = (i: number, verso: -1 | 1) => {
    const nuove = [...righe];
    [nuove[i], nuove[i + verso]] = [nuove[i + verso], nuove[i]];
    setRighe(nuove);
    setModificate(true);
  };
  const togli = (i: number) => {
    setRighe(righe.filter((_, j) => j !== i));
    setModificate(true);
  };

  if (!modificabile) {
    return (
      <Paper withBorder p="md">
        <Title order={4} mb="xs">
          Righe
        </Title>
        <Table>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Descrizione</Table.Th>
              <Table.Th ta="right">Q.tà</Table.Th>
              <Table.Th ta="right">Prezzo</Table.Th>
              <Table.Th ta="right">Sconto</Table.Th>
              <Table.Th>IVA</Table.Th>
              <Table.Th ta="right">Imponibile</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {versione.righe.map((r) =>
              r.tipo === "sezione" ? (
                <Table.Tr key={r.id}>
                  <Table.Td colSpan={6} fw={700}>
                    {r.descrizione}
                  </Table.Td>
                </Table.Tr>
              ) : r.tipo === "testo" ? (
                <Table.Tr key={r.id}>
                  <Table.Td colSpan={6} c="dimmed" style={{ whiteSpace: "pre-wrap" }}>
                    {r.descrizione}
                  </Table.Td>
                </Table.Tr>
              ) : (
                <Table.Tr key={r.id}>
                  <Table.Td style={{ whiteSpace: "pre-wrap" }}>{r.descrizione}</Table.Td>
                  <Table.Td ta="right">
                    {numero(r.quantita)?.toLocaleString("it-IT")} {r.unita_misura}
                  </Table.Td>
                  <Table.Td ta="right">{r.prezzo_unitario !== null ? formattaEuro(numero(r.prezzo_unitario)!) : ""}</Table.Td>
                  <Table.Td ta="right">{numero(r.sconto_percentuale) ? `${numero(r.sconto_percentuale)!.toLocaleString("it-IT")}%` : ""}</Table.Td>
                  <Table.Td>{r.regime_iva ? REGIMI_IVA[r.regime_iva].split(" ")[0] : ""}</Table.Td>
                  <Table.Td ta="right">{r.imponibile !== null ? formattaEuro(numero(r.imponibile)!) : ""}</Table.Td>
                </Table.Tr>
              ),
            )}
          </Table.Tbody>
        </Table>
      </Paper>
    );
  }

  return (
    <Paper withBorder p="md">
      <Group justify="space-between" mb="xs">
        <Title order={4}>Righe</Title>
        <Group gap="xs">
          <Button size="xs" variant="light" onClick={() => (setRighe([...righe, nuovaRiga("libera")]), setModificate(true))}>
            + Voce
          </Button>
          <Button size="xs" variant="light" onClick={() => (setRighe([...righe, nuovaRiga("sezione")]), setModificate(true))}>
            + Titolo
          </Button>
          <Button size="xs" variant="light" onClick={() => (setRighe([...righe, nuovaRiga("testo")]), setModificate(true))}>
            + Testo
          </Button>
          <Button size="xs" variant="default" disabled title="Arriva con il modulo Configuratore">
            + Prodotto dal Configuratore
          </Button>
        </Group>
      </Group>

      <Stack gap="xs">
        {!righe.length && (
          <Text size="sm" c="dimmed">
            Nessuna riga. Aggiungi una voce, un titolo o un testo.
          </Text>
        )}
        {righe.map((r, i) => (
          <Paper key={i} withBorder p="xs" bg={r.tipo === "sezione" ? "gray.0" : undefined}>
            <Group align="flex-start" gap="xs" wrap="nowrap">
              <Stack gap={0}>
                <ActionIcon size="sm" variant="subtle" color="gray" aria-label="Su" disabled={i === 0} onClick={() => sposta(i, -1)}>
                  ▲
                </ActionIcon>
                <ActionIcon size="sm" variant="subtle" color="gray" aria-label="Giù" disabled={i === righe.length - 1} onClick={() => sposta(i, 1)}>
                  ▼
                </ActionIcon>
              </Stack>
              <Stack gap={4} style={{ flex: 1 }}>
                <Text size="xs" c="dimmed">
                  {r.tipo === "prodotto_configurato" ? "Prodotto configurato" : TIPI_RIGA[r.tipo as keyof typeof TIPI_RIGA] ?? r.tipo}
                </Text>
                {r.tipo === "sezione" ? (
                  <TextInput aria-label="Titolo" value={r.descrizione ?? ""} onChange={(e) => cambia(i, { descrizione: e.currentTarget.value })} />
                ) : (
                  <Textarea
                    aria-label="Descrizione"
                    autosize
                    minRows={1}
                    value={r.descrizione ?? ""}
                    onChange={(e) => cambia(i, { descrizione: e.currentTarget.value })}
                  />
                )}
                {(r.tipo === "libera" || r.tipo === "prodotto_configurato") && (
                  <Group gap="xs" align="flex-end">
                    <NumberInput
                      label="Quantità"
                      w={90}
                      min={0}
                      decimalSeparator=","
                      value={r.quantita ?? ""}
                      onChange={(v) => cambia(i, { quantita: num(v) })}
                    />
                    <TextInput label="U.m." w={60} value={r.unita_misura ?? ""} onChange={(e) => cambia(i, { unita_misura: e.currentTarget.value || null })} />
                    <NumberInput
                      label="Prezzo unitario"
                      w={130}
                      min={0}
                      decimalScale={2}
                      decimalSeparator=","
                      thousandSeparator="."
                      prefix="€ "
                      value={r.prezzo_unitario ?? ""}
                      onChange={(v) => cambia(i, { prezzo_unitario: num(v) })}
                    />
                    <NumberInput
                      label="Sconto %"
                      w={90}
                      min={0}
                      max={100}
                      decimalSeparator=","
                      value={r.sconto_percentuale ?? ""}
                      onChange={(v) => cambia(i, { sconto_percentuale: num(v) })}
                    />
                    <Select
                      label="IVA"
                      w={240}
                      allowDeselect={false}
                      data={opzioni(REGIMI_IVA)}
                      value={r.regime_iva}
                      onChange={(v) =>
                        cambia(i, {
                          regime_iva: v as RegimeIva,
                          bene_significativo: v === "mista_10_22",
                          valore_bene_significativo: v === "mista_10_22" ? r.valore_bene_significativo : null,
                        })
                      }
                    />
                    {r.regime_iva === "mista_10_22" && (
                      <NumberInput
                        label="Valore del bene"
                        w={140}
                        min={0}
                        decimalScale={2}
                        decimalSeparator=","
                        thousandSeparator="."
                        prefix="€ "
                        value={r.valore_bene_significativo ?? ""}
                        onChange={(v) => cambia(i, { valore_bene_significativo: num(v), bene_significativo: true })}
                      />
                    )}
                    {r.regime_iva === "mista_10_22" && <Checkbox label="Bene significativo" checked readOnly />}
                  </Group>
                )}
              </Stack>
              <ActionIcon variant="subtle" color="gray" aria-label="Togli riga" onClick={() => togli(i)}>
                ✕
              </ActionIcon>
            </Group>
          </Paper>
        ))}
      </Stack>

      <Group justify="space-between" mt="sm">
        <Text size="xs" c="dimmed">
          Sconto massimo 20% rispetto al prezzo di listino; oltre serve l'Amministratore.
        </Text>
        <Button disabled={!modificate} loading={salva.isPending} onClick={() => salva.mutate()}>
          Salva righe
        </Button>
      </Group>
    </Paper>
  );
}
