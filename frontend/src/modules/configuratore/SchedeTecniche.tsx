// Schede tecniche dei materiali (spec 03, Allegato AF): un PDF si carica una volta e si collega a più voci del listino.
import { useState } from "react";
import {
  Anchor, Badge, Button, Checkbox, FileButton, Grid, Group, Modal, NavLink, Paper, SegmentedControl, Stack, Table, Text, TextInput, Title,
} from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, Navigate } from "react-router-dom";
import { Pagina, Scorre } from "../../core/Pagina";
import { apriDocumento } from "../../core/api";
import { useUtente } from "../../core/autenticazione";
import { formattaData } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import {
  archiviaScheda, caricaScheda, elencoSchede, modificaScheda, ripristinaScheda, segnaNonServe, sostituisciPdf, vociSchedabili,
  type RifVoce, type SchedaTecnica, type VoceSchedabile,
} from "./apiSchede";

const PAGINE_CONSIGLIATE = 4;
const CHIAVE = ["configuratore", "schede-tecniche"];
const SENZA = "senza-scheda";

const chiave = (v: RifVoce) => `${v.gruppo}|${v.codice}`;
const dimensione = (b: number) => (b < 1024 * 1024 ? `${Math.ceil(b / 1024)} KB` : `${(b / 1024 / 1024).toFixed(1).replace(".", ",")} MB`);
const pagine = (n: number) => (n === 1 ? "1 pagina" : `${n} pagine`);
const quanteVoci = (n: number) => (n === 1 ? "1 voce" : `${n} voci`);
const contiene = (testo: string, ...campi: string[]) => {
  const c = campi.join(" ").toLowerCase();
  return testo.toLowerCase().split(/\s+/).every((p) => c.includes(p));
};

export function SchedeTecniche() {
  if (useUtente().ruolo !== "amministratore") return <Navigate to="/configuratore" replace />;
  return <Gestione />;
}

function Gestione() {
  const qc = useQueryClient();
  const [stato, setStato] = useState<"attivo" | "archiviato">("attivo");
  const [testo, setTesto] = useState("");
  const [scelta, setScelta] = useState<string | null>(null);
  const [daSalvare, setDaSalvare] = useState(false);
  const [prossima, setProssima] = useState<(() => void) | null>(null);
  const { data: schede = [] } = useQuery({ queryKey: [...CHIAVE, stato], queryFn: () => elencoSchede(stato) });
  const { data: voci = [] } = useQuery({ queryKey: [...CHIAVE, "voci"], queryFn: vociSchedabili });
  const aggiorna = () => qc.invalidateQueries({ queryKey: CHIAVE });

  /** Prima di lasciare una scheda con modifiche non salvate si chiede. */
  const vai = (azione: () => void) => (daSalvare ? setProssima(() => azione) : azione());

  const carica = useMutation({
    mutationFn: async (file: File[]) => {
      let ultima: SchedaTecnica | null = null;
      for (const f of file) {
        try {
          ultima = await caricaScheda(f.name.replace(/\.pdf$/i, ""), f);
        } catch (e) {
          avvisaErrore(new Error(`${f.name}: ${e instanceof Error ? e.message : String(e)}`));
        }
      }
      return ultima;
    },
    onSuccess: async (s) => {
      await aggiorna();
      if (!s) return;
      setStato("attivo");
      setTesto("");
      setScelta(s.id);
      avvisaOk("Scheda caricata: ora scegli a quali voci vale");
    },
  });

  const mancanti = voci.filter((v) => v.avviso && !v.scheda_id && !v.non_serve).length;
  const elenco = schede.filter((s) => contiene(testo, s.titolo, ...s.voci.map((v) => v.nome)));
  const scheda = schede.find((s) => s.id === scelta);

  return (
    <Pagina
      titolo={<Title order={2}>Schede tecniche</Title>}
      azioni={
        <>
          <Button variant="default" component={Link} to="/configuratore/articoli">
            Articoli
          </Button>
          <FileButton multiple accept="application/pdf" onChange={(f) => f.length && vai(() => carica.mutate(f))}>
            {(p) => (
              <Button {...p} loading={carica.isPending}>
                Carica schede PDF
              </Button>
            )}
          </FileButton>
        </>
      }
    >
      <Scorre>
        <Grid gap="sm">
          <Grid.Col span={{ base: 12, md: 4, xl: 3 }} order={{ base: scelta ? 2 : 1, md: 1 }}>
            <Paper withBorder p="sm">
              <Stack gap="xs">
                <TextInput aria-label="Cerca scheda" placeholder="Cerca scheda o voce" value={testo} onChange={(e) => setTesto(e.currentTarget.value)} />
                <SegmentedControl
                  value={stato}
                  onChange={(v) =>
                    vai(() => {
                      setStato(v as typeof stato);
                      setScelta(null);
                    })
                  }
                  data={[
                    { value: "attivo", label: "Attive" },
                    { value: "archiviato", label: "Archiviate" },
                  ]}
                />
                <NavLink
                  active={scelta === SENZA}
                  color="orange"
                  label={<Text fw={600}>Voci senza scheda</Text>}
                  rightSection={<Badge color="orange">{mancanti}</Badge>}
                  onClick={() => vai(() => setScelta(SENZA))}
                />
                {elenco.map((s) => (
                  <NavLink
                    key={s.id}
                    active={scelta === s.id}
                    label={<Text fw={600}>{s.titolo}</Text>}
                    description={s.voci.length ? `${quanteVoci(s.voci.length)} · ${pagine(s.pagine)}` : `Da collegare · ${pagine(s.pagine)}`}
                    onClick={() => s.id !== scelta && vai(() => setScelta(s.id))}
                  />
                ))}
                {!elenco.length && (
                  <Text c="dimmed" size="sm">
                    Nessuna scheda.
                  </Text>
                )}
              </Stack>
            </Paper>
          </Grid.Col>
          <Grid.Col span={{ base: 12, md: 8, xl: 9 }} order={{ base: scelta ? 1 : 2, md: 2 }}>
            {scelta === SENZA ? (
              <SenzaScheda voci={voci} aggiorna={aggiorna} />
            ) : scheda ? (
              <Dettaglio key={scheda.id} scheda={scheda} voci={voci} aggiorna={aggiorna} setDaSalvare={setDaSalvare} chiudi={() => setScelta(null)} />
            ) : (
              <Text c="dimmed" p="sm">
                Carica un PDF, oppure scegli una scheda dall'elenco.
              </Text>
            )}
          </Grid.Col>
        </Grid>
      </Scorre>
      <Modal opened={prossima !== null} onClose={() => setProssima(null)} title="Modifiche non salvate">
        <Text mb="md">Se continui, perdi le modifiche fatte a questa scheda.</Text>
        <Group justify="flex-end">
          <Button variant="default" onClick={() => setProssima(null)}>
            Resta qui
          </Button>
          <Button
            color="red"
            onClick={() => {
              setDaSalvare(false);
              prossima?.();
              setProssima(null);
            }}
          >
            Continua senza salvare
          </Button>
        </Group>
      </Modal>
    </Pagina>
  );
}

function Dettaglio({ scheda, voci, aggiorna, setDaSalvare, chiudi }: {
  scheda: SchedaTecnica;
  voci: VoceSchedabile[];
  aggiorna: () => Promise<void>;
  setDaSalvare: (v: boolean) => void;
  chiudi: () => void;
}) {
  const [titolo, setTitolo] = useState(scheda.titolo);
  const [scelte, setScelte] = useState(() => new Set(scheda.voci.map(chiave)));
  const [testo, setTesto] = useState("");
  const [conferma, setConferma] = useState(false);
  const archiviata = scheda.stato === "archiviato";

  const mostrate = testo.trim() ? voci.filter((v) => contiene(testo, v.nome, v.codice, v.gruppo_nome)) : voci.filter((v) => scelte.has(chiave(v)));
  const spostate = voci.filter((v) => scelte.has(chiave(v)) && v.scheda_id && v.scheda_id !== scheda.id);
  const segna = (chiavi: string[], si: boolean) => {
    const nuove = new Set(scelte);
    chiavi.forEach((k) => (si ? nuove.add(k) : nuove.delete(k)));
    setScelte(nuove);
    setDaSalvare(true);
  };

  const salva = useMutation({
    mutationFn: () => modificaScheda(scheda.id, { titolo, voci: voci.filter((v) => scelte.has(chiave(v))).map(({ gruppo, codice }) => ({ gruppo, codice })) }),
    onSuccess: async () => {
      setConferma(false);
      setDaSalvare(false);
      await aggiorna();
      avvisaOk("Scheda salvata");
    },
    onError: avvisaErrore,
  });
  const sostituisci = useMutation({
    mutationFn: (f: File) => sostituisciPdf(scheda.id, f),
    onSuccess: async () => {
      await aggiorna();
      avvisaOk("PDF sostituito: vale dal prossimo preventivo");
    },
    onError: avvisaErrore,
  });
  const cambiaStato = useMutation({
    mutationFn: () => (archiviata ? ripristinaScheda(scheda.id) : archiviaScheda(scheda.id)),
    onSuccess: async () => {
      setDaSalvare(false);
      chiudi();
      await aggiorna();
      avvisaOk(archiviata ? "Scheda ripristinata" : "Scheda archiviata: non si stampa più");
    },
    onError: avvisaErrore,
  });

  const tutte = mostrate.length > 0 && mostrate.every((v) => scelte.has(chiave(v)));

  return (
    <Paper withBorder p="sm">
      <Stack gap="sm">
        <Group align="flex-end">
          <TextInput
            label="Titolo"
            value={titolo}
            readOnly={archiviata}
            onChange={(e) => {
              setTitolo(e.currentTarget.value);
              setDaSalvare(true);
            }}
            flex={1}
            miw={200}
          />
          <Button variant="default" onClick={() => apriDocumento(scheda.documento_id).catch(avvisaErrore)}>
            Apri PDF
          </Button>
          {!archiviata && (
            <FileButton accept="application/pdf" onChange={(f) => f && sostituisci.mutate(f)}>
              {(p) => (
                <Button variant="default" {...p} loading={sostituisci.isPending}>
                  Sostituisci PDF
                </Button>
              )}
            </FileButton>
          )}
          <Button variant="default" onClick={() => cambiaStato.mutate()} loading={cambiaStato.isPending}>
            {archiviata ? "Ripristina" : "Archivia"}
          </Button>
          {!archiviata && (
            <Button onClick={() => (spostate.length ? setConferma(true) : salva.mutate())} loading={salva.isPending} disabled={!titolo.trim()}>
              Salva
            </Button>
          )}
        </Group>
        <Group gap="xs">
          <Text size="sm" c="dimmed">
            {scheda.nome_file} · {pagine(scheda.pagine)} · {dimensione(scheda.dimensione)} · {formattaData(scheda.caricata_il)}
          </Text>
          {scheda.pagine > PAGINE_CONSIGLIATE && <Badge color="orange">Più di {PAGINE_CONSIGLIATE} pagine: allunga il preventivo</Badge>}
          {scheda.precedenti.map((d) => (
            <Anchor key={d.id} size="sm" onClick={() => apriDocumento(d.id).catch(avvisaErrore)}>
              PDF del {formattaData(d.creato_il)}
            </Anchor>
          ))}
        </Group>
        {!archiviata && (
          <>
            <Group align="flex-end">
              <TextInput
                label={`Vale per ${quanteVoci(scelte.size)}`}
                placeholder="Cerca le voci da collegare, per esempio C77K"
                value={testo}
                onChange={(e) => setTesto(e.currentTarget.value)}
                flex={1}
              />
              {mostrate.length > 0 && testo.trim() && (
                <Button variant="light" onClick={() => segna(mostrate.map(chiave), !tutte)}>
                  {tutte ? "Togli tutte" : `Scegli tutte (${mostrate.length})`}
                </Button>
              )}
            </Group>
            <Table highlightOnHover>
              <Table.Tbody>
                {mostrate.map((v) => (
                  <Table.Tr key={chiave(v)}>
                    <Table.Td>
                      <Checkbox label={v.nome} checked={scelte.has(chiave(v))} onChange={(e) => segna([chiave(v)], e.currentTarget.checked)} />
                    </Table.Td>
                    <Table.Td w={200}>{v.gruppo_nome}</Table.Td>
                    <Table.Td w={220}>
                      {v.scheda_id && v.scheda_id !== scheda.id && (
                        <Badge variant="light" color="gray">
                          Ora in: {v.scheda_titolo}
                        </Badge>
                      )}
                    </Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
            {!mostrate.length && (
              <Text c="dimmed" size="sm">
                {testo.trim() ? "Nessuna voce trovata." : "Nessuna voce collegata: finché è così la scheda non si stampa."}
              </Text>
            )}
          </>
        )}
      </Stack>
      <Modal opened={conferma} onClose={() => setConferma(false)} title="Sposto queste voci?">
        <Text mb="xs">Hanno già un'altra scheda. Salvando, useranno solo “{titolo}”.</Text>
        {spostate.map((v) => (
          <Text key={chiave(v)} size="sm">
            {v.nome} (ora in: {v.scheda_titolo})
          </Text>
        ))}
        <Group justify="flex-end" mt="md">
          <Button variant="default" onClick={() => setConferma(false)}>
            Annulla
          </Button>
          <Button onClick={() => salva.mutate()} loading={salva.isPending}>
            Sposta e salva
          </Button>
        </Group>
      </Modal>
    </Paper>
  );
}

/** Voci per cui il preventivo avvisa. "Non serve" spegne l'avviso. */
function SenzaScheda({ voci, aggiorna }: { voci: VoceSchedabile[]; aggiorna: () => Promise<void> }) {
  const [testo, setTesto] = useState("");
  const [vista, setVista] = useState("mancanti");
  const segna = useMutation({
    mutationFn: (v: VoceSchedabile) => segnaNonServe(v, !v.non_serve),
    onSuccess: aggiorna,
    onError: avvisaErrore,
  });
  const righe = voci.filter(
    (v) => (vista === "mancanti" ? v.avviso && !v.scheda_id && !v.non_serve : v.non_serve) && contiene(testo, v.nome, v.codice, v.gruppo_nome),
  );
  return (
    <Paper withBorder p="sm">
      <Group mb="xs">
        <TextInput aria-label="Cerca voce" placeholder="Cerca voce o gruppo" value={testo} onChange={(e) => setTesto(e.currentTarget.value)} flex={1} />
        <SegmentedControl
          value={vista}
          onChange={setVista}
          data={[
            { value: "mancanti", label: "Senza scheda" },
            { value: "non-serve", label: "Non serve" },
          ]}
        />
      </Group>
      <Table highlightOnHover>
        <Table.Tbody>
          {righe.map((v) => (
            <Table.Tr key={chiave(v)}>
              <Table.Td>{v.nome}</Table.Td>
              <Table.Td w={220}>{v.gruppo_nome}</Table.Td>
              <Table.Td w={120} ta="right">
                <Button size="compact-sm" variant="light" onClick={() => segna.mutate(v)} disabled={segna.isPending}>
                  {v.non_serve ? "Serve" : "Non serve"}
                </Button>
              </Table.Td>
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
      {!righe.length && (
        <Text c="dimmed" size="sm">
          Nessuna voce.
        </Text>
      )}
    </Paper>
  );
}
