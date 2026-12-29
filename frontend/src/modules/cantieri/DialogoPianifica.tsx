import { useState } from "react";
import { Alert, Anchor, Button, Group, MultiSelect, SegmentedControl, Select, Stack, Text, Textarea } from "@mantine/core";
import { DatePicker, TimeInput } from "@mantine/dates";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTelefono } from "../../core/Telefono";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { creaUscita, elencoCantieri, elencoSquadre, leggiUscita, modificaUscita, togliUscita, useUtenti, type DatiUscita } from "./api";
import { dataBreve, linkMaps, numero } from "./etichette";

type Chi = "squadra" | "tecnici";

/** Finestra "Pianifica uscita": la stessa dalla pianificazione e dal Calendario (Mattia, 26/12/2026).
 *  Solo la nota in evidenza; le ore le inseriscono i tecnici. */
export function DialogoPianifica({
  uscitaId,
  iniziale,
  onFatto,
}: {
  uscitaId?: string | null;
  iniziale?: Partial<DatiUscita>;
  onFatto: () => void;
}) {
  const coda = useQueryClient();
  const { tecnici, nomi } = useUtenti();
  const { data: squadre = [] } = useQuery({ queryKey: ["cantieri", "squadre"], queryFn: elencoSquadre });
  const { data: cantieri = [] } = useQuery({ queryKey: ["cantieri", "elenco", "pianificabili"], queryFn: () => elencoCantieri({}) });
  const { data: esistente, isLoading } = useQuery({
    queryKey: ["cantieri", "uscita", uscitaId],
    queryFn: () => leggiUscita(uscitaId!),
    enabled: !!uscitaId,
  });
  if (uscitaId && (isLoading || !esistente)) return <Text>Caricamento…</Text>;
  const base: Partial<DatiUscita> = esistente ?? iniziale ?? {};
  return (
    <Modulo
      key={esistente?.id ?? "nuova"}
      base={base}
      uscitaId={uscitaId ?? null}
      cantieri={cantieri.filter((c) => c.stato !== "archiviato" && c.stato !== "chiuso")}
      squadre={squadre.filter((s) => s.stato !== "sciolta")}
      tecnici={tecnici.map((t) => ({ value: t.id, label: nomi[t.id] }))}
      onFatto={() => {
        coda.invalidateQueries({ queryKey: ["cantieri"] });
        coda.invalidateQueries({ queryKey: ["calendario"] });
        onFatto();
      }}
    />
  );
}

function Modulo({
  base,
  uscitaId,
  cantieri,
  squadre,
  tecnici,
  onFatto,
}: {
  base: Partial<DatiUscita>;
  uscitaId: string | null;
  cantieri: { id: string; codice: string; nome: string; via: string | null; cap: string | null; comune: string | null; provincia: string | null; lat: string | number | null; lng: string | number | null }[];
  squadre: { id: string; nome: string; membri: string[] }[];
  tecnici: { value: string; label: string }[];
  onFatto: () => void;
}) {
  const telefono = useTelefono();
  const [cantiere, setCantiere] = useState<string | null>(base.can_can_id ?? null);
  const [chi, setChi] = useState<Chi>(base.can_squ_id ? "squadra" : base.tecnici?.length ? "tecnici" : "squadra");
  const [squadra, setSquadra] = useState<string | null>(base.can_squ_id ?? null);
  const [persone, setPersone] = useState<string[]>(base.tecnici ?? []);
  const [giorni, setGiorni] = useState<[string | null, string | null]>([base.dal ?? null, base.al ?? null]);
  const [inizio, setInizio] = useState((base.ora_inizio ?? "08:00").slice(0, 5));
  const [fine, setFine] = useState((base.ora_fine ?? "17:00").slice(0, 5));
  const [nota, setNota] = useState(base.nota_evidenza ?? "");
  const c = cantieri.find((x) => x.id === cantiere);
  const membri = squadre.find((s) => s.id === squadra)?.membri ?? [];

  const dati = (): DatiUscita => ({
    can_can_id: cantiere!,
    can_squ_id: chi === "squadra" ? squadra : null,
    tecnici: persone.filter((p) => chi === "tecnici" || !membri.includes(p)),
    dal: giorni[0]!,
    al: giorni[1] ?? giorni[0]!,
    ora_inizio: inizio,
    ora_fine: fine,
    nota_evidenza: nota.trim() || null,
  });
  const salva = useMutation({
    mutationFn: () => (uscitaId ? modificaUscita(uscitaId, dati()) : creaUscita(dati())),
    onSuccess: () => {
      avvisaOk("Uscita salvata e messa in calendario");
      onFatto();
    },
    onError: avvisaErrore,
  });
  const togli = useMutation({
    mutationFn: () => togliUscita(uscitaId!),
    onSuccess: () => {
      avvisaOk("Uscita tolta, anche dal calendario");
      onFatto();
    },
    onError: avvisaErrore,
  });
  const pronta = !!cantiere && !!giorni[0] && (chi === "squadra" ? !!squadra : persone.length > 0) && fine > inizio;

  return (
    <Stack gap="sm">
      <Select
        label="Cantiere"
        required
        searchable
        data={cantieri.map((x) => ({ value: x.id, label: `${numero(x)} · ${x.nome}` }))}
        value={cantiere}
        onChange={setCantiere}
      />
      <div>
        <Text size="sm" fw={500} mb={4}>
          Chi va
        </Text>
        <SegmentedControl
          value={chi}
          onChange={(v) => setChi(v as Chi)}
          data={[
            { value: "squadra", label: "Squadra" },
            { value: "tecnici", label: "Tecnici singoli" },
          ]}
        />
      </div>
      {chi === "squadra" && (
        <Group grow align="flex-start">
          <Select label="Squadra" data={squadre.map((s) => ({ value: s.id, label: s.nome }))} value={squadra} onChange={setSquadra} />
          <MultiSelect
            label="Tecnici in più"
            searchable
            data={tecnici.filter((t) => !membri.includes(t.value))}
            value={persone.filter((p) => !membri.includes(p))}
            onChange={setPersone}
          />
        </Group>
      )}
      {chi === "tecnici" && <MultiSelect label="Tecnici" searchable data={tecnici} value={persone} onChange={setPersone} />}
      <div>
        <Text size="sm" fw={500} mb={4}>
          Giorni {giorni[0] ? `· dal ${dataBreve(giorni[0])}${giorni[1] ? ` al ${dataBreve(giorni[1])}` : ""}` : "· scegli il primo e l'ultimo"}
        </Text>
        <DatePicker
          type="range"
          allowSingleDateInRange
          numberOfColumns={telefono ? 1 : 2}
          value={giorni}
          onChange={(v) => setGiorni([v[0] as string | null, v[1] as string | null])}
          defaultDate={giorni[0] ?? undefined}
        />
      </div>
      <Group grow>
        <TimeInput label="Ora inizio" value={inizio} onChange={(e) => setInizio(e.currentTarget.value)} />
        <TimeInput label="Ora fine" value={fine} onChange={(e) => setFine(e.currentTarget.value)} error={fine <= inizio ? "Dopo l'inizio" : undefined} />
      </Group>
      <Textarea
        label="Nota in evidenza"
        placeholder="es. Portare il ponteggio, ritirare le vecchie finestre"
        autosize
        minRows={2}
        value={nota}
        onChange={(e) => setNota(e.currentTarget.value)}
        styles={{ input: { background: "var(--mantine-color-yellow-0)" } }}
      />
      {c && c.lat === null && <Alert color="orange">Il cantiere non ha ancora il punto sulla mappa: Maps userà l'indirizzo.</Alert>}
      <Group justify="space-between">
        <Group gap="xs">
          {uscitaId && (
            <Button variant="light" color="red" loading={togli.isPending} onClick={() => togli.mutate()}>
              Togli
            </Button>
          )}
          {c && (
            <Anchor href={linkMaps(c)} target="_blank" rel="noreferrer" size="sm">
              Apri in Maps
            </Anchor>
          )}
        </Group>
        <Button color="green" disabled={!pronta} loading={salva.isPending} onClick={() => salva.mutate()}>
          Salva
        </Button>
      </Group>
    </Stack>
  );
}
