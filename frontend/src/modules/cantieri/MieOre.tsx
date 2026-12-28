import { useState } from "react";
import { ActionIcon, Anchor, Badge, Button, Card, Group, SegmentedControl, Select, Stack, Text, TextInput, Textarea, Title } from "@mantine/core";
import { DatePickerInput } from "@mantine/dates";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { useUtente } from "../../core/autenticazione";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { cantieriAperti, inviaLavoroManuale, inviaOre, mieOre, mieOreMancanti, usciteDelGiorno, useUtenti, type GiornoMancante } from "./api";
import { MOTIVI_NON_LAVORATO, STATI_PRESENZA, dataBreve, giorno, linkMaps, nuovoId, ore, oreLunghe } from "./etichette";
import { AggiungiFoto } from "./FotoVideo";
import { PromemoriaOre } from "./PromemoriaOre";
import classi from "./cantieri.module.css";


function Ore({ valore, onCambia }: { valore: number; onCambia: (n: number) => void }) {
  return (
    <Group gap="xs" justify="center">
      <ActionIcon size={44} radius="xl" variant="default" aria-label="Meno mezz'ora" onClick={() => onCambia(Math.max(0, valore - 0.5))}>
        −
      </ActionIcon>
      <Text fw={800} fz={26} w={110} ta="center">
        {oreLunghe(valore)}
      </Text>
      <ActionIcon size={44} radius="xl" variant="default" aria-label="Più mezz'ora" onClick={() => onCambia(Math.min(24, valore + 0.5))}>
        +
      </ActionIcon>
    </Group>
  );
}

function InserisciOre({ giornoIniziale, cantiereIniziale }: { giornoIniziale: string; cantiereIniziale: string | null }) {
  const io = useUtente();
  const coda = useQueryClient();
  const { nomi } = useUtenti();
  const [g, setG] = useState(giornoIniziale);
  const { data: uscite = [] } = useQuery({ queryKey: ["cantieri", "app", "uscite", g], queryFn: () => usciteDelGiorno(g) });
  const { data: aperti = [] } = useQuery({ queryKey: ["cantieri", "app", "aperti"], queryFn: cantieriAperti });
  const [scelto, setScelto] = useState<string | null>(cantiereIniziale);
  const cantiere = scelto ?? uscite[0]?.can_can_id ?? null;
  const uscita = uscite.find((u) => u.can_can_id === cantiere);
  const sonoCapo = !!uscita && uscita.caposquadra_id === io.id;
  const persone = sonoCapo ? uscita!.persone : [io.id];
  const [valori, setValori] = useState<Record<string, number>>({});
  const [note, setNote] = useState("");
  const invia = useMutation({
    mutationFn: async () => {
      for (const p of persone) {
        const n = valori[p] ?? 8;
        if (!n) continue;
        await inviaOre({ id: nuovoId(), can_can_id: cantiere!, data: g, ore: String(n), note: p === io.id ? note.trim() || null : null, modo: "scelto_a_mano", per_cor_ute_id: p === io.id ? null : p });
      }
    },
    onSuccess: () => {
      avvisaOk("Ore inviate all'ufficio");
      setNote("");
      coda.invalidateQueries({ queryKey: ["cantieri"] });
    },
    onError: avvisaErrore,
  });
  const opzioni = [
    ...uscite.map((u) => ({ value: u.can_can_id, label: `★ ${u.cantiere_codice} · ${u.cantiere_nome}` })),
    ...aperti.filter((a) => !uscite.some((u) => u.can_can_id === a.id)).map((a) => ({ value: a.id, label: `${a.codice} · ${a.nome}` })),
  ];

  return (
    <Stack gap="sm">
      <DatePickerInput label="Giorno" value={g} maxDate={new Date()} onChange={(v) => v && setG(v as string)} />
      <Select label="Cantiere" searchable data={opzioni} value={cantiere} onChange={setScelto} placeholder="Scegli il cantiere" />
      {uscita && (
        <Card withBorder padding="xs">
          <Text size="sm">{uscita.indirizzo}</Text>
          <Text size="xs" c="dimmed">
            {uscita.ora_inizio.slice(0, 5)}–{uscita.ora_fine.slice(0, 5)} · {uscita.persone.map((p) => nomi[p] ?? "…").join(", ")}
          </Text>
          {uscita.nota_evidenza && (
            <Text mt={4} className={classi.nota}>
              ⚠ {uscita.nota_evidenza}
            </Text>
          )}
          <Group mt={6} grow>
            <Button component="a" href={linkMaps(uscita)} target="_blank" rel="noreferrer" variant="light">
              Apri in Google Maps
            </Button>
            <Button component={Link} to={`/commesse/${uscita.can_can_id}/lavoro`} variant="default">
              Vedi lavoro
            </Button>
          </Group>
          {g === giorno(new Date()) && (
            <Stack mt={6}>
              <AggiungiFoto cantiereId={uscita.can_can_id} />
            </Stack>
          )}
        </Card>
      )}
      {persone.map((p) => (
        <Stack key={p} gap={2}>
          {sonoCapo && (
            <Text size="sm" fw={600} ta="center">
              {p === io.id ? "Io" : nomi[p] ?? "…"}
            </Text>
          )}
          <Ore valore={valori[p] ?? 8} onCambia={(n) => setValori((v) => ({ ...v, [p]: n }))} />
        </Stack>
      ))}
      <Textarea label="Note per l'ufficio (es. materiale da portare)" autosize minRows={2} value={note} onChange={(e) => setNote(e.currentTarget.value)} />
      <Button size="lg" color="green" disabled={!cantiere} loading={invia.isPending} onClick={() => invia.mutate()}>
        Invia
      </Button>
    </Stack>
  );
}

function LavoroNonInElenco() {
  const coda = useQueryClient();
  const [dati, setDati] = useState({ cliente: "", luogo: "", descrizione: "", note: "" });
  const [g, setG] = useState(giorno(new Date()));
  const [valore, setValore] = useState(8);
  const imposta = (campo: string, v: string) => setDati((d) => ({ ...d, [campo]: v }));
  const invia = useMutation({
    mutationFn: () =>
      inviaLavoroManuale({
        id: nuovoId(),
        data: g,
        ore: String(valore),
        cliente: dati.cliente.trim() || null,
        luogo: dati.luogo.trim() || null,
        descrizione: dati.descrizione.trim() || null,
        note: dati.note.trim() || null,
      }),
    onSuccess: () => {
      avvisaOk("Lavoro inviato: l'ufficio lo collega al cantiere giusto");
      setDati({ cliente: "", luogo: "", descrizione: "", note: "" });
      coda.invalidateQueries({ queryKey: ["cantieri"] });
    },
    onError: avvisaErrore,
  });
  return (
    <Stack gap="sm">
      <TextInput label="Cliente" value={dati.cliente} onChange={(e) => imposta("cliente", e.currentTarget.value)} />
      <TextInput label="Luogo" value={dati.luogo} onChange={(e) => imposta("luogo", e.currentTarget.value)} />
      <Textarea label="Lavoro fatto" autosize minRows={2} value={dati.descrizione} onChange={(e) => imposta("descrizione", e.currentTarget.value)} />
      <DatePickerInput label="Giorno" value={g} maxDate={new Date()} onChange={(v) => v && setG(v as string)} />
      <Ore valore={valore} onCambia={setValore} />
      <Textarea label="Note per l'ufficio" autosize value={dati.note} onChange={(e) => imposta("note", e.currentTarget.value)} />
      <Button size="lg" color="green" disabled={!valore || !(dati.cliente || dati.descrizione)} loading={invia.isPending} onClick={() => invia.mutate()}>
        Invia
      </Button>
    </Stack>
  );
}

function Ultime() {
  const oggi = new Date();
  const dal = giorno(new Date(oggi.getFullYear(), oggi.getMonth(), oggi.getDate() - 14));
  const { data = [] } = useQuery({ queryKey: ["cantieri", "app", "mie-ore", dal], queryFn: () => mieOre(dal, giorno(oggi)) });
  const { data: mancanti = [] } = useQuery({ queryKey: ["cantieri", "mie-ore-mancanti"], queryFn: mieOreMancanti });
  return (
    <Stack gap={4}>
      <Title order={5}>Ultimi 14 giorni</Title>
      {mancanti.length > 0 && <Badge color="orange">Mancano le ore di {mancanti.length} giorni</Badge>}
      {data.map((p) => (
        <Group key={p.id} justify="space-between">
          <Text size="sm">{dataBreve(p.data)}</Text>
          <Text size="sm" fw={600}>
            {p.non_lavorato ? MOTIVI_NON_LAVORATO[p.motivo_non_lavorato ?? "altro"] : `${ore(p.ore)} h`}
          </Text>
          <Badge size="xs" variant="light" color={STATI_PRESENZA[p.stato].colore}>
            {STATI_PRESENZA[p.stato].etichetta}
          </Badge>
        </Group>
      ))}
    </Stack>
  );
}

/** Pagina del tecnico (ruolo Cantiere) nel gestionale, prima della PWA. */
export function MieOre() {
  const [scheda, setScheda] = useState("ore");
  const [preset, setPreset] = useState<{ g: string; c: string | null; chiave: number }>({ g: giorno(new Date()), c: null, chiave: 0 });
  const daPromemoria = (m: GiornoMancante) => {
    setScheda("ore");
    setPreset((p) => ({ g: m.data, c: m.can_can_id, chiave: p.chiave + 1 }));
  };
  return (
    <Stack className={classi.telefono} gap="sm" p="xs">
      <PromemoriaOre onInserisci={daPromemoria} />
      <SegmentedControl
        fullWidth
        value={scheda}
        onChange={setScheda}
        data={[
          { value: "ore", label: "Le mie ore" },
          { value: "lavoro", label: "Lavoro non in elenco" },
        ]}
      />
      {scheda === "ore" ? <InserisciOre key={preset.chiave} giornoIniziale={preset.g} cantiereIniziale={preset.c} /> : <LavoroNonInElenco />}
      <Ultime />
      <Anchor component={Link} to="/calendario" size="sm" ta="center">
        Le mie uscite in calendario
      </Anchor>
    </Stack>
  );
}
