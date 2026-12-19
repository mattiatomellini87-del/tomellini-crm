// Preventivo da allegati (spec 04 §4.8, 17/12/2026): l'IA legge gli allegati e propone le posizioni, i prezzi li
// calcola il listino del Configuratore. Sotto l'80% di sicurezza l'IA fa domande; l'ufficio risponde, corregge e
// inserisce le righe nel preventivo. Solo Amministratore e Ufficio.
import { useMemo, useState } from "react";
import {
  ActionIcon,
  Alert,
  Badge,
  Button,
  FileInput,
  Group,
  Loader,
  Modal,
  NumberInput,
  ScrollArea,
  Select,
  Stack,
  Table,
  Text,
  TextInput,
  Textarea,
} from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { formattaEuro } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import {
  ESTENSIONI_ALLEGATI,
  SICUREZZA_MINIMA,
  articoliPerAllegati,
  caricaAllegato,
  inserisciDaAllegati,
  leggiDisegnoAllegato,
  prezzaPosizione,
  propostaDaAllegati,
  type AllegatoCaricato,
  type PosizioneProposta,
} from "./api";

const formattaDollari = (valore: number) =>
  `${valore.toLocaleString("it-IT", { minimumFractionDigits: 2, maximumFractionDigits: valore < 0.1 ? 3 : 2 })} $`;

/** Disegno ritagliato dall'allegato, a tutta larghezza (Riepilogo). */
export function ImmagineAllegato({ documentoId }: { documentoId: string }) {
  const { data } = useQuery({
    queryKey: ["preventivi", "disegno-allegato", documentoId],
    queryFn: () => leggiDisegnoAllegato(documentoId),
    staleTime: Infinity,
  });
  if (!data) return null;
  return <img src={data.immagine} alt="Disegno dall'allegato" style={{ width: "100%", maxHeight: 220, objectFit: "contain" }} />;
}

/** Miniatura del disegno ritagliato dall'allegato (Righe dettagliate); si apre in grande con un clic. */
export function MiniaturaAllegato({ documentoId, titolo }: { documentoId: string; titolo: string }) {
  const [aperta, setAperta] = useState(false);
  const { data } = useQuery({
    queryKey: ["preventivi", "disegno-allegato", documentoId],
    queryFn: () => leggiDisegnoAllegato(documentoId),
    staleTime: Infinity,
  });
  if (!data) return <div style={{ width: 72, height: 72 }} />;
  return (
    <>
      <img
        src={data.immagine}
        alt={`Disegno ${titolo}`}
        title="Disegno preso dall'allegato"
        style={{ width: 72, height: 72, objectFit: "contain", cursor: "zoom-in", flexShrink: 0 }}
        onClick={() => setAperta(true)}
      />
      <Modal opened={aperta} onClose={() => setAperta(false)} title={`${titolo} (dall'allegato)`} size="lg">
        <img src={data.immagine} alt={titolo} style={{ width: "100%", maxHeight: "70vh", objectFit: "contain" }} />
      </Modal>
    </>
  );
}

const euro = (v: string | number | null) => (v === null || v === "" ? "—" : formattaEuro(Number(v)));

function Sicurezza({ valore }: { valore: number }) {
  const colore = valore >= SICUREZZA_MINIMA ? "green" : valore >= 50 ? "orange" : "red";
  return (
    <Badge color={colore} variant="light">
      {valore}%
    </Badge>
  );
}

type Fase = "carica" | "proposta";

export function DaAllegati({ versioneId, chiudi }: { versioneId: string; chiudi: () => void }) {
  const qc = useQueryClient();
  const [fase, setFase] = useState<Fase>("carica");
  const [file, setFile] = useState<File[]>([]);
  const [note, setNote] = useState("");
  const [caricati, setCaricati] = useState<AllegatoCaricato[]>([]);
  const [posizioni, setPosizioni] = useState<PosizioneProposta[]>([]);
  const [domandeGenerali, setDomandeGenerali] = useState<string[]>([]);
  const [noteIa, setNoteIa] = useState<string | null>(null);
  const [risposte, setRisposte] = useState<Record<string, string>>({});
  const [costoUltima, setCostoUltima] = useState<number | null>(null);
  const [costoTotale, setCostoTotale] = useState(0);

  const articoli = useQuery({ queryKey: ["preventivi", "articoli-allegati"], queryFn: articoliPerAllegati, staleTime: 5 * 60_000 });
  const sceltaArticoli = useMemo(
    () =>
      (articoli.data ?? []).map((a) => ({
        value: a.id,
        label: `${a.nome} (${a.codice}${a.unita_misura ? `, ${a.unita_misura}` : ""})`,
      })),
    [articoli.data],
  );

  const tutteLeDomande = [...domandeGenerali, ...posizioni.flatMap((p) => p.domande)];
  const leggi = useMutation({
    mutationFn: async (conRisposte: boolean) => {
      let documenti = caricati;
      if (!documenti.length) {
        const nuovi: AllegatoCaricato[] = [];
        for (const f of file) nuovi.push(await caricaAllegato(versioneId, f));
        documenti = nuovi;
        setCaricati(nuovi);
      }
      const elenco = conRisposte
        ? Object.entries(risposte)
            .filter(([d, r]) => r.trim() && tutteLeDomande.includes(d))
            .map(([domanda, risposta]) => ({ domanda, risposta: risposta.trim() }))
        : [];
      return propostaDaAllegati(versioneId, { documenti: documenti.map((d) => d.documento_id), risposte: elenco, note: note.trim() || null });
    },
    onSuccess: (proposta) => {
      setPosizioni(proposta.posizioni);
      setDomandeGenerali(proposta.domande);
      setNoteIa(proposta.note);
      const costo = proposta.costo_ia === null ? null : Number(proposta.costo_ia);
      setCostoUltima(costo);
      if (costo !== null) setCostoTotale((t) => t + costo);
      setFase("proposta");
    },
    onError: avvisaErrore,
  });

  const prezza = useMutation({
    mutationFn: async ({ i, p }: { i: number; p: PosizioneProposta }) => ({ i, p: await prezzaPosizione(p) }),
    onSuccess: ({ i, p }) => setPosizioni((x) => x.map((v, j) => (j === i ? p : v))),
    onError: avvisaErrore,
  });
  const cambia = (i: number, modifiche: Partial<PosizioneProposta>, ricalcola = true) => {
    const nuova = { ...posizioni[i], ...modifiche };
    setPosizioni((x) => x.map((v, j) => (j === i ? nuova : v)));
    if (ricalcola) prezza.mutate({ i, p: nuova });
  };

  const inserisci = useMutation({
    mutationFn: () => inserisciDaAllegati(versioneId, { documenti: caricati.map((d) => d.documento_id), posizioni }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["preventivi"] });
      avvisaOk(`${posizioni.length} posizioni inserite nel preventivo`);
      chiudi();
    },
    onError: avvisaErrore,
  });

  const conProblemi = posizioni.filter((p) => p.problemi.length).length;
  const totale = posizioni.reduce((s, p) => s + Number(p.prezzo_totale ?? 0), 0);
  const campoRisposta = (domanda: string) => (
    <TextInput
      key={domanda}
      size="xs"
      label={domanda}
      placeholder="Risposta"
      value={risposte[domanda] ?? ""}
      onChange={(e) => {
        const valore = e.currentTarget.value;
        setRisposte((r) => ({ ...r, [domanda]: valore }));
      }}
    />
  );

  return (
    <Modal opened onClose={chiudi} title="Preventivo da allegati" size="95%">
      {fase === "carica" ? (
        <Stack>
          <Text size="sm">
            Carica la richiesta del cliente: PDF (anche scansionati), foto, Excel, CSV o testo. L'IA propone le posizioni con gli articoli del
            listino; i prezzi li calcola il listino. Dove non è sicura ti fa delle domande.
          </Text>
          <FileInput
            multiple
            clearable
            label="Allegati"
            placeholder="Scegli uno o più file"
            accept={ESTENSIONI_ALLEGATI}
            value={file}
            onChange={setFile}
          />
          <Textarea
            label="Indicazioni per l'IA (facoltative)"
            placeholder="Es. tutte le finestre in alluminio bianco, posa compresa"
            autosize
            minRows={2}
            value={note}
            onChange={(e) => setNote(e.currentTarget.value)}
          />
          <Group justify="flex-end">
            <Button variant="default" onClick={chiudi}>
              Annulla
            </Button>
            <Button disabled={!file.length} loading={leggi.isPending} onClick={() => leggi.mutate(false)}>
              Leggi gli allegati
            </Button>
          </Group>
          {leggi.isPending && (
            <Group gap="xs">
              <Loader size="xs" />
              <Text size="sm" c="dimmed">
                L'IA sta leggendo gli allegati: può volerci qualche minuto.
              </Text>
            </Group>
          )}
        </Stack>
      ) : (
        <Stack>
          <Text size="xs" c="dimmed">
            Allegati: {caricati.map((c, i) => `${i + 1}. ${c.nome}`).join(" · ")}
          </Text>
          {noteIa && (
            <Alert color="gray" variant="light" p="xs">
              <Text size="sm">{noteIa}</Text>
            </Alert>
          )}
          {tutteLeDomande.length > 0 && (
            <Alert color="blue" variant="light" title="Domande dell'IA">
              <Stack gap="xs">
                {domandeGenerali.map(campoRisposta)}
                {posizioni.map((p, i) => p.domande.map((d) => <div key={`${i}-${d}`}>{campoRisposta(d)}</div>))}
                <Group>
                  <Button size="xs" loading={leggi.isPending} onClick={() => leggi.mutate(true)}>
                    Rispondi e rileggi
                  </Button>
                  <Text size="xs" c="dimmed">
                    L'IA rifà la proposta con le tue risposte: le correzioni fatte qui sotto si perdono.
                  </Text>
                </Group>
              </Stack>
            </Alert>
          )}
          <ScrollArea>
            <Table striped withTableBorder verticalSpacing={4} miw={1100}>
              <Table.Thead>
                <Table.Tr>
                  <Table.Th>Pos.</Table.Th>
                  <Table.Th>Letto nell'allegato</Table.Th>
                  <Table.Th w={260}>Articolo</Table.Th>
                  <Table.Th w={90}>L mm</Table.Th>
                  <Table.Th w={90}>H mm</Table.Th>
                  <Table.Th w={70}>Qtà</Table.Th>
                  <Table.Th w={120}>Locale</Table.Th>
                  <Table.Th>Varianti</Table.Th>
                  <Table.Th>Sicurezza</Table.Th>
                  <Table.Th ta="right">Prezzo</Table.Th>
                  <Table.Th ta="right">Totale</Table.Th>
                  <Table.Th />
                </Table.Tr>
              </Table.Thead>
              <Table.Tbody>
                {posizioni.length === 0 && (
                  <Table.Tr>
                    <Table.Td colSpan={12}>
                      <Text size="sm" c="dimmed">
                        Nessuna posizione proposta.
                      </Text>
                    </Table.Td>
                  </Table.Tr>
                )}
                {posizioni.map((p, i) => (
                  <Table.Tr key={i} style={p.sicurezza < SICUREZZA_MINIMA ? { background: "var(--mantine-color-yellow-light)" } : undefined}>
                    <Table.Td>{i + 1}</Table.Td>
                    <Table.Td>
                      <Text size="xs">{p.descrizione_allegato}</Text>
                      {p.disegno && (
                        <Text size="xs" c="dimmed">
                          Disegno: allegato {p.disegno.allegato}, pag. {p.disegno.pagina}
                        </Text>
                      )}
                      {p.problemi.map((x) => (
                        <Text key={x} size="xs" c="red">
                          {x}
                        </Text>
                      ))}
                      {p.avvisi.map((x) => (
                        <Text key={x} size="xs" c="orange">
                          {x}
                        </Text>
                      ))}
                    </Table.Td>
                    <Table.Td>
                      <Select
                        size="xs"
                        searchable
                        placeholder="Scegli l'articolo"
                        data={sceltaArticoli}
                        value={p.articolo_id}
                        onChange={(v) => cambia(i, { articolo_id: v, varianti: [] })}
                        limit={50}
                      />
                    </Table.Td>
                    <Table.Td>
                      <NumberInput
                        size="xs"
                        min={1}
                        hideControls
                        value={p.larghezza_mm ?? ""}
                        onChange={(v) => cambia(i, { larghezza_mm: v === "" ? null : Number(v) }, false)}
                        onBlur={() => prezza.mutate({ i, p: posizioni[i] })}
                      />
                    </Table.Td>
                    <Table.Td>
                      <NumberInput
                        size="xs"
                        min={1}
                        hideControls
                        value={p.altezza_mm ?? ""}
                        onChange={(v) => cambia(i, { altezza_mm: v === "" ? null : Number(v) }, false)}
                        onBlur={() => prezza.mutate({ i, p: posizioni[i] })}
                      />
                    </Table.Td>
                    <Table.Td>
                      <NumberInput
                        size="xs"
                        min={0.01}
                        hideControls
                        value={Number(p.quantita)}
                        onChange={(v) => cambia(i, { quantita: v === "" ? 1 : Number(v) }, false)}
                        onBlur={() => prezza.mutate({ i, p: posizioni[i] })}
                      />
                    </Table.Td>
                    <Table.Td>
                      <TextInput size="xs" value={p.locale ?? ""} onChange={(e) => cambia(i, { locale: e.currentTarget.value || null }, false)} />
                    </Table.Td>
                    <Table.Td>
                      <Group gap={4}>
                        {p.varianti.map((v) => (
                          <Badge
                            key={v.opzione}
                            variant="light"
                            color="gray"
                            rightSection={
                              <ActionIcon
                                size="xs"
                                variant="transparent"
                                aria-label="Togli variante"
                                onClick={() => cambia(i, { varianti: p.varianti.filter((x) => x.opzione !== v.opzione) })}
                              >
                                ×
                              </ActionIcon>
                            }
                          >
                            {v.valore_nome ?? v.testo}
                          </Badge>
                        ))}
                      </Group>
                    </Table.Td>
                    <Table.Td>
                      <Sicurezza valore={p.sicurezza} />
                    </Table.Td>
                    <Table.Td ta="right">{euro(p.prezzo_unitario)}</Table.Td>
                    <Table.Td ta="right">{euro(p.prezzo_totale)}</Table.Td>
                    <Table.Td>
                      <ActionIcon
                        variant="subtle"
                        color="red"
                        aria-label="Togli posizione"
                        onClick={() => setPosizioni((x) => x.filter((_, j) => j !== i))}
                      >
                        ✕
                      </ActionIcon>
                    </Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          </ScrollArea>
          <Group justify="space-between">
            <Text size="sm">
              Totale proposto (listino): <b>{formattaEuro(totale)}</b>
              {conProblemi > 0 && (
                <Text span c="red" size="sm">
                  {" "}
                  · {conProblemi} posizioni da sistemare
                </Text>
              )}
              {costoUltima !== null && (
                <Text span c="dimmed" size="xs">
                  {" "}
                  · Costo IA di questa lettura: {formattaDollari(costoUltima)}
                  {costoTotale > costoUltima + 1e-9 && ` (in tutto ${formattaDollari(costoTotale)})`}
                </Text>
              )}
            </Text>
            <Group>
              <Button variant="default" onClick={chiudi}>
                Annulla
              </Button>
              <Button disabled={!posizioni.length || conProblemi > 0 || prezza.isPending} loading={inserisci.isPending} onClick={() => inserisci.mutate()}>
                Inserisci nel preventivo
              </Button>
            </Group>
          </Group>
        </Stack>
      )}
    </Modal>
  );
}
