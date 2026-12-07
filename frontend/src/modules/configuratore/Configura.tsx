// Configurazioni dei prodotti (spec 03, §4.1, §4.4): elenco e schermata "Configura".
import { useEffect, useMemo, useState } from "react";
import {
  Alert,
  Badge,
  Button,
  Card,
  Checkbox,
  Grid,
  Group,
  Loader,
  Modal,
  NumberInput,
  Select,
  Stack,
  Table,
  Text,
  TextInput,
  Textarea,
  Title,
} from "@mantine/core";
import { useDebouncedValue } from "@mantine/hooks";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useParams } from "react-router-dom";
import { formattaDataOra, formattaEuro } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import {
  ESITI,
  GRAVITA,
  STATI,
  anteprima,
  creaConfigurazione,
  elencoCategorie,
  elencoConfigurazioni,
  elencoProdotti,
  leggiConfigurazione,
  leggiProdotto,
  modificaConfigurazione,
  numero,
  nuovaVersione,
  validaFuoriStandard,
  type Configurazione,
  type DatiConfigurazione,
  type Problema,
  type ProdottoDettaglio,
  type StatoConfigurazione,
} from "./api";

const PER_PAGINA = 50;

const euro = (v: string | null | undefined) => {
  const n = numero(v);
  return n === null ? "—" : formattaEuro(n);
};
const mm = (n: number) => new Intl.NumberFormat("it-IT").format(n);

/** Elenco delle configurazioni salvate. */
export function Configurazioni() {
  const naviga = useNavigate();
  const [testo, setTesto] = useState("");
  const [cerca] = useDebouncedValue(testo, 300);
  const [stato, setStato] = useState<string | null>(null);
  const [pagina, setPagina] = useState(0);

  const filtri = { testo: cerca.trim() || undefined, stato: stato as StatoConfigurazione | null, limite: PER_PAGINA, salta: pagina * PER_PAGINA };
  const { data: elenco = [], isFetching } = useQuery({
    queryKey: ["configuratore", "configurazioni", filtri],
    queryFn: () => elencoConfigurazioni(filtri),
    placeholderData: keepPreviousData,
  });

  return (
    <>
      <Group justify="space-between" mb="md">
        <Title order={2}>Configuratore</Title>
        <Group gap="xs">
          <Button variant="default" component={Link} to="/configuratore/catalogo">
            Catalogo e listini
          </Button>
          <Button component={Link} to="/configuratore/nuova">
            Nuova configurazione
          </Button>
        </Group>
      </Group>

      <Group mb="md" align="flex-end">
        <TextInput
          label="Cerca"
          placeholder="Codice o descrizione"
          value={testo}
          onChange={(e) => {
            setTesto(e.currentTarget.value);
            setPagina(0);
          }}
          w={320}
        />
        <Select
          label="Stato"
          clearable
          placeholder="Tutti"
          data={Object.entries(STATI).map(([value, s]) => ({ value, label: s.nome }))}
          value={stato}
          onChange={(v) => {
            setStato(v);
            setPagina(0);
          }}
          w={180}
        />
        {isFetching && <Loader size="sm" />}
      </Group>

      <Table.ScrollContainer minWidth={900}>
        <Table highlightOnHover>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Codice</Table.Th>
              <Table.Th>Prodotto</Table.Th>
              <Table.Th>Misure (mm)</Table.Th>
              <Table.Th ta="right">Q.tà</Table.Th>
              <Table.Th ta="right">Totale listino</Table.Th>
              <Table.Th>Controllo</Table.Th>
              <Table.Th>Stato</Table.Th>
              <Table.Th>Modificata</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {elenco.map((c) => (
              <Table.Tr key={c.id} style={{ cursor: "pointer" }} onClick={() => naviga(`/configuratore/configurazioni/${c.id}`)}>
                <Table.Td>
                  {c.codice} <Text span c="dimmed">v{c.versione}</Text>
                </Table.Td>
                <Table.Td>{c.prodotto_nome}</Table.Td>
                <Table.Td>
                  {mm(c.larghezza_mm)} × {mm(c.altezza_mm)}
                </Table.Td>
                <Table.Td ta="right">{numero(c.quantita)}</Table.Td>
                <Table.Td ta="right">{euro(c.prezzo_totale_listino)}</Table.Td>
                <Table.Td>
                  <Badge color={ESITI[c.esito_tecnico].colore} variant="light">
                    {ESITI[c.esito_tecnico].nome}
                  </Badge>
                </Table.Td>
                <Table.Td>
                  <Badge color={STATI[c.stato].colore} variant="outline">
                    {STATI[c.stato].nome}
                  </Badge>
                </Table.Td>
                <Table.Td>{formattaDataOra(c.modificato_il)}</Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </Table.ScrollContainer>
      {elenco.length === 0 && !isFetching && (
        <Text c="dimmed" ta="center" mt="lg">
          Nessuna configurazione. Crea la prima con "Nuova configurazione".
        </Text>
      )}
      <Group justify="center" mt="md">
        <Button variant="default" disabled={pagina === 0} onClick={() => setPagina(pagina - 1)}>
          Precedenti
        </Button>
        <Button variant="default" disabled={elenco.length < PER_PAGINA} onClick={() => setPagina(pagina + 1)}>
          Successive
        </Button>
      </Group>
    </>
  );
}

// Scelte della schermata: codice opzione -> valori scelti (codici) o testo libero.
type Scelte = Record<string, string[]>;
type Testi = Record<string, string>;

function sceltePredefinite(p: ProdottoDettaglio): Scelte {
  const scelte: Scelte = {};
  for (const o of p.opzioni) {
    const pred = o.valori.find((v) => v.id === o.predefinito_id);
    scelte[o.codice] = pred ? [pred.codice] : [];
  }
  return scelte;
}

function scelteDaConfigurazione(p: ProdottoDettaglio, c: Configurazione): { scelte: Scelte; testi: Testi } {
  const scelte: Scelte = {};
  const testi: Testi = {};
  for (const o of p.opzioni) scelte[o.codice] = [];
  for (const r of c.opzioni) {
    const o = p.opzioni.find((x) => x.id === r.opzione_id);
    if (!o) continue;
    const v = o.valori.find((x) => x.id === r.valore_id);
    if (v) scelte[o.codice] = [...scelte[o.codice], v.codice];
    else testi[o.codice] = r.valore;
  }
  return { scelte, testi };
}

function ElencoProblemi({ problemi }: { problemi: Problema[] }) {
  if (problemi.length === 0) return null;
  return (
    <Stack gap="xs">
      {problemi.map((p, i) => (
        <Alert key={i} color={GRAVITA[p.gravita]?.colore ?? "gray"} title={GRAVITA[p.gravita]?.nome ?? p.gravita} p="xs">
          {p.messaggio}
        </Alert>
      ))}
    </Stack>
  );
}

function Valida({ configurazione, onFatto }: { configurazione: Configurazione; onFatto: () => void }) {
  const [aperta, setAperta] = useState(false);
  const [nota, setNota] = useState("");
  const valida = useMutation({
    mutationFn: () => validaFuoriStandard(configurazione.id, nota.trim()),
    onSuccess: () => {
      avvisaOk("Configurazione validata");
      setAperta(false);
      onFatto();
    },
    onError: avvisaErrore,
  });
  return (
    <>
      <Button color="teal" onClick={() => setAperta(true)}>
        Valida
      </Button>
      <Modal opened={aperta} onClose={() => setAperta(false)} title="Valida il fuori standard">
        <Stack>
          <Text size="sm">La configurazione potrà essere usata in un preventivo. Scrivi perché è stata accettata.</Text>
          <Textarea label="Nota" required autosize minRows={3} value={nota} onChange={(e) => setNota(e.currentTarget.value)} />
          <Group justify="flex-end">
            <Button variant="default" onClick={() => setAperta(false)}>
              Annulla
            </Button>
            <Button color="teal" disabled={!nota.trim()} loading={valida.isPending} onClick={() => valida.mutate()}>
              Valida
            </Button>
          </Group>
        </Stack>
      </Modal>
    </>
  );
}

/** Schermata "Configura": nuova configurazione o configurazione salvata (/configuratore/configurazioni/:id). */
export function Configura() {
  const { id } = useParams();
  const naviga = useNavigate();
  const qc = useQueryClient();

  const { data: salvata, error: erroreSalvata } = useQuery({
    queryKey: ["configuratore", "configurazione", id],
    queryFn: () => leggiConfigurazione(id!),
    enabled: !!id,
  });
  const { data: prodotti = [] } = useQuery({ queryKey: ["configuratore", "prodotti"], queryFn: elencoProdotti });
  const { data: categorie = [] } = useQuery({ queryKey: ["configuratore", "categorie"], queryFn: elencoCategorie });

  const [prodottoId, setProdottoId] = useState<string | null>(null);
  const [quantita, setQuantita] = useState<number | string>(1);
  const [larghezza, setLarghezza] = useState<number | string>(1200);
  const [altezza, setAltezza] = useState<number | string>(1400);
  const [scelte, setScelte] = useState<Scelte>({});
  const [testi, setTesti] = useState<Testi>({});
  const [pronto, setPronto] = useState(false);

  // Con un solo prodotto in catalogo lo si sceglie subito.
  const idProdotto = salvata?.prodotto_id ?? prodottoId ?? (!id && prodotti.length === 1 ? prodotti[0].id : null);
  const { data: prodotto } = useQuery({
    queryKey: ["configuratore", "prodotto", idProdotto],
    queryFn: () => leggiProdotto(idProdotto!),
    enabled: !!idProdotto,
  });

  // Riempie la schermata: con i valori predefiniti per una nuova, con quelli salvati per una esistente.
  useEffect(() => {
    if (!prodotto) return;
    if (salvata) {
      const s = scelteDaConfigurazione(prodotto, salvata);
      setScelte(s.scelte);
      setTesti(s.testi);
      setQuantita(numero(salvata.quantita) ?? 1);
      setLarghezza(salvata.larghezza_mm);
      setAltezza(salvata.altezza_mm);
    } else {
      setScelte(sceltePredefinite(prodotto));
      setTesti({});
    }
    setPronto(true);
  }, [prodotto, salvata]);

  const modificabile = !salvata || salvata.stato === "bozza";

  const dati: DatiConfigurazione | null = useMemo(() => {
    if (!prodotto || !pronto || !Number(larghezza) || !Number(altezza) || !Number(quantita)) return null;
    return {
      prodotto_id: prodotto.id,
      quantita: Number(quantita),
      larghezza_mm: Number(larghezza),
      altezza_mm: Number(altezza),
      scelte: prodotto.opzioni.map((o) => ({ opzione: o.codice, valori: scelte[o.codice] ?? [], testo: testi[o.codice] || null })),
    };
  }, [prodotto, pronto, larghezza, altezza, quantita, scelte, testi]);
  const [datiStabili] = useDebouncedValue(dati, 300);

  // Il prezzo e i controlli si aggiornano a ogni scelta (spec 03, §4.1 punti 3 e 4).
  const { data: calcolo, isFetching: calcolando } = useQuery({
    queryKey: ["configuratore", "anteprima", datiStabili],
    queryFn: () => anteprima(datiStabili!),
    enabled: !!datiStabili && modificabile,
    placeholderData: keepPreviousData,
  });

  const aggiorna = () => qc.invalidateQueries({ queryKey: ["configuratore"] });

  const salva = useMutation({
    mutationFn: () => (salvata ? modificaConfigurazione(salvata.id, dati!) : creaConfigurazione(dati!)),
    onSuccess: (c) => {
      avvisaOk(`Configurazione ${c.codice} salvata`);
      aggiorna();
      if (!salvata) naviga(`/configuratore/configurazioni/${c.id}`, { replace: true });
    },
    onError: avvisaErrore,
  });

  const versione = useMutation({
    mutationFn: () => nuovaVersione(salvata!.id),
    onSuccess: (c) => {
      avvisaOk(`Creata la versione ${c.versione}`);
      aggiorna();
      naviga(`/configuratore/configurazioni/${c.id}`);
    },
    onError: avvisaErrore,
  });

  if (erroreSalvata) return <Alert color="red">{(erroreSalvata as Error).message}</Alert>;
  if (id && !salvata) return <Loader />;

  const nomeCategoria = (cid: string) => categorie.find((c) => c.id === cid)?.nome ?? "";
  const bloccante = calcolo?.validazione.bloccante ?? false;
  const prezzo = modificabile ? calcolo?.prezzo : null;

  return (
    <>
      <Group justify="space-between" mb="md">
        <Group gap="sm">
          <Title order={2}>{salvata ? `${salvata.codice} · versione ${salvata.versione}` : "Nuova configurazione"}</Title>
          {salvata && (
            <Badge color={STATI[salvata.stato].colore} variant="outline">
              {STATI[salvata.stato].nome}
            </Badge>
          )}
        </Group>
        <Group gap="xs">
          <Button variant="default" component={Link} to="/configuratore">
            Elenco
          </Button>
          {salvata && !modificabile && (
            <Button loading={versione.isPending} onClick={() => versione.mutate()}>
              Nuova versione
            </Button>
          )}
          {modificabile && (
            <Button disabled={!dati || bloccante || calcolando} loading={salva.isPending} onClick={() => salva.mutate()}>
              Salva
            </Button>
          )}
        </Group>
      </Group>

      {salvata && !modificabile && (
        <Alert color="blue" mb="md">
          Questa configurazione è già usata in un preventivo e non si modifica. Per cambiarla crea una nuova versione.
        </Alert>
      )}

      <Grid>
        <Grid.Col span={{ base: 12, md: 7 }}>
          <Stack>
            <Card withBorder>
              <Stack>
                <Select
                  label="Prodotto"
                  required
                  disabled={!!salvata}
                  placeholder="Scegli il prodotto"
                  data={prodotti.map((p) => ({ value: p.id, label: `${p.nome} (${nomeCategoria(p.categoria_id)})` }))}
                  value={idProdotto}
                  onChange={(v) => {
                    setPronto(false);
                    setProdottoId(v);
                  }}
                />
                {prodotto?.descrizione && (
                  <Text size="sm" c="dimmed">
                    {prodotto.descrizione}
                  </Text>
                )}
                <Group grow>
                  <NumberInput label="Larghezza (mm)" min={1} disabled={!modificabile} value={larghezza} onChange={setLarghezza} thousandSeparator="." decimalSeparator="," allowDecimal={false} />
                  <NumberInput label="Altezza (mm)" min={1} disabled={!modificabile} value={altezza} onChange={setAltezza} thousandSeparator="." decimalSeparator="," allowDecimal={false} />
                  <NumberInput label={`Quantità (${prodotto?.unita_misura ?? "pz"})`} min={1} disabled={!modificabile} value={quantita} onChange={setQuantita} decimalSeparator="," />
                </Group>
              </Stack>
            </Card>

            {prodotto && pronto && (
              <Card withBorder>
                <Stack>
                  {prodotto.opzioni.map((o) => {
                    if (o.tipo === "scelta_singola")
                      return (
                        <Select
                          key={o.id}
                          label={o.nome}
                          required={o.obbligatoria}
                          clearable={!o.obbligatoria}
                          disabled={!modificabile}
                          data={o.valori.map((v) => ({ value: v.codice, label: v.nome }))}
                          value={scelte[o.codice]?.[0] ?? null}
                          onChange={(v) => setScelte({ ...scelte, [o.codice]: v ? [v] : [] })}
                        />
                      );
                    if (o.tipo === "scelta_multipla")
                      return (
                        <Checkbox.Group
                          key={o.id}
                          label={o.nome}
                          value={scelte[o.codice] ?? []}
                          onChange={(v) => setScelte({ ...scelte, [o.codice]: v })}
                        >
                          <Group mt="xs">
                            {o.valori.map((v) => (
                              <Checkbox key={v.id} value={v.codice} label={v.nome} disabled={!modificabile} />
                            ))}
                          </Group>
                        </Checkbox.Group>
                      );
                    return (
                      <TextInput
                        key={o.id}
                        label={o.nome}
                        required={o.obbligatoria}
                        disabled={!modificabile}
                        inputMode={o.tipo === "numero" ? "decimal" : undefined}
                        value={testi[o.codice] ?? ""}
                        onChange={(e) => setTesti({ ...testi, [o.codice]: e.currentTarget.value })}
                      />
                    );
                  })}
                </Stack>
              </Card>
            )}
          </Stack>
        </Grid.Col>

        <Grid.Col span={{ base: 12, md: 5 }}>
          <Stack>
            <Card withBorder>
              <Stack gap="xs">
                <Group justify="space-between">
                  <Text fw={600}>Prezzo di listino</Text>
                  {calcolando && <Loader size="xs" />}
                </Group>
                {modificabile ? (
                  prezzo ? (
                    <>
                      <Text size="xl" fw={700}>
                        {euro(prezzo.prezzo_totale)}
                      </Text>
                      <Text size="sm" c="dimmed">
                        {euro(prezzo.prezzo_unitario)} a {prodotto?.unita_misura ?? "pz"} · listino {prezzo.listino_codice ?? "—"} · superficie fatturata{" "}
                        {Number(prezzo.superficie_fatturata_mq).toLocaleString("it-IT")} m²
                      </Text>
                      {prezzo.avviso && <Alert color="yellow">{prezzo.avviso}</Alert>}
                      <Table fz="sm">
                        <Table.Tbody>
                          {prezzo.voci.map((v, i) => (
                            <Table.Tr key={i}>
                              <Table.Td>
                                {v.descrizione}
                                <Text size="xs" c="dimmed">
                                  {v.calcolo}
                                </Text>
                              </Table.Td>
                              <Table.Td ta="right">{euro(v.importo)}</Table.Td>
                            </Table.Tr>
                          ))}
                        </Table.Tbody>
                      </Table>
                    </>
                  ) : (
                    <Text c="dimmed" size="sm">
                      Scegli il prodotto e le misure per vedere il prezzo.
                    </Text>
                  )
                ) : (
                  salvata && (
                    <>
                      <Text size="xl" fw={700}>
                        {euro(salvata.prezzo_totale_listino)}
                      </Text>
                      <Text size="sm" c="dimmed">
                        {euro(salvata.prezzo_unitario_listino)} a {salvata.unita_misura}
                      </Text>
                    </>
                  )
                )}
                {salvata?.prezzo_consigliato && (
                  <Text size="sm">
                    Prezzo consigliato dall'agente tecnico: <b>{euro(salvata.prezzo_consigliato)}</b> (solo un suggerimento, al preventivo passa il listino)
                  </Text>
                )}
              </Stack>
            </Card>

            {modificabile && calcolo && (
              <Card withBorder>
                <Stack gap="xs">
                  <Text fw={600}>Controllo delle regole</Text>
                  {calcolo.validazione.problemi.length === 0 ? (
                    <Text size="sm" c="green">
                      Nessun problema trovato.
                    </Text>
                  ) : (
                    <ElencoProblemi problemi={calcolo.validazione.problemi} />
                  )}
                  {bloccante && (
                    <Text size="sm" c="red">
                      Correggi le scelte segnate "Non ammesso" per poter salvare.
                    </Text>
                  )}
                </Stack>
              </Card>
            )}

            {salvata && (
              <Card withBorder>
                <Stack gap="xs">
                  <Group justify="space-between">
                    <Text fw={600}>Esito del controllo salvato</Text>
                    <Badge color={ESITI[salvata.esito_tecnico].colore} variant="light">
                      {ESITI[salvata.esito_tecnico].nome}
                    </Badge>
                  </Group>
                  <ElencoProblemi problemi={salvata.alert} />
                  {salvata.esito_tecnico === "fuori_standard" && modificabile && (
                    <Group justify="space-between">
                      <Text size="sm">Serve la validazione dell'ufficio per usarla in un preventivo.</Text>
                      <Valida configurazione={salvata} onFatto={aggiorna} />
                    </Group>
                  )}
                  {salvata.nota_validazione && (
                    <Text size="sm">
                      Validata il {salvata.validata_il ? formattaDataOra(salvata.validata_il) : ""}: {salvata.nota_validazione}
                    </Text>
                  )}
                  <Text size="xs" c="dimmed">
                    {salvata.descrizione}
                  </Text>
                </Stack>
              </Card>
            )}
          </Stack>
        </Grid.Col>
      </Grid>
    </>
  );
}
