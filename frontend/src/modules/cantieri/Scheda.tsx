import { useState } from "react";
import { Anchor, Badge, Button, Grid, Group, Modal, NumberInput, Stack, Table, Tabs, Text, TextInput, Textarea, Title } from "@mantine/core";
import { useDebouncedValue } from "@mantine/hooks";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { useTelefono } from "../../core/Telefono";
import { useUtente } from "../../core/autenticazione";
import { Pagina, Scorre } from "../../core/Pagina";
import { apriDocumento, apriFile } from "../../core/api";
import { formattaDataOra } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { cambiaStato, cerca, diario, elencoUscite, leggiCantiere, modificaCantiere, percorsoPdfLavoro, useUtenti, type Cantiere, type StatoCantiere, type Uscita } from "./api";
import { ChiudiCommessa, DatiCommessa, Economia, STATI_COMMESSA, useCommessa } from "./Commessa";
import { DaFare } from "./DaFare";
import { GiornoMontaggio, LavoroPronto } from "./GiornoMontaggio";
import { DialogoPianifica } from "./DialogoPianifica";
import { Documenti } from "./Documenti";
import { Mappa } from "./Mappa";
import { Presenze } from "./Presenze";
import { Scontrini } from "./Scontrini";
import { STATI_CANTIERE, dataBreve, indirizzo, linkMaps, numero } from "./etichette";
import classi from "./cantieri.module.css";

const AZIONI_STATO: { stato: StatoCantiere; etichetta: string; da: StatoCantiere[] }[] = [
  { stato: "aperto", etichetta: "Apri cantiere", da: ["pianificato", "sospeso", "chiuso"] },
  { stato: "sospeso", etichetta: "Sospendi", da: ["aperto", "chiuso"] },
  { stato: "chiuso", etichetta: "Chiudi cantiere", da: ["aperto"] },
  { stato: "archiviato", etichetta: "Archivia", da: ["chiuso"] },
];

function Dati({ c }: { c: Cantiere }) {
  const coda = useQueryClient();
  const [dati, setDati] = useState({
    nome: c.nome,
    via: c.via ?? "",
    cap: c.cap ?? "",
    comune: c.comune ?? "",
    provincia: c.provincia ?? "",
    istruzioni_accesso: c.istruzioni_accesso ?? "",
    note: c.note ?? "",
    raggio_m: c.raggio_m,
  });
  const [punto, setPunto] = useState<{ lat: number | null; lng: number | null }>({
    lat: c.lat === null ? null : Number(c.lat),
    lng: c.lng === null ? null : Number(c.lng),
  });
  const imposta = (campo: string, v: unknown) => setDati((d) => ({ ...d, [campo]: v }));
  const salva = useMutation({
    mutationFn: () =>
      modificaCantiere(c.id, {
        ...Object.fromEntries(Object.entries(dati).map(([k, v]) => [k, v === "" ? null : v])),
        lat: punto.lat === null ? null : punto.lat.toFixed(7),
        lng: punto.lng === null ? null : punto.lng.toFixed(7),
      }),
    onSuccess: () => {
      avvisaOk("Cantiere salvato");
      coda.invalidateQueries({ queryKey: ["cantieri"] });
    },
    onError: avvisaErrore,
  });
  return (
    <Grid>
      <Grid.Col span={{ base: 12, md: 5 }}>
        <Stack gap={6}>
          <TextInput label="Nome" value={dati.nome} onChange={(e) => imposta("nome", e.currentTarget.value)} />
          <Group grow>
            <TextInput label="Via" value={dati.via} onChange={(e) => imposta("via", e.currentTarget.value)} />
          </Group>
          <Group grow>
            <TextInput label="CAP" value={dati.cap} onChange={(e) => imposta("cap", e.currentTarget.value)} />
            <TextInput label="Comune" value={dati.comune} onChange={(e) => imposta("comune", e.currentTarget.value)} />
            <TextInput label="Prov." value={dati.provincia} onChange={(e) => imposta("provincia", e.currentTarget.value)} />
          </Group>
          <Textarea label="Come si entra" autosize value={dati.istruzioni_accesso} onChange={(e) => imposta("istruzioni_accesso", e.currentTarget.value)} />
          <Textarea label="Note" autosize value={dati.note} onChange={(e) => imposta("note", e.currentTarget.value)} />
          <NumberInput label="Raggio per riconoscere il cantiere (m)" min={20} max={5000} value={dati.raggio_m} onChange={(v) => imposta("raggio_m", Number(v) || 300)} />
          <Group justify="flex-end">
            <Button color="green" loading={salva.isPending} onClick={() => salva.mutate()}>
              Salva
            </Button>
          </Group>
        </Stack>
      </Grid.Col>
      <Grid.Col span={{ base: 12, md: 7 }}>
        <Text size="xs" c="dimmed" mb={4}>
          {punto.lat === null ? "Clicca sulla mappa per mettere il punto del cantiere" : "Trascina il punto se non è giusto, poi Salva"}
        </Text>
        <Mappa lat={punto.lat} lng={punto.lng} raggio={dati.raggio_m} altezza={380} onSposta={(lat, lng) => setPunto({ lat, lng })} />
      </Grid.Col>
    </Grid>
  );
}

function Uscite({ c, nomi }: { c: Cantiere; nomi: Record<string, string> }) {
  const { data = [] } = useQuery({ queryKey: ["cantieri", "uscite", "cantiere", c.id], queryFn: () => elencoUscite({ can_can_id: c.id }) });
  const [aperta, setAperta] = useState<{ id?: string } | null>(null);
  return (
    <Stack gap="xs">
      <Group justify="flex-end">
        <Button onClick={() => setAperta({})}>Pianifica uscita</Button>
      </Group>
      <Table striped highlightOnHover>
        <Table.Thead>
          <Table.Tr>
            <Table.Th>Giorni</Table.Th>
            <Table.Th>Orario</Table.Th>
            <Table.Th>Chi va</Table.Th>
            <Table.Th>Nota in evidenza</Table.Th>
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {data.map((u: Uscita) => (
            <Table.Tr key={u.id} style={{ cursor: "pointer" }} onClick={() => setAperta({ id: u.id })}>
              <Table.Td>
                {dataBreve(u.dal)}
                {u.al !== u.dal && ` – ${dataBreve(u.al)}`}
              </Table.Td>
              <Table.Td>
                {u.ora_inizio.slice(0, 5)}–{u.ora_fine.slice(0, 5)}
              </Table.Td>
              <Table.Td>{u.persone.map((p) => nomi[p] ?? "…").join(", ")}</Table.Td>
              <Table.Td>{u.nota_evidenza && <span className={classi.nota}>⚠ {u.nota_evidenza}</span>}</Table.Td>
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
      <Modal opened={!!aperta} onClose={() => setAperta(null)} title="Uscita in cantiere" size={720}>
        {aperta && <DialogoPianifica uscitaId={aperta.id} iniziale={{ can_can_id: c.id }} onFatto={() => setAperta(null)} />}
      </Modal>
    </Stack>
  );
}

const FASI: Record<string, string> = { prima: "Prima", durante: "Durante", dopo: "Dopo" };

/** Foto e diario: solo per ufficio e amministratore. Il cliente non vede mai le foto (Mattia, 26/12/2026). */
function Diario({ c, nomi }: { c: Cantiere; nomi: Record<string, string> }) {
  const { data = [] } = useQuery({ queryKey: ["cantieri", "diario", c.id], queryFn: () => diario(c.id) });
  return (
    <Stack gap="xs">
      <Text size="xs" c="dimmed">
        Solo per uso interno: foto e video non vanno mai al cliente (né PDF, né email, né WhatsApp, né link).
      </Text>
      <Table striped>
        <Table.Thead>
          <Table.Tr>
            <Table.Th>Quando</Table.Th>
            <Table.Th>Chi</Table.Th>
            <Table.Th>Tipo</Table.Th>
            <Table.Th>Testo</Table.Th>
            <Table.Th>Foto</Table.Th>
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {data.map((v) => (
            <Table.Tr key={v.id}>
              <Table.Td>{formattaDataOra(v.data_ora)}</Table.Td>
              <Table.Td>{nomi[v.cor_ute_id] ?? "…"}</Table.Td>
              <Table.Td>
                <Badge variant="light" color={v.tipo === "problema" ? "orange" : "gray"}>
                  {v.tipo}
                  {v.fase ? ` · ${FASI[v.fase] ?? v.fase}` : ""}
                </Badge>
              </Table.Td>
              <Table.Td>{v.testo}</Table.Td>
              <Table.Td>
                <Group gap={4}>
                  {v.documenti.map((d, i) => (
                    <Button key={d} size="compact-xs" variant="default" onClick={() => apriDocumento(d)}>
                      Foto {i + 1}
                    </Button>
                  ))}
                </Group>
              </Table.Td>
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
      {data.length === 0 && <Text c="dimmed">Ancora niente nel diario</Text>}
    </Stack>
  );
}

/** Pagina della commessa con il suo cantiere: Commesse unica (Mattia, 28/12/2026). */
export function Scheda() {
  const { id = "" } = useParams();
  const telefono = useTelefono();
  const [modifica, setModifica] = useState(false);
  const coda = useQueryClient();
  const { nomi } = useUtenti();
  const [scheda, setScheda] = useState<string>("dati");
  const [testo, setTesto] = useState("");
  const [cercato] = useDebouncedValue(testo.trim(), 300);
  const { data: c } = useQuery({ queryKey: ["cantieri", "cantiere", id], queryFn: () => leggiCantiere(id) });
  const { data: trovati = [] } = useQuery({ queryKey: ["cantieri", "cerca", id, cercato], queryFn: () => cerca(cercato, id), enabled: cercato.length >= 2 });
  const stato = useMutation({
    mutationFn: (s: StatoCantiere) => cambiaStato(id, s),
    onSuccess: (r) => {
      avvisaOk(`Cantiere ${STATI_CANTIERE[r.stato].etichetta}`);
      coda.invalidateQueries({ queryKey: ["cantieri"] });
    },
    onError: avvisaErrore,
  });
  const { data: m } = useCommessa(c?.com_com_id);
  const { ruolo } = useUtente();
  const ufficio = ruolo === "amministratore" || ruolo === "ufficio";
  if (!c) return <Text>Caricamento…</Text>;

  const dati = (
    <>
          {m && (
            <Badge variant="light" color={STATI_COMMESSA[m.stato]?.colore}>
              {STATI_COMMESSA[m.stato]?.etichetta}
            </Badge>
          )}
          <Badge variant="light" color={STATI_CANTIERE[c.stato].colore}>
            Cantiere {STATI_CANTIERE[c.stato].etichetta.toLowerCase()}
          </Badge>
          <Text size="sm">
            {c.cliente && c.ana_sog_id ? <Link to={`/anagrafiche/${c.ana_sog_id}`}>{c.cliente}</Link> : null} · {indirizzo(c)}
          </Text>
    </>
  );

  return (
    <Pagina
      principale={
        <Button variant="light" component="a" href={linkMaps(c)} target="_blank" rel="noreferrer">
          Maps
        </Button>
      }
      titolo={
        <Group gap="xs">
          <Title order={2}>
            {telefono ? numero(c) : <>Commessa {numero(c)} · {c.nome}</>}
          </Title>
          {!telefono && dati}
        </Group>
      }
      azioni={
        <>
          <TextInput size="xs" w={telefono ? "100%" : 220} placeholder="Cerca in questa commessa" value={testo} onChange={(e) => setTesto(e.currentTarget.value)} />
          <Button visibleFrom="sm" variant="default" component="a" href={linkMaps(c)} target="_blank" rel="noreferrer">
            Apri in Maps
          </Button>
          <Button variant="default" onClick={() => apriFile(percorsoPdfLavoro(c.id)).catch(avvisaErrore)}>
            Lavoro senza prezzi
          </Button>
          {AZIONI_STATO.filter((a) => a.da.includes(c.stato)).map((a) => (
            <Button key={a.stato} variant={a.stato === "aperto" ? "filled" : "default"} loading={stato.isPending} onClick={() => stato.mutate(a.stato)}>
              {a.etichetta}
            </Button>
          ))}
          {m && ufficio && <LavoroPronto m={m} />}
          {m && <ChiudiCommessa m={m} />}
        </>
      }
    >
      {telefono && (
        <div>
          <Text fz={16} fw={700}>
            {c.nome}
          </Text>
          <Group gap={6}>{dati}</Group>
        </div>
      )}
      {cercato.length >= 2 && (
        <Stack gap={2}>
          {trovati.map((r) => (
            <Text key={`${r.tipo}-${r.id}`} size="sm">
              <Badge size="xs" variant="light" mr={6}>
                {r.tipo}
              </Badge>
              <b>{r.titolo}</b> {r.dettaglio} {r.data ? `· ${dataBreve(r.data)}` : ""}
            </Text>
          ))}
          {trovati.length === 0 && (
            <Text size="sm" c="dimmed">
              Niente trovato
            </Text>
          )}
        </Stack>
      )}
      <Tabs value={scheda} onChange={(v) => setScheda(v ?? "dati")}>
        <Tabs.List>
          <Tabs.Tab value="dati">Riepilogo</Tabs.Tab>
          <Tabs.Tab value="pianificazione">Pianificazione</Tabs.Tab>
          <Tabs.Tab value="presenze">Ore</Tabs.Tab>
          <Tabs.Tab value="scontrini">Scontrini</Tabs.Tab>
          <Tabs.Tab value="documenti">Documenti e disegni</Tabs.Tab>
          <Tabs.Tab value="diario">Foto e diario</Tabs.Tab>
          <Tabs.Tab value="da-fare">Note da fare</Tabs.Tab>
          {m && <Tabs.Tab value="economia">Economia</Tabs.Tab>}
        </Tabs.List>
      </Tabs>
      <Scorre>
        {scheda === "dati" && (
          <>
            {ufficio && <GiornoMontaggio cantiereId={c.id} soggettoId={c.ana_sog_id} pronta={!!m?.pronta_il} />}
            {m && <DatiCommessa m={m} />}
            {telefono && !modifica ? (
              <Button fullWidth variant="default" onClick={() => setModifica(true)}>
                Indirizzo, accesso e mappa ▾
              </Button>
            ) : (
              <Dati key={c.id} c={c} />
            )}
          </>
        )}
        {scheda === "economia" && m && <Economia m={m} />}
        {scheda === "presenze" && <Presenze cantiereId={c.id} />}
        {scheda === "pianificazione" && <Uscite c={c} nomi={nomi} />}
        {scheda === "diario" && <Diario c={c} nomi={nomi} />}
        {scheda === "scontrini" && <Scontrini cantiereId={c.id} />}
        {scheda === "documenti" && <Documenti cantiere={c} />}
        {scheda === "da-fare" && <DaFare cantiereId={c.id} />}
      </Scorre>
      {c.lat === null && c.stato === "pianificato" && (
        <Anchor size="xs" c="orange" onClick={() => setScheda("dati")}>
          Per aprire il cantiere serve il punto sulla mappa
        </Anchor>
      )}
    </Pagina>
  );
}
