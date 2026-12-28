import { useState } from "react";
import { Badge, Button, Group, Table, Text, Title } from "@mantine/core";
import { useQuery } from "@tanstack/react-query";
import { Pagina, Scorre } from "../../core/Pagina";
import { elencoCantieri, elencoLavori, elencoPresenze, useUtenti } from "./api";
import { scaricaCsv } from "./csv";
import { dataBreve, ore, periodoRiepilogo, numero } from "./etichette";

interface Riga {
  tecnico: string;
  perCantiere: Record<string, number>;
  aSe: number;
  daCollegare: number;
  nonLavorati: number;
  daConfermare: number;
  totale: number;
}

/** Riepilogo ore dal 10 al 9 del mese dopo; si apre sull'ultimo periodo chiuso (Mattia, 26/12/2026). */
export function RiepilogoOre() {
  const [spostamento, setSpostamento] = useState(0);
  const { dal, al } = periodoRiepilogo(spostamento);
  const { nomi } = useUtenti();
  const { data: cantieri = [] } = useQuery({ queryKey: ["cantieri", "elenco", null], queryFn: () => elencoCantieri({}) });
  const { data: presenze = [] } = useQuery({ queryKey: ["cantieri", "presenze", "riepilogo", dal, al], queryFn: () => elencoPresenze({ dal, al }) });
  const { data: lavori = [] } = useQuery({ queryKey: ["cantieri", "lavori", "riepilogo", dal, al], queryFn: () => elencoLavori({ dal, al }) });
  const perId = Object.fromEntries(cantieri.map((c) => [c.id, c]));

  const righe: Record<string, Riga> = {};
  const riga = (id: string) =>
    (righe[id] ??= { tecnico: id, perCantiere: {}, aSe: 0, daCollegare: 0, nonLavorati: 0, daConfermare: 0, totale: 0 });
  for (const p of presenze) {
    const r = riga(p.cor_ute_id);
    if (p.non_lavorato) {
      r.nonLavorati += 1;
      continue;
    }
    const n = Number(p.ore ?? 0);
    r.perCantiere[p.can_can_id] = (r.perCantiere[p.can_can_id] ?? 0) + n;
    r.totale += n;
    if (p.stato === "da_confermare") r.daConfermare += n;
  }
  for (const l of lavori) {
    if (l.stato === "a_se") riga(l.cor_ute_id).aSe += Number(l.ore);
    if (l.stato === "da_collegare") riga(l.cor_ute_id).daCollegare += Number(l.ore);
  }
  for (const r of Object.values(righe)) r.totale += r.aSe + r.daCollegare;
  const elenco = Object.values(righe).sort((a, b) => (nomi[a.tecnico] ?? "").localeCompare(nomi[b.tecnico] ?? ""));
  const usati = [...new Set(elenco.flatMap((r) => Object.keys(r.perCantiere)))];
  const totali = elenco.reduce((s, r) => s + r.totale, 0);
  const nomeCantiere = (id: string) => `${(perId[id] && numero(perId[id])) ?? ""} ${perId[id]?.nome ?? ""}`.trim() || "…";

  const esporta = () =>
    scaricaCsv(`riepilogo-ore-${dal}-${al}.csv`, [
      ["Tecnico", ...usati.map(nomeCantiere), "Lavori a sé", "Da collegare", "Totale ore", "di cui da confermare", "Giorni non lavorati"],
      ...elenco.map((r) => [
        nomi[r.tecnico],
        ...usati.map((c) => (r.perCantiere[c] ? ore(r.perCantiere[c]) : "")),
        ore(r.aSe),
        ore(r.daCollegare),
        ore(r.totale),
        ore(r.daConfermare),
        r.nonLavorati,
      ]),
    ]);

  return (
    <Pagina
      titolo={<Title order={2}>Riepilogo ore</Title>}
      azioni={
        <>
          <Button variant="default" onClick={() => window.print()}>
            Stampa
          </Button>
          <Button variant="default" onClick={esporta}>
            Esporta CSV
          </Button>
        </>
      }
    >
      <Group gap="xs">
        <Button variant="default" size="xs" onClick={() => setSpostamento((s) => s - 1)}>
          ‹
        </Button>
        <Text fw={700}>
          Dal {dataBreve(dal)} al {dataBreve(al)}
        </Text>
        <Button variant="default" size="xs" onClick={() => setSpostamento((s) => s + 1)}>
          ›
        </Button>
        {spostamento !== 0 && (
          <Button variant="subtle" size="xs" onClick={() => setSpostamento(0)}>
            Ultimo periodo chiuso
          </Button>
        )}
        <Text size="sm" ml="md">
          Totale <b>{ore(totali)} h</b>
        </Text>
      </Group>
      <Scorre>
        <Table striped stickyHeader withColumnBorders>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Tecnico</Table.Th>
              {usati.map((c) => (
                <Table.Th key={c} ta="right">
                  {nomeCantiere(c)}
                </Table.Th>
              ))}
              <Table.Th ta="right">Lavori a sé</Table.Th>
              <Table.Th ta="right">Da collegare</Table.Th>
              <Table.Th ta="right">Totale</Table.Th>
              <Table.Th ta="right">Giorni non lavorati</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {elenco.map((r) => (
              <Table.Tr key={r.tecnico}>
                <Table.Td fw={600}>{nomi[r.tecnico] ?? "…"}</Table.Td>
                {usati.map((c) => (
                  <Table.Td key={c} ta="right">
                    {r.perCantiere[c] ? ore(r.perCantiere[c]) : ""}
                  </Table.Td>
                ))}
                <Table.Td ta="right">{r.aSe ? ore(r.aSe) : ""}</Table.Td>
                <Table.Td ta="right">{r.daCollegare ? ore(r.daCollegare) : ""}</Table.Td>
                <Table.Td ta="right" fw={700}>
                  {ore(r.totale)}
                  {r.daConfermare > 0 && (
                    <Badge ml={4} size="xs" color="orange" variant="light">
                      {ore(r.daConfermare)} da confermare
                    </Badge>
                  )}
                </Table.Td>
                <Table.Td ta="right">{r.nonLavorati || ""}</Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
        {elenco.length === 0 && (
          <Text c="dimmed" ta="center" mt="md">
            Nessuna ora nel periodo
          </Text>
        )}
      </Scorre>
    </Pagina>
  );
}
