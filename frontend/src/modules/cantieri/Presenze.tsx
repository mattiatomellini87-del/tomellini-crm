import { useState } from "react";
import { Badge, Button, Checkbox, Group, Modal, NumberInput, Select, Stack, Table, Tabs, Text, TextInput, Textarea, Title } from "@mantine/core";
import { DatePickerInput } from "@mantine/dates";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { SchedaElenco, useTelefono } from "../../core/Telefono";
import { Pagina, Scorre } from "../../core/Pagina";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import {
  aggiungiOre,
  collegaLavoro,
  confermaPresenza,
  correggiPresenza,
  elencoCantieri,
  elencoLavori,
  elencoPresenze,
  lavoroASe,
  oreMancanti,
  scartaLavoro,
  useUtenti,
  type Cantiere,
  type LavoroManuale,
  type Presenza,
} from "./api";
import { scaricaCsv } from "./csv";
import { MOTIVI_NON_LAVORATO, STATI_PRESENZA, dataBreve, giorno, ore, numero } from "./etichette";

const MEZZORA = { step: 0.5, min: 0.5, max: 24, decimalScale: 1, decimalSeparator: "," } as const;
const mezzora = (n: number) => Math.round(n * 2) / 2 === n;

function AggiungiOre({ cantieri, tecnici, onFatto }: { cantieri: Cantiere[]; tecnici: { value: string; label: string }[]; onFatto: () => void }) {
  const [cantiere, setCantiere] = useState<string | null>(null);
  const [tecnico, setTecnico] = useState<string | null>(null);
  const [data, setData] = useState<string | null>(giorno(new Date()));
  const [valore, setValore] = useState<number | string>(8);
  const [note, setNote] = useState("");
  const salva = useMutation({
    mutationFn: () => aggiungiOre({ can_can_id: cantiere!, cor_ute_id: tecnico!, data: data!, ore: String(valore), note: note.trim() || null }),
    onSuccess: () => {
      avvisaOk("Ore aggiunte e confermate");
      onFatto();
    },
    onError: avvisaErrore,
  });
  const n = Number(valore);
  return (
    <Stack>
      <Select label="Cantiere" searchable data={cantieri.map((c) => ({ value: c.id, label: `${numero(c)} · ${c.nome}` }))} value={cantiere} onChange={setCantiere} />
      <Select label="Tecnico" searchable data={tecnici} value={tecnico} onChange={setTecnico} />
      <DatePickerInput label="Giorno (anche nel passato)" value={data} onChange={(v) => setData(v as string | null)} maxDate={new Date()} />
      <NumberInput label="Ore" {...MEZZORA} value={valore} onChange={setValore} error={n && !mezzora(n) ? "Solo mezz'ore (es. 7,5)" : undefined} />
      <Textarea label="Note" autosize value={note} onChange={(e) => setNote(e.currentTarget.value)} />
      <Group justify="flex-end">
        <Button color="green" disabled={!cantiere || !tecnico || !data || !n || !mezzora(n)} loading={salva.isPending} onClick={() => salva.mutate()}>
          Aggiungi ore
        </Button>
      </Group>
    </Stack>
  );
}

function Correggi({ p, onFatto }: { p: Presenza; onFatto: () => void }) {
  const [valore, setValore] = useState<number | string>(Number(p.ore ?? 0));
  const [motivo, setMotivo] = useState("");
  const confermata = p.stato !== "da_confermare";
  const salva = useMutation({
    mutationFn: () => correggiPresenza(p.id, String(valore), motivo.trim() || null),
    onSuccess: () => {
      avvisaOk(confermata ? "Ore corrette: alla commessa va solo la differenza" : "Ore corrette e confermate");
      onFatto();
    },
    onError: avvisaErrore,
  });
  const n = Number(valore);
  return (
    <Stack>
      <NumberInput label="Ore" {...MEZZORA} min={0} value={valore} onChange={setValore} error={!mezzora(n) ? "Solo mezz'ore" : undefined} />
      <Textarea
        label={confermata ? "Motivo della correzione (resta nello storico)" : "Note"}
        required={confermata}
        autosize
        value={motivo}
        onChange={(e) => setMotivo(e.currentTarget.value)}
      />
      <Group justify="flex-end">
        <Button color="green" disabled={!mezzora(n) || (confermata && !motivo.trim())} loading={salva.isPending} onClick={() => salva.mutate()}>
          Salva correzione
        </Button>
      </Group>
    </Stack>
  );
}

function Mancanti({ nomi }: { nomi: Record<string, string> }) {
  const { data = [] } = useQuery({ queryKey: ["cantieri", "ore-mancanti"], queryFn: oreMancanti });
  return (
    <Table striped>
      <Table.Thead>
        <Table.Tr>
          <Table.Th>Giorno</Table.Th>
          <Table.Th>Tecnico</Table.Th>
          <Table.Th>Cantiere</Table.Th>
        </Table.Tr>
      </Table.Thead>
      <Table.Tbody>
        {data.map((g) => (
          <Table.Tr key={`${g.data}-${g.cor_ute_id}-${g.can_can_id}`}>
            <Table.Td>{dataBreve(g.data)}</Table.Td>
            <Table.Td>{nomi[g.cor_ute_id] ?? "…"}</Table.Td>
            <Table.Td>
              <Link to={`/commesse/${g.can_can_id}`}>
                {g.cantiere_codice} · {g.cantiere_nome}
              </Link>
            </Table.Td>
          </Table.Tr>
        ))}
        {data.length === 0 && (
          <Table.Tr>
            <Table.Td colSpan={3}>
              <Text c="dimmed">Nessun giorno mancante</Text>
            </Table.Td>
          </Table.Tr>
        )}
      </Table.Tbody>
    </Table>
  );
}

function LavoriDaCollegare({ nomi, cantieri }: { nomi: Record<string, string>; cantieri: Cantiere[] }) {
  const telefono = useTelefono();
  const coda = useQueryClient();
  const { data = [] } = useQuery({ queryKey: ["cantieri", "lavori", "da_collegare"], queryFn: () => elencoLavori({ stato: "da_collegare" }) });
  const [scelte, setScelte] = useState<Record<string, string | null>>({});
  const esegui = useMutation({
    mutationFn: (f: () => Promise<LavoroManuale>) => f(),
    onSuccess: () => coda.invalidateQueries({ queryKey: ["cantieri"] }),
    onError: avvisaErrore,
  });
  if (telefono)
    return (
      <div>
        {data.map((l) => (
          <SchedaElenco
            key={l.id}
            titolo={l.descrizione}
            destra={`${ore(l.ore)} h`}
            sotto={[dataBreve(l.data), nomi[l.cor_ute_id], l.cliente, l.luogo].filter(Boolean).join(" · ")}
            etichette={
              <Select
                w="100%"
                searchable
                placeholder="Cantiere"
                data={cantieri.map((c) => ({ value: c.id, label: `${numero(c)} · ${c.nome}` }))}
                value={scelte[l.id] ?? null}
                onChange={(v) => setScelte((s) => ({ ...s, [l.id]: v }))}
              />
            }
            azioni={
              <>
                <Button color="green" disabled={!scelte[l.id]} onClick={() => esegui.mutate(() => collegaLavoro(l.id, scelte[l.id]!))}>
                  Collega
                </Button>
                <Button variant="default" onClick={() => esegui.mutate(() => lavoroASe(l.id))}>
                  A sé
                </Button>
                <Button variant="subtle" color="gray" onClick={() => esegui.mutate(() => scartaLavoro(l.id, null))}>
                  Scarta
                </Button>
              </>
            }
          />
        ))}
        {data.length === 0 && <Text c="dimmed">Nessun lavoro da collegare</Text>}
      </div>
    );
  return (
    <Table striped>
      <Table.Thead>
        <Table.Tr>
          <Table.Th>Giorno</Table.Th>
          <Table.Th>Tecnico</Table.Th>
          <Table.Th ta="right">Ore</Table.Th>
          <Table.Th>Cliente</Table.Th>
          <Table.Th>Luogo</Table.Th>
          <Table.Th>Lavoro fatto</Table.Th>
          <Table.Th>Collega a</Table.Th>
          <Table.Th />
        </Table.Tr>
      </Table.Thead>
      <Table.Tbody>
        {data.map((l) => (
          <Table.Tr key={l.id}>
            <Table.Td>{dataBreve(l.data)}</Table.Td>
            <Table.Td>{nomi[l.cor_ute_id] ?? "…"}</Table.Td>
            <Table.Td ta="right">{ore(l.ore)}</Table.Td>
            <Table.Td>{l.cliente}</Table.Td>
            <Table.Td>{l.luogo}</Table.Td>
            <Table.Td>{l.descrizione}</Table.Td>
            <Table.Td>
              <Select
                size="xs"
                searchable
                placeholder="Cantiere"
                data={cantieri.map((c) => ({ value: c.id, label: `${numero(c)} · ${c.nome}` }))}
                value={scelte[l.id] ?? null}
                onChange={(v) => setScelte((s) => ({ ...s, [l.id]: v }))}
              />
            </Table.Td>
            <Table.Td>
              <Group gap={4} wrap="nowrap">
                <Button size="xs" color="green" disabled={!scelte[l.id]} onClick={() => esegui.mutate(() => collegaLavoro(l.id, scelte[l.id]!))}>
                  Collega
                </Button>
                <Button size="xs" variant="default" onClick={() => esegui.mutate(() => lavoroASe(l.id))}>
                  Lavoro a sé
                </Button>
                <Button size="xs" variant="subtle" color="gray" onClick={() => esegui.mutate(() => scartaLavoro(l.id, null))}>
                  Scarta
                </Button>
              </Group>
            </Table.Td>
          </Table.Tr>
        ))}
        {data.length === 0 && (
          <Table.Tr>
            <Table.Td colSpan={8}>
              <Text c="dimmed">Nessun lavoro da collegare</Text>
            </Table.Td>
          </Table.Tr>
        )}
      </Table.Tbody>
    </Table>
  );
}

/** Presenze: l'ufficio controlla, conferma, aggiunge e corregge le ore (anche nel passato). */
export function Presenze({ cantiereId }: { cantiereId?: string }) {
  const coda = useQueryClient();
  const telefono = useTelefono();
  const [filtriAperti, setFiltriAperti] = useState(false);
  const { nomi, tecnici } = useUtenti();
  const [tecnico, setTecnico] = useState<string | null>(null);
  const [cantiere, setCantiere] = useState<string | null>(cantiereId ?? null);
  const [stato, setStato] = useState<string | null>(null);
  const [periodo, setPeriodo] = useState<[string | null, string | null]>([null, null]);
  const [testo, setTesto] = useState("");
  const [scelte, setScelte] = useState<string[]>([]);
  const [aggiungi, setAggiungi] = useState(false);
  const [scheda, setScheda] = useState("ore");
  const [correggi, setCorreggi] = useState<Presenza | null>(null);
  const { data: cantieri = [] } = useQuery({ queryKey: ["cantieri", "elenco", null], queryFn: () => elencoCantieri({}) });
  const filtri = { can_can_id: cantiere ?? undefined, cor_ute_id: tecnico ?? undefined, stato, dal: periodo[0] ?? undefined, al: periodo[1] ?? undefined };
  const { data: presenze = [] } = useQuery({ queryKey: ["cantieri", "presenze", filtri], queryFn: () => elencoPresenze(filtri) });
  const perId = Object.fromEntries(cantieri.map((c) => [c.id, c]));
  const t = testo.trim().toLowerCase();
  const righe = t
    ? presenze.filter((p) => [nomi[p.cor_ute_id], (perId[p.can_can_id] && numero(perId[p.can_can_id])), perId[p.can_can_id]?.nome, p.note].some((v) => v?.toLowerCase().includes(t)))
    : presenze;
  const daConfermare = righe.filter((p) => p.stato === "da_confermare" && p.ore !== null);
  const aggiorna = () => coda.invalidateQueries({ queryKey: ["cantieri"] });
  const conferma = useMutation({
    mutationFn: async (ids: string[]) => {
      for (const id of ids) await confermaPresenza(id);
    },
    onSuccess: (_, ids) => {
      avvisaOk(ids.length > 1 ? `${ids.length} presenze confermate` : "Presenza confermata");
      setScelte([]);
      aggiorna();
    },
    onError: avvisaErrore,
  });
  const totale = righe.reduce((s, p) => s + (p.non_lavorato ? 0 : Number(p.ore ?? 0)), 0);
  const tecniciOpzioni = tecnici.map((x) => ({ value: x.id, label: nomi[x.id] }));
  const esporta = () =>
    scaricaCsv("presenze.csv", [
      ["Giorno", "Tecnico", "Cantiere", "Ore", "Stato", "Note"],
      ...righe.map((p) => [
        dataBreve(p.data),
        nomi[p.cor_ute_id],
        `${(perId[p.can_can_id] && numero(perId[p.can_can_id])) ?? ""} ${perId[p.can_can_id]?.nome ?? ""}`,
        p.non_lavorato ? "non lavorato" : ore(p.ore),
        STATI_PRESENZA[p.stato].etichetta,
        p.note,
      ]),
    ]);

  const tabella = telefono ? (
    <div>
      {righe.map((p) => (
        <SchedaElenco
          key={p.id}
          titolo={nomi[p.cor_ute_id] ?? "…"}
          destra={p.non_lavorato ? MOTIVI_NON_LAVORATO[p.motivo_non_lavorato ?? "altro"] : `${ore(p.ore)} h`}
          sotto={`${dataBreve(p.data)}${cantiereId ? "" : ` · ${perId[p.can_can_id]?.nome ?? ""}`}`}
          etichette={
            <>
              <Badge size="md" variant="light" color={STATI_PRESENZA[p.stato].colore}>
                {STATI_PRESENZA[p.stato].etichetta}
              </Badge>
              {p.note && <Text fz={13}>{p.note}</Text>}
            </>
          }
          azioni={
            !p.non_lavorato && (
              <>
                {p.stato === "da_confermare" && p.ore !== null && (
                  <Button color="green" onClick={() => conferma.mutate([p.id])}>
                    Conferma
                  </Button>
                )}
                <Button variant="default" onClick={() => setCorreggi(p)}>
                  Correggi
                </Button>
              </>
            )
          }
        />
      ))}
    </div>
  ) : (
    <Table striped highlightOnHover stickyHeader>
      <Table.Thead>
        <Table.Tr>
          <Table.Th w={30}>
            <Checkbox
              checked={daConfermare.length > 0 && scelte.length === daConfermare.length}
              onChange={(e) => setScelte(e.currentTarget.checked ? daConfermare.map((p) => p.id) : [])}
            />
          </Table.Th>
          <Table.Th>Giorno</Table.Th>
          <Table.Th>Tecnico</Table.Th>
          {!cantiereId && <Table.Th>Cantiere</Table.Th>}
          <Table.Th ta="right">Ore</Table.Th>
          <Table.Th>Stato</Table.Th>
          <Table.Th>Note</Table.Th>
          <Table.Th />
        </Table.Tr>
      </Table.Thead>
      <Table.Tbody>
        {righe.map((p) => (
          <Table.Tr key={p.id}>
            <Table.Td>
              {p.stato === "da_confermare" && p.ore !== null && (
                <Checkbox checked={scelte.includes(p.id)} onChange={(e) => setScelte((s) => (e.currentTarget.checked ? [...s, p.id] : s.filter((x) => x !== p.id)))} />
              )}
            </Table.Td>
            <Table.Td>{dataBreve(p.data)}</Table.Td>
            <Table.Td>{nomi[p.cor_ute_id] ?? "…"}</Table.Td>
            {!cantiereId && (
              <Table.Td>
                <Link to={`/commesse/${p.can_can_id}`}>{(perId[p.can_can_id] && numero(perId[p.can_can_id])) ?? "…"}</Link> {perId[p.can_can_id]?.nome}
              </Table.Td>
            )}
            <Table.Td ta="right" fw={600}>
              {p.non_lavorato ? (
                <Badge color="gray" variant="light">
                  {MOTIVI_NON_LAVORATO[p.motivo_non_lavorato ?? "altro"]}
                </Badge>
              ) : (
                ore(p.ore)
              )}
            </Table.Td>
            <Table.Td>
              <Badge variant="light" color={STATI_PRESENZA[p.stato].colore}>
                {STATI_PRESENZA[p.stato].etichetta}
              </Badge>
            </Table.Td>
            <Table.Td>
              {p.note && (
                <Text size="sm" style={!p.nota_fatta_il ? { background: "var(--mantine-color-yellow-1)", fontWeight: 600 } : undefined}>
                  {p.note}
                </Text>
              )}
            </Table.Td>
            <Table.Td>
              <Group gap={4} wrap="nowrap">
                {p.stato === "da_confermare" && p.ore !== null && (
                  <Button size="xs" color="green" onClick={() => conferma.mutate([p.id])}>
                    Conferma
                  </Button>
                )}
                {!p.non_lavorato && (
                  <Button size="xs" variant="default" onClick={() => setCorreggi(p)}>
                    Correggi
                  </Button>
                )}
              </Group>
            </Table.Td>
          </Table.Tr>
        ))}
      </Table.Tbody>
    </Table>
  );

  const filtriEAzioni = telefono && !filtriAperti ? (
    <Group justify="space-between">
      <Button variant="default" onClick={() => setFiltriAperti(true)}>
        Filtri ▾
      </Button>
      <Text fz={15}>
        Totale <b>{ore(totale)} h</b>
      </Text>
    </Group>
  ) : (
    <Group align="flex-end" gap="xs">
      <TextInput label="Cerca" placeholder="Tecnico, cantiere, note" value={testo} onChange={(e) => setTesto(e.currentTarget.value)} style={{ flex: 1 }} />
      <Select label="Tecnico" clearable searchable w={180} data={tecniciOpzioni} value={tecnico} onChange={setTecnico} />
      {!cantiereId && (
        <Select
          label="Cantiere"
          clearable
          searchable
          w={220}
          data={cantieri.map((c) => ({ value: c.id, label: `${numero(c)} · ${c.nome}` }))}
          value={cantiere}
          onChange={setCantiere}
        />
      )}
      <Select
        label="Stato"
        clearable
        w={150}
        data={Object.entries(STATI_PRESENZA).map(([value, s]) => ({ value, label: s.etichetta }))}
        value={stato}
        onChange={setStato}
      />
      <DatePickerInput type="range" label="Periodo" clearable w={220} value={periodo} onChange={(v) => setPeriodo([v[0] as string | null, v[1] as string | null])} />
      <Text size="sm" mb={6}>
        Totale <b>{ore(totale)} h</b>
      </Text>
    </Group>
  );

  const pulsanti = (
    <>
      <Button visibleFrom="sm" color="green" disabled={!scelte.length} loading={conferma.isPending} onClick={() => conferma.mutate(scelte)}>
        Conferma selezionate ({scelte.length})
      </Button>
      <Button variant="default" onClick={esporta}>
        Esporta CSV
      </Button>
      <Button visibleFrom={cantiereId ? undefined : "sm"} onClick={() => setAggiungi(true)}>Aggiungi ore</Button>
    </>
  );

  const finestre = (
    <>
      <Modal opened={aggiungi} onClose={() => setAggiungi(false)} title="Aggiungi ore">
        <AggiungiOre
          cantieri={cantiereId ? cantieri.filter((c) => c.id === cantiereId) : cantieri}
          tecnici={tecniciOpzioni}
          onFatto={() => {
            setAggiungi(false);
            aggiorna();
          }}
        />
      </Modal>
      <Modal opened={!!correggi} onClose={() => setCorreggi(null)} title="Correggi ore">
        {correggi && (
          <Correggi
            p={correggi}
            onFatto={() => {
              setCorreggi(null);
              aggiorna();
            }}
          />
        )}
      </Modal>
    </>
  );

  if (cantiereId)
    return (
      <Stack gap="xs">
        <Group justify="flex-end">{pulsanti}</Group>
        {filtriEAzioni}
        {tabella}
        {finestre}
      </Stack>
    );

  return (
    <Pagina
      principale={<Button onClick={() => setAggiungi(true)}>+ Ore</Button>}
      titolo={<Title order={2}>Presenze</Title>}
      azioni={
        <>
          {pulsanti}
          <Button variant="default" component={Link} to="/commesse/riepilogo-ore">
            Riepilogo ore
          </Button>
        </>
      }
    >
      <Tabs value={scheda} onChange={(v) => setScheda(v ?? "ore")}>
        <Tabs.List>
          <Tabs.Tab value="ore">Ore</Tabs.Tab>
          <Tabs.Tab value="mancanti">Giorni senza ore</Tabs.Tab>
          <Tabs.Tab value="lavori">Lavori da collegare</Tabs.Tab>
        </Tabs.List>
      </Tabs>
      {scheda === "ore" && filtriEAzioni}
      <Scorre>
        {scheda === "ore" && tabella}
        {scheda === "mancanti" && <Mancanti nomi={nomi} />}
        {scheda === "lavori" && (
          <>
            <Text size="sm" c="dimmed" my={4}>
              Lavori scritti dai tecnici fuori dall'elenco: collegali a un cantiere (le ore vanno alla commessa) o tienili come lavoro a sé.
            </Text>
            <LavoriDaCollegare nomi={nomi} cantieri={cantieri} />
          </>
        )}
      </Scorre>
      {finestre}
    </Pagina>
  );
}
