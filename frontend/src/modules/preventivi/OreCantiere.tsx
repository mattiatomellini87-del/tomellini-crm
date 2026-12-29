import { useEffect, useState } from "react";
import { ActionIcon, Box, Group, NumberInput, Table, Text } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { formattaEuro } from "../../core/formati";
import { avvisaErrore } from "../../core/notifiche";
import { correggiOreCantiere, leggiOreCantiere, type GruppoOreCantiere, type OreCantiere as Ore, type Versione } from "./api";
import { usePrezzi } from "./BasePrezzi";
import { numero } from "./etichette";
import classi from "./preventivo.module.css";

const testo = (v: string | null) => (numero(v) ?? 0).toLocaleString("it-IT");

/** Operatori e ore di un gruppo: si salvano uscendo dal campo. */
function Campo({ etichetta, valore, decimali, salva }: { etichetta: string; valore: number; decimali: number; salva: (v: number) => void }) {
  const [v, setV] = useState<number | string>(valore);
  useEffect(() => setV(valore), [valore]);
  return (
    <NumberInput
      size="xs"
      className={classi.cella}
      aria-label={etichetta}
      hideControls
      min={0}
      max={decimali ? 9999 : 50}
      decimalScale={decimali}
      decimalSeparator=","
      styles={{ input: { textAlign: "right", borderColor: "var(--mantine-color-gray-4)" } }}
      value={v}
      onChange={setV}
      onBlur={() => (typeof v === "number" ? v !== valore && salva(v) : setV(valore))}
      onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
    />
  );
}

/** Ore di montaggio di tutto il preventivo (spec 04 §4.2-decies): solo Amministratore e Ufficio, mai per il cliente. */
export function OreCantiere({ versione, modificabile }: { versione: Versione; modificabile: boolean }) {
  const versioneId = versione.id;
  const prezzi = usePrezzi(versione);
  const nelPrezzo = prezzi?.posizioni.reduce((s, p) => s + (numero(p.montaggio) ?? 0), 0) ?? 0;
  const qc = useQueryClient();
  const chiave = ["preventivi", "ore-cantiere", versioneId];
  const { data } = useQuery({ queryKey: chiave, queryFn: () => leggiOreCantiere(versioneId) });
  const salva = useMutation({
    mutationFn: (d: { gruppo: string; operatori: number | null; ore: number | null }) => correggiOreCantiere(versioneId, d),
    onSuccess: (ore: Ore) => {
      qc.setQueryData(chiave, ore);
      // Le posizioni a consigliato comprendono la loro parte di ore: cambiano anche prezzi e totali.
      const aConsigliato = versione.righe.some((r) => r.base_prezzo === "consigliato");
      return qc.invalidateQueries({ queryKey: aConsigliato ? ["preventivi"] : ["preventivi", "prezzi", versioneId] });
    },
    onError: (e) => {
      avvisaErrore(e);
      qc.invalidateQueries({ queryKey: chiave });
    },
  });
  if (!data) return null;
  const gruppi = data.gruppi.filter((g) => modificabile || numero(g.ore_lavoro));
  if (!gruppi.length) return null;
  const cambia = (g: GruppoOreCantiere, d: { operatori?: number; ore?: number }) =>
    salva.mutate({ gruppo: g.gruppo, operatori: g.operatori, ore: numero(g.ore) ?? 0, ...d });

  return (
    <Box className={classi.riquadro} px="xs" py={4}>
      <Group justify="space-between">
        <Text size="sm" fw={600}>
          Ore di cantiere
        </Text>
        <Text size="sm" title="Ore × 30 €, più 10% di costi generali e 20% di utile. Entrano nel prezzo solo per le posizioni a consigliato: il listino le comprende già.">
          <b>{testo(data.ore_totali)} h</b> · {nelPrezzo ? `nel prezzo ${formattaEuro(nelPrezzo)}` : `nel consigliato ${formattaEuro(numero(data.importo_consigliato) ?? 0)}`}
        </Text>
      </Group>
      <div style={{ maxHeight: 150, overflow: "auto" }}>
        <Table verticalSpacing={0} horizontalSpacing={4} fz="xs" stickyHeader>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Lavoro</Table.Th>
              <Table.Th ta="right">Pezzi</Table.Th>
              <Table.Th w={64} ta="right">
                Operatori
              </Table.Th>
              <Table.Th w={64} ta="right">
                Ore l'uno
              </Table.Th>
              <Table.Th ta="right">Totale</Table.Th>
              {modificabile && <Table.Th w={24} />}
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {gruppi.map((g) => (
              <Table.Tr key={g.gruppo}>
                <Table.Td>
                  {g.nome}
                  {(g.corretto || g.stimata) && (
                    <Text span size="xs" c="dimmed">
                      {g.corretto
                        ? g.pezzi !== null && ` · a mano (stima ${g.operatori_stima} × ${testo(g.ore_stima)} h)`
                        : " · stima"}
                    </Text>
                  )}
                </Table.Td>
                <Table.Td ta="right">{g.pezzi === null ? "" : testo(g.pezzi)}</Table.Td>
                <Table.Td ta="right">
                  {modificabile ? (
                    <Campo etichetta={`Operatori ${g.nome}`} valore={g.operatori} decimali={0} salva={(operatori) => cambia(g, { operatori })} />
                  ) : (
                    g.operatori
                  )}
                </Table.Td>
                <Table.Td ta="right">
                  {modificabile ? (
                    <Campo etichetta={`Ore ${g.nome}`} valore={numero(g.ore) ?? 0} decimali={2} salva={(ore) => cambia(g, { ore })} />
                  ) : (
                    testo(g.ore)
                  )}
                </Table.Td>
                <Table.Td ta="right">{testo(g.ore_lavoro)} h</Table.Td>
                {modificabile && (
                  <Table.Td>
                    {g.corretto && (
                      <ActionIcon
                        size="xs"
                        variant="subtle"
                        aria-label={`Torna alla stima: ${g.nome}`}
                        title="Torna alla stima"
                        onClick={() => salva.mutate({ gruppo: g.gruppo, operatori: null, ore: null })}
                      >
                        ↺
                      </ActionIcon>
                    )}
                  </Table.Td>
                )}
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </div>
    </Box>
  );
}
