// Configurazioni dei prodotti (spec 03, §4.1, §4.4 e Allegato C): elenco e percorso guidato "Configura".
import { useEffect, useMemo, useState } from "react";
import {
  Accordion,
  Alert,
  Anchor,
  Badge,
  Button,
  Card,
  Checkbox,
  Chip,
  Divider,
  ColorSwatch,
  Grid,
  Group,
  Image,
  Loader,
  Menu,
  Modal,
  NumberInput,
  Radio,
  SegmentedControl,
  Select,
  SimpleGrid,
  Paper,
  Stack,
  Stepper,
  Switch,
  Table,
  Text,
  TextInput,
  Textarea,
  Title,
  UnstyledButton,
} from "@mantine/core";
import { useDebouncedValue } from "@mantine/hooks";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { useUtente } from "../../core/autenticazione";
import { formattaDataOra, formattaEuro } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import {
  APERTURE,
  ESITI,
  GRAVITA,
  PASSI,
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
  urlDisegno,
  validaFuoriStandard,
  type Anta,
  type AperturaAnta,
  type Configurazione,
  type DatiConfigurazione,
  type Lato,
  type Opzione,
  type Problema,
  type Prodotto,
  type ProdottoDettaglio,
  type StatoConfigurazione,
} from "./api";
import classi from "./Configura.module.css";

const PER_PAGINA = 50;

const euro = (v: string | null | undefined) => {
  const n = numero(v);
  return n === null ? "—" : formattaEuro(n);
};
const mm = (n: number) => new Intl.NumberFormat("it-IT").format(n);

/** Elenco delle configurazioni salvate. */
export function Configurazioni() {
  const naviga = useNavigate();
  // Catalogo e listini solo per l'Amministratore (Allegato H, 09/12/2026).
  const amministratore = useUtente().ruolo === "amministratore";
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
          {amministratore && (
            <Button variant="default" component={Link} to="/configuratore/catalogo">
              Catalogo e listini
            </Button>
          )}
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


// ---------- Percorso guidato (spec 03, Allegato C) ----------

// Scelte della schermata: codice opzione -> valori scelti (codici); testi liberi a parte.
type Scelte = Record<string, string[]>;
type Testi = Record<string, string>;

// Finitura bicolore: per ogni finitura X il prodotto può avere X_BICOLORE (Allegato C.3 e F.3).
const SUFFISSO_BICOLORE = "_BICOLORE";

/** "Serramenti in legno" → "Legno": il nome del materiale dalla sottocategoria. */
function nomeMateriale(categoria: string): string {
  const nome = categoria.replace(/^Serramenti (in )?/, "");
  return nome.charAt(0).toUpperCase() + nome.slice(1);
}
const monocolore = (codice: string) => (codice.endsWith(SUFFISSO_BICOLORE) ? codice.slice(0, -SUFFISSO_BICOLORE.length) : null);
// Opzioni che il percorso mostra con controlli propri.
const SPECIALI = new Set(["TIPOLOGIA", "APERTURA", "FINITURA", "COLORE_INTERNO", "COLORE_ESTERNO", "COLORE_ALTRO"]);
// Complementi della finestra (Allegato G), mostrati in un riquadro a parte nel passaggio 5.
const COMPLEMENTI = new Set(["ZANZARIERA", "TAPPARELLA", "CASSONETTO", "COLORE_CASSONETTO", "POSA_MONOBLOCCO", "SCURO", "ANTE_SCURO", "TIPO_SCURO"]);
const conTapparella = (s: Scelte) => !!s.TAPPARELLA?.[0] && s.TAPPARELLA[0] !== "NESSUNA";
const conScuro = (s: Scelte) => !!s.SCURO?.[0] && s.SCURO[0] !== "NESSUNO";
// Domande che compaiono in un riquadro rientrato sotto la loro domanda principale.
const SOTTO_DOMANDE: Record<string, string[]> = {
  TAPPARELLA: ["CASSONETTO", "COLORE_CASSONETTO", "POSA_MONOBLOCCO"],
  SCURO: ["ANTE_SCURO", "TIPO_SCURO"],
};

// Tipi di serramento (Allegato J): si sceglie il tipo, poi il profilo che lo fa.
const TIPI = [
  { value: "FINESTRA", label: "Finestra" },
  { value: "PORTAFINESTRA", label: "Porta-finestra" },
  { value: "PORTA", label: "Porta" },
  { value: "FISSO", label: "Fisso" },
];
const TIPI_BASE = ["FINESTRA", "PORTAFINESTRA", "FISSO"];
const tipiDi = (p: Prodotto) => (p.tipi?.length ? p.tipi : TIPI_BASE);

/** Tipo di una configurazione già salvata, dalle sue scelte. */
function tipoDa(p: Prodotto, s: Scelte): string {
  const tipi = tipiDi(p);
  if (tipi.length === 1) return tipi[0];
  if (s.TIPOLOGIA?.[0] === "FISSO") return "FISSO";
  if (s.USO?.[0] === "PORTAFINESTRA") return "PORTAFINESTRA";
  return "FINESTRA";
}

/** Le risposte che il tipo decide: uso, oppure fisso senza apertura. */
function conTipo(tipo: string | null, scelte: Scelte, ante: Anta[], p: ProdottoDettaglio): { scelte: Scelte; ante: Anta[] } {
  const ha = (codice: string) => p.opzioni.some((o) => o.codice === codice);
  const fisso = ante.length === 1 && ante[0].apertura === "fissa";
  if (tipo === "FISSO") {
    const nuove: Scelte = { ...scelte };
    if (ha("TIPOLOGIA")) nuove.TIPOLOGIA = ["FISSO"];
    if (ha("APERTURA")) nuove.APERTURA = ["NESSUNA"];
    return { scelte: nuove, ante: [{ larghezza_mm: null, apertura: "fissa", lato: null }] };
  }
  if (tipo === "FINESTRA" || tipo === "PORTAFINESTRA") {
    const nuove: Scelte = { ...scelte };
    if (ha("USO")) nuove.USO = [tipo];
    if (fisso) {
      nuove.TIPOLOGIA = ["ANTE_1"];
      nuove.APERTURA = ["BATTENTE"];
      return { scelte: nuove, ante: anteDaTipologia("ANTE_1", "BATTENTE") };
    }
    return { scelte: nuove, ante };
  }
  return { scelte, ante };
}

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

/** Ante iniziali di una configurazione salvata prima della revisione (senza ante): dalla tipologia. */
function anteDaTipologia(tipologia: string | undefined, apertura: string | undefined): Anta[] {
  if (tipologia === "FISSO") return [{ larghezza_mm: null, apertura: "fissa", lato: null }];
  if (tipologia === "VASISTAS") return [{ larghezza_mm: null, apertura: "ribalta", lato: null }];
  const n = Number(/^ANTE_(\d)$/.exec(tipologia ?? "")?.[1] ?? 1);
  const tipo: AperturaAnta = apertura === "ANTA_RIBALTA" ? "anta_ribalta" : "battente";
  return Array.from({ length: n }, (_, i) => ({
    larghezza_mm: null,
    apertura: i === 0 ? tipo : "battente",
    lato: (i < n / 2 ? "sinistra" : "destra") as Lato,
  }));
}

/** Nuovo numero di ante: si tengono le aperture già scelte, le larghezze tornano uguali. */
function cambiaNumeroAnte(ante: Anta[], n: number): Anta[] {
  return Array.from({ length: n }, (_, i) => {
    const vecchia = ante[i];
    if (vecchia) return { ...vecchia, larghezza_mm: null };
    return { larghezza_mm: null, apertura: "battente" as AperturaAnta, lato: (i < n / 2 ? "sinistra" : "destra") as Lato };
  });
}

function ElencoProblemi({ problemi, onVai }: { problemi: Problema[]; onVai?: (passo: number) => void }) {
  if (problemi.length === 0) return null;
  return (
    <Stack gap={6}>
      {problemi.map((p, i) => {
        const indice = p.passo ? PASSI.findIndex((x) => x.passo === p.passo) : -1;
        return (
          <Alert key={i} color={GRAVITA[p.gravita]?.colore ?? "gray"} p="xs" title={GRAVITA[p.gravita]?.nome ?? p.gravita}>
            <Text size="sm">{p.messaggio}</Text>
            {onVai && indice >= 0 && (
              <Button size="compact-xs" variant="subtle" mt={4} px={0} onClick={() => onVai(indice)}>
                Correggi in "{PASSI[indice].nome}"
              </Button>
            )}
          </Alert>
        );
      })}
    </Stack>
  );
}

// Geometria del disegno del backend (configuratore/disegno.py): telaio 70 mm, margine 4% del lato maggiore.
const TELAIO_MM = 70;
const SCELTE_ANTA: { etichetta: string; apertura: AperturaAnta; lato: Lato | null }[] = [
  { etichetta: "Fissa", apertura: "fissa", lato: null },
  { etichetta: "Battente, cerniere a sinistra", apertura: "battente", lato: "sinistra" },
  { etichetta: "Battente, cerniere a destra", apertura: "battente", lato: "destra" },
  { etichetta: "Ribalta (vasistas)", apertura: "ribalta", lato: null },
  { etichetta: "Anta-ribalta, cerniere a sinistra", apertura: "anta_ribalta", lato: "sinistra" },
  { etichetta: "Anta-ribalta, cerniere a destra", apertura: "anta_ribalta", lato: "destra" },
];

/** Disegno con le ante cliccabili: un clic su un'anta apre il menu per sceglierne l'apertura (Allegato C, C.2). */
function DisegnoCliccabile({
  svg,
  larghezza,
  altezza,
  ante,
  vista,
  altezzaMassima,
  disabilitato,
  onScegli,
}: {
  svg: string;
  larghezza: number;
  altezza: number;
  ante: Anta[];
  vista: "interno" | "esterno";
  altezzaMassima: number;
  disabilitato: boolean;
  onScegli: (indice: number, apertura: AperturaAnta, lato: Lato | null) => void;
}) {
  const margine = Math.max(larghezza, altezza) * 0.04;
  const larghezzaVista = larghezza + 2.5 * margine;
  const altezzaVista = altezza + 2.5 * margine;
  const larghezze = ante.map((a) => a.larghezza_mm ?? larghezza / ante.length);
  const totale = larghezze.reduce((x, y) => x + y, 0) || larghezza;
  const scala = (larghezza - 2 * TELAIO_MM) / totale;
  // Dall'esterno le ante sono specchiate: la prima a sinistra è l'ultima vista dall'interno.
  const ordine = vista === "interno" ? ante.map((_, i) => i) : ante.map((_, i) => ante.length - 1 - i);
  let x = TELAIO_MM;
  const zone = ordine.map((i) => {
    const w = larghezze[i] * scala;
    const zona = { indice: i, left: ((x + margine) / larghezzaVista) * 100, width: (w / larghezzaVista) * 100 };
    x += w;
    return zona;
  });
  const top = ((TELAIO_MM + margine) / altezzaVista) * 100;
  const height = ((altezza - 2 * TELAIO_MM) / altezzaVista) * 100;

  return (
    <div style={{ position: "relative", width: "100%", maxWidth: (altezzaMassima * larghezzaVista) / altezzaVista, margin: "0 auto" }}>
      <img src={urlDisegno(svg)} alt={`Disegno della finestra, vista ${vista}`} style={{ width: "100%", display: "block" }} />
      {!disabilitato &&
        zone.map((z) => (
          <Menu key={z.indice} withinPortal position="bottom" shadow="md">
            <Menu.Target>
              <UnstyledButton
                aria-label={`Anta ${z.indice + 1}: cambia l'apertura`}
                title={`Anta ${z.indice + 1}: clic per cambiare l'apertura`}
                className={classi.antaCliccabile}
                style={{ position: "absolute", left: `${z.left}%`, width: `${z.width}%`, top: `${top}%`, height: `${height}%`, borderRadius: 4 }}
              />
            </Menu.Target>
            <Menu.Dropdown>
              <Menu.Label>Anta {z.indice + 1} (vista dall'interno)</Menu.Label>
              {SCELTE_ANTA.map((x) => {
                const attuale = ante[z.indice];
                const scelta = attuale.apertura === x.apertura && (attuale.lato ?? null) === x.lato;
                return (
                  <Menu.Item key={x.etichetta} onClick={() => onScegli(z.indice, x.apertura, x.lato)} fw={scelta ? 700 : undefined}>
                    {x.etichetta}
                  </Menu.Item>
                );
              })}
            </Menu.Dropdown>
          </Menu>
        ))}
    </div>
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

/** Campioni di colore cliccabili. */
function Campioni({
  opzione,
  valore,
  onScegli,
  disabilitato,
}: {
  opzione: Opzione;
  valore: string | null;
  onScegli: (codice: string) => void;
  disabilitato: boolean;
}) {
  return (
    <SimpleGrid cols={{ base: 3, sm: 5 }} spacing="xs">
      {opzione.valori.map((v) => {
        const scelto = v.codice === valore;
        return (
          <UnstyledButton
            key={v.id}
            disabled={disabilitato}
            onClick={() => onScegli(v.codice)}
            p={6}
            style={{
              border: `2px solid ${scelto ? "var(--mantine-color-red-7)" : "var(--mantine-color-gray-3)"}`,
              borderRadius: 8,
            }}
            aria-pressed={scelto}
          >
            <Stack gap={4} align="center">
              <ColorSwatch color={v.colore_hex ?? "#ffffff"} size={36} radius="sm" withShadow>
                {!v.colore_hex && <Text size="lg">{v.codice === "COME_SERRAMENTO" ? "=" : "?"}</Text>}
              </ColorSwatch>
              <Text size="xs" ta="center" lh={1.2}>
                {v.nome}
              </Text>
              {v.maggiorazione && (
                <Text size="xs" c="red.7" fw={600}>
                  {v.maggiorazione}
                </Text>
              )}
            </Stack>
          </UnstyledButton>
        );
      })}
    </SimpleGrid>
  );
}

/** Maggiorazione della scelta accanto al nome, es. "+35 € a pezzo" (Mattia, 12/12/2026). */
function Maggiorazione({ testo }: { testo: string | null }) {
  if (!testo) return null;
  return (
    <Text span size="xs" c="red.7" fw={600} ml={6}>
      {testo}
    </Text>
  );
}

/** Una domanda del catalogo, con il controllo adatto al tipo. */
function Domanda({
  opzione,
  scelte,
  testi,
  setScelte,
  setTesti,
  disabilitato,
}: {
  opzione: Opzione;
  scelte: Scelte;
  testi: Testi;
  setScelte: (s: Scelte) => void;
  setTesti: (t: Testi) => void;
  disabilitato: boolean;
}) {
  const o = opzione;
  const titolo = (
    <Text fw={600} size="sm">
      {o.nome}
      {o.obbligatoria && (
        <Text span c="red">
          {" "}
          *
        </Text>
      )}
    </Text>
  );
  const aiuto = o.aiuto ? (
    <Text size="xs" c="dimmed">
      {o.aiuto}
    </Text>
  ) : null;

  if (o.tipo === "scelta_singola" && o.valori.some((v) => v.colore_hex))
    return (
      <Stack gap={6}>
        {titolo}
        {aiuto}
        <Campioni opzione={o} valore={scelte[o.codice]?.[0] ?? null} onScegli={(c) => setScelte({ ...scelte, [o.codice]: [c] })} disabilitato={disabilitato} />
      </Stack>
    );
  if (o.tipo === "scelta_singola")
    return (
      <Radio.Group value={scelte[o.codice]?.[0] ?? null} onChange={(v) => setScelte({ ...scelte, [o.codice]: v ? [v] : [] })} label={titolo} description={o.aiuto}>
        <SimpleGrid cols={{ base: 1, sm: 2 }} spacing="xs" mt="xs">
          {o.valori.map((v) => (
            <Radio.Card key={v.id} value={v.codice} p="sm" radius="md" disabled={disabilitato}>
              <Group wrap="nowrap" align="flex-start">
                <Radio.Indicator />
                <div>
                  <Text size="sm" fw={500}>
                    {v.nome}
                    <Maggiorazione testo={v.maggiorazione} />
                  </Text>
                  {v.descrizione && (
                    <Text size="xs" c="dimmed">
                      {v.descrizione}
                    </Text>
                  )}
                </div>
              </Group>
            </Radio.Card>
          ))}
        </SimpleGrid>
      </Radio.Group>
    );
  if (o.tipo === "scelta_multipla")
    return (
      <Checkbox.Group label={titolo} description={o.aiuto} value={scelte[o.codice] ?? []} onChange={(v) => setScelte({ ...scelte, [o.codice]: v })}>
        <SimpleGrid cols={{ base: 1, sm: 2 }} spacing="xs" mt="xs">
          {o.valori.map((v) => (
            <Checkbox.Card key={v.id} value={v.codice} p="sm" radius="md" disabled={disabilitato}>
              <Group wrap="nowrap" align="flex-start">
                <Checkbox.Indicator />
                <div>
                  <Text size="sm" fw={500}>
                    {v.nome}
                    <Maggiorazione testo={v.maggiorazione} />
                  </Text>
                  {v.descrizione && (
                    <Text size="xs" c="dimmed">
                      {v.descrizione}
                    </Text>
                  )}
                </div>
              </Group>
            </Checkbox.Card>
          ))}
        </SimpleGrid>
      </Checkbox.Group>
    );
  return (
    <TextInput
      label={titolo}
      description={o.aiuto}
      disabled={disabilitato}
      inputMode={o.tipo === "numero" ? "decimal" : undefined}
      value={testi[o.codice] ?? ""}
      onChange={(e) => setTesti({ ...testi, [o.codice]: e.currentTarget.value })}
    />
  );
}

/** Indirizzo di ritorno al preventivo (specifica 03, C.2): accettato solo dentro il modulo Preventivi. */
function ritornoValido(valore: string | null): string | null {
  return valore && valore.startsWith("/preventivi/") && !valore.startsWith("//") ? valore : null;
}

/** Indirizzo del preventivo con la configurazione da aggiungere. */
function urlRitorno(ritorno: string, cfgId: string): string {
  return `${ritorno}${ritorno.includes("?") ? "&" : "?"}configurazione=${encodeURIComponent(cfgId)}`;
}

/** Schermata "Configura": percorso a 6 passaggi con disegno e prezzo sempre visibili. */
export function Configura() {
  const amministratore = useUtente().ruolo === "amministratore";
  const { id } = useParams();
  const naviga = useNavigate();
  const [parametri] = useSearchParams();
  const ritorno = ritornoValido(parametri.get("ritorno"));
  const coda = ritorno ? `?ritorno=${encodeURIComponent(ritorno)}` : "";
  const qc = useQueryClient();

  const { data: salvata, error: erroreSalvata } = useQuery({
    queryKey: ["configuratore", "configurazione", id],
    queryFn: () => leggiConfigurazione(id!),
    enabled: !!id,
  });
  const { data: prodotti = [] } = useQuery({ queryKey: ["configuratore", "prodotti"], queryFn: elencoProdotti });
  const { data: categorie = [] } = useQuery({ queryKey: ["configuratore", "categorie"], queryFn: elencoCategorie });

  const [prodottoId, setProdottoId] = useState<string | null>(null);
  const [tipo, setTipo] = useState<string | null>(null);
  const [materiale, setMateriale] = useState<string | null>(null);
  const [quantita, setQuantita] = useState<number | string>(1);
  const [larghezza, setLarghezza] = useState<number | string>(1200);
  const [altezza, setAltezza] = useState<number | string>(1400);
  const [ante, setAnte] = useState<Anta[]>([{ larghezza_mm: null, apertura: "battente", lato: "sinistra" }]);
  const [divisione, setDivisione] = useState(false);
  const [sopraluceMm, setSopraluceMm] = useState<number | string>(400);
  const [scelte, setScelte] = useState<Scelte>({});
  const [testi, setTesti] = useState<Testi>({});
  const [stessoColore, setStessoColore] = useState(true);
  const [pronto, setPronto] = useState(false);
  const [passo, setPasso] = useState(0);
  const [vista, setVista] = useState<"interno" | "esterno">("interno");

  // Con un solo prodotto in catalogo lo si sceglie subito.
  const idProdotto = salvata?.prodotto_id ?? prodottoId ?? (!id && prodotti.length === 1 ? prodotti[0].id : null);
  const { data: prodotto } = useQuery({
    queryKey: ["configuratore", "prodotto", idProdotto],
    queryFn: () => leggiProdotto(idProdotto!),
    enabled: !!idProdotto,
  });
  const modificabile = !salvata || salvata.stato === "bozza";

  // Riempie la schermata: valori predefiniti per una nuova, valori salvati per una esistente.
  useEffect(() => {
    if (!prodotto) return;
    if (salvata) {
      const s = scelteDaConfigurazione(prodotto, salvata);
      setScelte(s.scelte);
      setTesti(s.testi);
      setQuantita(numero(salvata.quantita) ?? 1);
      setLarghezza(salvata.larghezza_mm);
      setAltezza(salvata.altezza_mm);
      setAnte(salvata.ante.length ? salvata.ante : anteDaTipologia(s.scelte.TIPOLOGIA?.[0], s.scelte.APERTURA?.[0]));
      setDivisione(salvata.ante.length > 0 && new Set(salvata.ante.map((a) => a.larghezza_mm)).size > 1);
      if (salvata.altezza_sopraluce_mm) setSopraluceMm(salvata.altezza_sopraluce_mm);
      setTipo(tipoDa(prodotto, s.scelte));
      const est = s.scelte.COLORE_ESTERNO?.[0];
      setStessoColore(!est || est === s.scelte.COLORE_INTERNO?.[0]);
      if (salvata.stato !== "bozza") setPasso(PASSI.length - 1);
    } else {
      const s = sceltePredefinite(prodotto);
      const t = conTipo(tipo, s, anteDaTipologia(s.TIPOLOGIA?.[0], s.APERTURA?.[0]), prodotto);
      setScelte(t.scelte);
      setTesti({});
      setAnte(t.ante);
      // Una porta parte da misure da porta (Allegato J).
      if (prodotto.tipi?.length === 1 && prodotto.tipi[0] === "PORTA") {
        setLarghezza(1000);
        setAltezza(2200);
      }
    }
    setPronto(true);
    // Il tipo si applica quando arriva il prodotto; se cambia dopo, lo applica sceltaTipo.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [prodotto, salvata]);

  const opzioni = useMemo(() => new Map((prodotto?.opzioni ?? []).map((o) => [o.codice, o])), [prodotto]);
  const conSopraluce = !!scelte.SOPRALUCE?.[0] && scelte.SOPRALUCE[0] !== "NESSUNO";

  // Finitura e colori: "stesso colore" sceglie la finitura monocolore, altrimenti la bicolore (Allegato C, C.3).
  const finituraBase = monocolore(scelte.FINITURA?.[0] ?? "") ?? scelte.FINITURA?.[0] ?? null;
  const scelteInviate = useMemo<Scelte>(() => {
    const s = { ...scelte };
    const bicolore = finituraBase ? `${finituraBase}${SUFFISSO_BICOLORE}` : null;
    const haBicolore = !!bicolore && !!prodotto?.opzioni.find((o) => o.codice === "FINITURA")?.valori.some((v) => v.codice === bicolore);
    if (finituraBase) s.FINITURA = [!stessoColore && haBicolore ? bicolore! : finituraBase];
    if (stessoColore && s.COLORE_INTERNO?.length) s.COLORE_ESTERNO = [...s.COLORE_INTERNO];
    return s;
  }, [scelte, stessoColore, finituraBase, prodotto]);

  const dati: DatiConfigurazione | null = useMemo(() => {
    if (!prodotto || !pronto || !Number(larghezza) || !Number(altezza) || !Number(quantita)) return null;
    return {
      prodotto_id: prodotto.id,
      quantita: Number(quantita),
      larghezza_mm: Number(larghezza),
      altezza_mm: Number(altezza),
      scelte: prodotto.opzioni
        .filter((o) => !["TIPOLOGIA", "APERTURA"].includes(o.codice))
        .map((o) => ({ opzione: o.codice, valori: scelteInviate[o.codice] ?? [], testo: testi[o.codice] || null })),
      ante: ante.map((a) => ({ ...a, larghezza_mm: divisione ? a.larghezza_mm : null })),
      altezza_sopraluce_mm: conSopraluce ? Number(sopraluceMm) || null : null,
    };
  }, [prodotto, pronto, larghezza, altezza, quantita, scelteInviate, testi, ante, divisione, conSopraluce, sopraluceMm]);
  const [datiStabili] = useDebouncedValue(dati, 300);

  // Prezzo, controlli e disegno si aggiornano a ogni scelta (spec 03, §4.1 e Allegato C, C.1).
  const { data: calcolo, isFetching: calcolando } = useQuery({
    queryKey: ["configuratore", "anteprima", datiStabili],
    queryFn: () => anteprima(datiStabili!),
    enabled: !!datiStabili,
    placeholderData: keepPreviousData,
  });

  const aggiorna = () => qc.invalidateQueries({ queryKey: ["configuratore"] });
  const salva = useMutation({
    mutationFn: () => (salvata ? modificaConfigurazione(salvata.id, dati!) : creaConfigurazione(dati!)),
    onSuccess: (c) => {
      avvisaOk(`Configurazione ${c.codice} salvata`);
      aggiorna();
      if (!salvata) naviga(`/configuratore/configurazioni/${c.id}${coda}`, { replace: true });
    },
    onError: avvisaErrore,
  });
  const versione = useMutation({
    mutationFn: () => nuovaVersione(salvata!.id),
    onSuccess: (c) => {
      avvisaOk(`Creata la versione ${c.versione}`);
      aggiorna();
      setPasso(0);
      naviga(`/configuratore/configurazioni/${c.id}${coda}`);
    },
    onError: avvisaErrore,
  });

  if (erroreSalvata) return <Alert color="red">{(erroreSalvata as Error).message}</Alert>;
  if (id && !salvata) return <Loader />;

  const materiali = categorie.filter((c) => prodotti.some((p) => p.categoria_id === c.id));
  const materialeScelto = materiale ?? prodotti.find((p) => p.id === idProdotto)?.categoria_id ?? null;
  const prodottiDelMateriale = prodotti.filter((p) => p.categoria_id === materialeScelto);
  // Numero di ante e aperture che il prodotto ammette (es. porta D77: 1 o 2 ante, solo battente).
  const valoriDi = (codice: string) => opzioni.get(codice)?.valori.map((v) => v.codice);
  const numeriAnte = (() => {
    const n = (valoriDi("TIPOLOGIA") ?? []).map((c) => /^ANTE_(\d)$/.exec(c)?.[1]).filter((x): x is string => !!x);
    return n.length ? n : ["1", "2", "3", "4"];
  })();
  const DA_APERTURA: Record<string, AperturaAnta> = { BATTENTE: "battente", ANTA_RIBALTA: "anta_ribalta", VASISTAS: "ribalta", NESSUNA: "fissa" };
  const prodottoScelto = prodotti.find((p) => p.id === idProdotto);
  const tipoScelto = tipo ?? (prodottoScelto && tipiDi(prodottoScelto).length === 1 ? tipiDi(prodottoScelto)[0] : null);
  // Un fisso ha solo ante fisse.
  const apertureAmmesse: AperturaAnta[] =
    tipoScelto === "FISSO"
      ? ["fissa"]
      : valoriDi("APERTURA")?.map((c) => DA_APERTURA[c]).filter(Boolean) ?? APERTURE.map((x) => x.value);
  // Scelta del tipo: se il profilo attuale lo fa si applica subito, altrimenti si propone il profilo giusto.
  const sceltaTipo = (t: string) => {
    setTipo(t);
    if (prodotto && prodottoScelto && tipiDi(prodottoScelto).includes(t) && prodottoScelto.categoria_id === materialeScelto) {
      const nuovo = conTipo(t, scelte, ante, prodotto);
      setScelte(nuovo.scelte);
      setAnte(nuovo.ante);
      return;
    }
    const adatti = prodottiDelMateriale.filter((p) => tipiDi(p).includes(t));
    setPronto(false);
    setProdottoId(adatti.length === 1 ? adatti[0].id : null);
  };
  const bloccante = calcolo?.validazione.bloccante ?? false;
  const prezzo = calcolo?.prezzo;
  const disabilitato = !modificabile;
  const passoCorrente = PASSI[passo].passo;
  // Con la tapparella si apre il cassonetto in legno, verniciato come il serramento; senza, si toglie (14/12/2026).
  const haCassonetto = (prodotto?.opzioni ?? []).some((o) => o.codice === "CASSONETTO");
  const haAnteScuro = (prodotto?.opzioni ?? []).some((o) => o.codice === "ANTE_SCURO");
  const impostaScelte = (nuove: Scelte) => {
    if (haCassonetto && conTapparella(nuove) !== conTapparella(scelte))
      nuove = { ...nuove, CASSONETTO: [conTapparella(nuove) ? "LEGNO" : "NESSUNO"], COLORE_CASSONETTO: ["COME_SERRAMENTO"] };
    // Monoblocco Alpac (Allegato L): con il monoblocco si chiede chi lo posa (di base noi); senza, si toglie.
    const monoblocco = (x: Scelte) => x.CASSONETTO?.[0] === "MONOBLOCCO";
    if (monoblocco(nuove) && !nuove.POSA_MONOBLOCCO?.length) nuove = { ...nuove, POSA_MONOBLOCCO: ["NOSTRA"] };
    if (!monoblocco(nuove) && nuove.POSA_MONOBLOCCO) {
      const { POSA_MONOBLOCCO: _p, ...resto } = nuove;
      nuove = resto;
    }
    // Con lo scuro si aprono ante (2 ante) e tipologia (antone); senza, si tolgono (14/12/2026).
    if (haAnteScuro && conScuro(nuove) !== conScuro(scelte)) {
      if (conScuro(nuove)) nuove = { ...nuove, ANTE_SCURO: ["ANTE_2"], TIPO_SCURO: ["ANTONE"] };
      else {
        const { ANTE_SCURO: _a, TIPO_SCURO: _t, ...resto } = nuove;
        nuove = resto;
      }
    }
    setScelte(nuove);
  };
  // Un fisso non ha cerniere, maniglia, ferramenta, zanzariera né tapparella (14/12/2026).
  const SOLO_APRIBILI = ["CERNIERE", "MANIGLIA", "ZANZARIERA", "TAPPARELLA", "CASSONETTO", "COLORE_CASSONETTO", "POSA_MONOBLOCCO", "SCURO", "ANTE_SCURO", "TIPO_SCURO"];
  const tuttoFisso = ante.length > 0 && ante.every((a) => a.apertura === "fissa");
  const domande = (p: string, solo?: (codice: string) => boolean) =>
    (prodotto?.opzioni ?? [])
      .filter((o) => o.passo === p && o.visibile && !SPECIALI.has(o.codice))
      // Un fisso non ha cerniere né maniglia (14/12/2026).
      .filter((o) => !(tuttoFisso && SOLO_APRIBILI.includes(o.codice)))
      .map((o) => (tuttoFisso && o.codice === "ACCESSORI" ? { ...o, valori: o.valori.filter((v) => v.codice !== "RC2") } : o))
      .filter((o) => !solo || solo(o.codice))
      // La freccia si chiede solo per l'arco ribassato (Allegato D).
      .filter((o) => o.codice !== "FRECCIA_ARCO" || scelte.FORMA?.[0] === "ARCO_RIBASSATO")
      // Lato più alto e altezza minore solo per il trapezio (Allegato E).
      .filter((o) => !["LATO_ALTO", "ALTEZZA_MINORE"].includes(o.codice) || scelte.FORMA?.[0] === "TRAPEZIO")
      // Cassonetto solo con la tapparella, il suo colore solo con il cassonetto.
      .filter((o) => o.codice !== "CASSONETTO" || conTapparella(scelte))
      .filter((o) => !["ANTE_SCURO", "TIPO_SCURO"].includes(o.codice) || conScuro(scelte))
      .filter((o) => o.codice !== "COLORE_CASSONETTO" || (conTapparella(scelte) && scelte.CASSONETTO?.[0] === "LEGNO"))
      .filter((o) => o.codice !== "POSA_MONOBLOCCO" || (conTapparella(scelte) && scelte.CASSONETTO?.[0] === "MONOBLOCCO"))
      .reduce<React.ReactNode[]>((elenco, o, _i, visibili) => {
        // Le domande che dipendono da tapparella e scuro stanno in un riquadro rientrato sotto di loro (14/12/2026).
        if (Object.values(SOTTO_DOMANDE).some((figli) => figli.includes(o.codice))) return elenco;
        const domanda = (x: Opzione) => <Domanda key={x.id} opzione={x} scelte={scelte} testi={testi} setScelte={impostaScelte} setTesti={setTesti} disabilitato={disabilitato} />;
        elenco.push(domanda(o));
        const figli = visibili.filter((x) => (SOTTO_DOMANDE[o.codice] ?? []).includes(x.codice));
        if (figli.length)
          elenco.push(
            <Paper key={`${o.id}-sotto`} withBorder radius="md" p="md" ml="xl" bg="gray.0" style={{ borderLeft: "3px solid var(--mantine-color-red-7)" }}>
              <Stack>{figli.map(domanda)}</Stack>
            </Paper>,
          );
        return elenco;
      }, []);

  const sommaAnte = ante.reduce((s, a) => s + (a.larghezza_mm ?? 0), 0);
  const aggiornaAnta = (i: number, modifica: Partial<Anta>) => setAnte(ante.map((a, j) => (j === i ? { ...a, ...modifica } : a)));
  const disegnoUrl = calcolo ? urlDisegno(vista === "interno" ? calcolo.disegno_interno : calcolo.disegno_esterno) : null;

  const contenuto: Record<string, React.ReactNode> = {
    prodotto: (
      <Stack>
        {/* Prima il materiale (sottocategoria), poi il prodotto di quel materiale (Allegato F.1). */}
        <Radio.Group label={<Text fw={600} size="sm">Materiale</Text>} value={materialeScelto} onChange={(v) => { setMateriale(v); setTipo(null); setProdottoId(null); setPronto(false); }}>
          <SimpleGrid cols={{ base: 2, sm: 3 }} spacing="xs" mt="xs">
            {materiali.map((c) => (
              <Radio.Card key={c.id} value={c.id} p="sm" radius="md" disabled={!!salvata}>
                <Group wrap="nowrap">
                  <Radio.Indicator />
                  <Text size="sm" fw={500}>
                    {nomeMateriale(c.nome)}
                  </Text>
                </Group>
              </Radio.Card>
            ))}
          </SimpleGrid>
        </Radio.Group>
        {materialeScelto && (
          <Radio.Group label={<Text fw={600} size="sm">Tipo</Text>} value={tipoScelto} onChange={sceltaTipo}>
            <SimpleGrid cols={{ base: 2, sm: 4 }} spacing="xs" mt="xs">
              {TIPI.filter((t) => prodottiDelMateriale.some((p) => tipiDi(p).includes(t.value))).map((t) => (
                <Radio.Card key={t.value} value={t.value} p="sm" radius="md" disabled={!!salvata}>
                  <Group wrap="nowrap">
                    <Radio.Indicator />
                    <Text size="sm" fw={500}>
                      {t.label}
                    </Text>
                  </Group>
                </Radio.Card>
              ))}
            </SimpleGrid>
          </Radio.Group>
        )}
        {materialeScelto && tipoScelto && (
          <Radio.Group
            label={<Text fw={600} size="sm">Profilo</Text>}
            value={idProdotto}
            onChange={(v) => {
              setPronto(false);
              setProdottoId(v);
            }}
          >
            <SimpleGrid cols={{ base: 1, sm: 2 }} spacing="xs" mt="xs">
              {prodottiDelMateriale
                .filter((p) => tipiDi(p).includes(tipoScelto))
                .map((p) => (
                  <Radio.Card key={p.id} value={p.id} p="sm" radius="md" disabled={!!salvata}>
                    <Group wrap="nowrap" align="flex-start">
                      <Radio.Indicator />
                      <div>
                        <Text size="sm" fw={500}>
                          {p.nome}
                        </Text>
                        {p.sistema && (
                          <Text size="xs" c="dimmed">
                            {p.sistema}
                          </Text>
                        )}
                      </div>
                    </Group>
                  </Radio.Card>
                ))}
            </SimpleGrid>
          </Radio.Group>
        )}
        {prodotto && (
          <Card withBorder bg="gray.0">
            <Text fw={600}>{prodotto.nome}</Text>
            <Text size="sm" c="dimmed" mt={4}>
              {prodotto.descrizione}
            </Text>
            <Group gap="xs" mt="xs">
              {prodotto.sistema && <Badge variant="light">Sistema {prodotto.sistema}</Badge>}
              {prodotto.altezza_max_mm && <Badge variant="light">Altezza fino a {mm(prodotto.altezza_max_mm)} mm</Badge>}
              {prodotto.peso_anta_max_kg && <Badge variant="light">Anta fino a {Number(prodotto.peso_anta_max_kg)} kg</Badge>}
            </Group>
          </Card>
        )}
        {domande("prodotto")}
      </Stack>
    ),
    misure: (
      <Stack>
        <div>
          <Text fw={600} size="sm" mb={6}>
            Numero di ante
          </Text>
          <SegmentedControl
            disabled={disabilitato}
            value={String(ante.length)}
            onChange={(v) => setAnte(cambiaNumeroAnte(ante, Number(v)))}
            data={numeriAnte.map((n) => ({ value: n, label: n === "1" ? "1 anta" : `${n} ante` }))}
          />
          <Text size="xs" c="dimmed" mt={4}>
            Per un fisso scegli 1 anta e, al passaggio Apertura, "Fissa".
          </Text>
        </div>
        <Group grow align="flex-start">
          <NumberInput
            label="Larghezza (mm)"
            description={prodotto?.larghezza_max_mm ? `Fino a ${mm(prodotto.larghezza_max_mm)} mm` : undefined}
            min={1}
            disabled={disabilitato}
            value={larghezza}
            onChange={setLarghezza}
            thousandSeparator="."
            decimalSeparator=","
            allowDecimal={false}
          />
          <NumberInput
            label="Altezza (mm)"
            description={prodotto?.altezza_max_mm ? `Fino a ${mm(prodotto.altezza_max_mm)} mm` : undefined}
            min={1}
            disabled={disabilitato}
            value={altezza}
            onChange={setAltezza}
            thousandSeparator="."
            decimalSeparator=","
            allowDecimal={false}
          />
          <NumberInput label={`Quantità (${prodotto?.unita_misura ?? "pz"})`} min={1} disabled={disabilitato} value={quantita} onChange={setQuantita} decimalSeparator="," />
        </Group>
        {ante.length > 1 && (
          <Stack gap="xs">
            <Switch
              label="Ante di larghezza diversa"
              disabled={disabilitato}
              checked={divisione}
              onChange={(e) => {
                const attiva = e.currentTarget.checked;
                setDivisione(attiva);
                if (attiva) {
                  const base = Math.floor(Number(larghezza) / ante.length);
                  setAnte(ante.map((a, i) => ({ ...a, larghezza_mm: i === ante.length - 1 ? Number(larghezza) - base * (ante.length - 1) : base })));
                }
              }}
            />
            {divisione && (
              <>
                <Group grow>
                  {ante.map((a, i) => (
                    <NumberInput
                      key={i}
                      label={`Anta ${i + 1} (mm)`}
                      min={1}
                      disabled={disabilitato}
                      value={a.larghezza_mm ?? ""}
                      onChange={(v) => aggiornaAnta(i, { larghezza_mm: Number(v) || null })}
                      thousandSeparator="."
                      decimalSeparator=","
                      allowDecimal={false}
                    />
                  ))}
                </Group>
                <Text size="xs" c={sommaAnte === Number(larghezza) ? "dimmed" : "red"}>
                  Somma delle ante: {mm(sommaAnte)} mm su {mm(Number(larghezza) || 0)} mm, viste dall'interno da sinistra.
                </Text>
              </>
            )}
          </Stack>
        )}
        {domande("misure")}
        {conSopraluce && (
          <NumberInput
            label="Altezza del sopraluce o sottoluce (mm)"
            description="Compresa nell'altezza totale"
            min={1}
            disabled={disabilitato}
            value={sopraluceMm}
            onChange={setSopraluceMm}
            thousandSeparator="."
            decimalSeparator=","
            allowDecimal={false}
            maw={320}
          />
        )}
      </Stack>
    ),
    apertura: (
      <Stack>
        <Text size="sm" c="dimmed">
          Per ogni anta, vista dall'interno da sinistra a destra, scegli come si apre e da che parte sono le cerniere.
        </Text>
        <SimpleGrid cols={{ base: 1, sm: Math.min(ante.length, 2) }}>
          {ante.map((a, i) => (
            <Card key={i} withBorder>
              <Text fw={600} mb="xs">
                Anta {i + 1}
              </Text>
              <Chip.Group
                value={a.apertura}
                onChange={(v) =>
                  aggiornaAnta(i, {
                    apertura: v as AperturaAnta,
                    lato: v === "battente" || v === "anta_ribalta" ? (a.lato ?? (i < ante.length / 2 ? "sinistra" : "destra")) : null,
                  })
                }
              >
                <Group gap="xs">
                  {APERTURE.filter((x) => apertureAmmesse.includes(x.value)).map((x) => (
                    <Chip key={x.value} value={x.value} disabled={disabilitato} color="red" variant="outline">
                      {x.label}
                    </Chip>
                  ))}
                </Group>
              </Chip.Group>
              {(a.apertura === "battente" || a.apertura === "anta_ribalta") && (
                <Group mt="sm" gap="xs">
                  <Text size="sm">Cerniere a</Text>
                  <SegmentedControl
                    size="xs"
                    disabled={disabilitato}
                    value={a.lato ?? ""}
                    onChange={(v) => aggiornaAnta(i, { lato: v as Lato })}
                    data={[
                      { value: "sinistra", label: "sinistra" },
                      { value: "destra", label: "destra" },
                    ]}
                  />
                </Group>
              )}
            </Card>
          ))}
        </SimpleGrid>
        {domande("apertura")}
      </Stack>
    ),
    colori: (
      <Stack>
        {opzioni.get("FINITURA") && (
          <Radio.Group label={<Text fw={600} size="sm">Finitura</Text>} value={finituraBase} onChange={(v) => setScelte({ ...scelte, FINITURA: [v] })}>
            <Group mt="xs">
              {opzioni
                .get("FINITURA")!
                .valori.filter((v) => !monocolore(v.codice))
                .map((v) => (
                  <Radio key={v.id} value={v.codice} label={<>{v.nome.replace(" monocolore", "")}<Maggiorazione testo={v.maggiorazione} /></>} disabled={disabilitato} />
                ))}
            </Group>
          </Radio.Group>
        )}
        <Switch label="Stesso colore dentro e fuori" description={(() => {
          const m = opzioni.get("FINITURA")?.valori.find((v) => v.codice === `${finituraBase}${SUFFISSO_BICOLORE}`)?.maggiorazione;
          return m ? `Colori diversi dentro e fuori: ${m}` : undefined;
        })()} disabled={disabilitato} checked={stessoColore} onChange={(e) => setStessoColore(e.currentTarget.checked)} />
        {opzioni.get("COLORE_INTERNO") && (
          <Stack gap={6}>
            <Text fw={600} size="sm">
              {stessoColore ? "Colore" : "Colore interno"}
            </Text>
            <Campioni opzione={opzioni.get("COLORE_INTERNO")!} valore={scelte.COLORE_INTERNO?.[0] ?? null} onScegli={(c) => setScelte({ ...scelte, COLORE_INTERNO: [c] })} disabilitato={disabilitato} />
          </Stack>
        )}
        {!stessoColore && opzioni.get("COLORE_ESTERNO") && (
          <Stack gap={6}>
            <Text fw={600} size="sm">
              Colore esterno
            </Text>
            <Campioni opzione={opzioni.get("COLORE_ESTERNO")!} valore={scelte.COLORE_ESTERNO?.[0] ?? null} onScegli={(c) => setScelte({ ...scelte, COLORE_ESTERNO: [c] })} disabilitato={disabilitato} />
          </Stack>
        )}
        {(scelteInviate.COLORE_INTERNO?.[0] === "ALTRO" || scelteInviate.COLORE_ESTERNO?.[0] === "ALTRO") && (
          <TextInput label="Codice RAL" placeholder="es. RAL 3003" disabled={disabilitato} value={testi.COLORE_ALTRO ?? ""} onChange={(e) => setTesti({ ...testi, COLORE_ALTRO: e.currentTarget.value })} maw={240} />
        )}
        {domande("colori")}
      </Stack>
    ),
    vetri_accessori: (
      <Stack>
        {domande("vetri_accessori", (c) => !COMPLEMENTI.has(c))}
        {/* Zanzariera, tapparella con cassonetto e scuro (Allegato G): riquadro a parte. */}
        {!tuttoFisso && (prodotto?.opzioni ?? []).some((o) => COMPLEMENTI.has(o.codice)) && (
          <>
            <Divider label="Complementi" labelPosition="left" />
            {domande("vetri_accessori", (c) => COMPLEMENTI.has(c))}
          </>
        )}
      </Stack>
    ),
    riepilogo: (
      <Stack>
        {disegnoUrl && <Image src={disegnoUrl} alt="Disegno della finestra" mah={420} fit="contain" />}
        {PASSI.slice(0, -1).map((p, i) => {
          const voci =
            p.passo === "misure"
              ? [`${mm(Number(larghezza) || 0)} × ${mm(Number(altezza) || 0)} mm`, `${ante.length} ${ante.length === 1 ? "anta" : "ante"}`, `Quantità ${quantita}`]
              : p.passo === "apertura"
                ? ante.map((a, j) => `Anta ${j + 1}: ${APERTURE.find((x) => x.value === a.apertura)?.label}${a.lato ? `, cerniere a ${a.lato}` : ""}`)
                : [];
          const opzioniPasso = (prodotto?.opzioni ?? []).filter((o) => o.passo === p.passo && o.visibile);
          for (const o of opzioniPasso) {
            const valori = (scelteInviate[o.codice] ?? []).map((c) => o.valori.find((v) => v.codice === c)?.nome ?? c);
            const testo = testi[o.codice];
            if (valori.length || testo) voci.push(`${o.nome}: ${[...valori, testo].filter(Boolean).join(", ")}`);
          }
          return (
            <Card key={p.passo} withBorder p="sm">
              <Group justify="space-between" mb={4}>
                <Text fw={600}>{p.nome}</Text>
                {modificabile && (
                  <Button size="compact-xs" variant="subtle" onClick={() => setPasso(i)}>
                    Modifica
                  </Button>
                )}
              </Group>
              {voci.length ? voci.map((v, k) => <Text key={k} size="sm">{v}</Text>) : <Text size="sm" c="dimmed">—</Text>}
            </Card>
          );
        })}
        {salvata && (
          <Card withBorder p="sm">
            <Group justify="space-between">
              <Text fw={600}>Esito del controllo salvato</Text>
              <Badge color={ESITI[salvata.esito_tecnico].colore} variant="light">
                {ESITI[salvata.esito_tecnico].nome}
              </Badge>
            </Group>
            {salvata.esito_tecnico === "fuori_standard" && modificabile && (
              <Group justify="space-between" mt="xs">
                <Text size="sm">Serve la validazione dell'Amministratore per usarla in un preventivo.</Text>
                {amministratore && <Valida configurazione={salvata} onFatto={aggiorna} />}
              </Group>
            )}
            {salvata.nota_validazione && (
              <Text size="sm" mt="xs">
                Validata il {salvata.validata_il ? formattaDataOra(salvata.validata_il) : ""}: {salvata.nota_validazione}
              </Text>
            )}
            {salvata.prezzo_consigliato && (
              <Text size="sm" mt="xs">
                Prezzo consigliato dall'agente tecnico: <b>{euro(salvata.prezzo_consigliato)}</b> (solo un suggerimento: al preventivo passa il listino)
              </Text>
            )}
          </Card>
        )}
      </Stack>
    ),
  };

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
          {ritorno && salvata && (
            <Button color="green" onClick={() => naviga(urlRitorno(ritorno, salvata.id))}>
              Aggiungi al preventivo
            </Button>
          )}
        </Group>
      </Group>

      {ritorno && (
        <Alert color="green" variant="light" mb="md">
          Stai configurando un prodotto per un preventivo. Salva la configurazione, poi usa "Aggiungi al preventivo".{" "}
          <Anchor component={Link} to={ritorno} size="sm">
            Torna al preventivo senza aggiungere
          </Anchor>
        </Alert>
      )}

      {salvata && !modificabile && (
        <Alert color="blue" mb="md">
          Questa configurazione è già usata in un preventivo e non si modifica. Per cambiarla crea una nuova versione.
        </Alert>
      )}

      <Stepper active={passo} onStepClick={setPasso} size="sm" mb="lg" allowNextStepsSelect={!!prodotto}>
        {PASSI.map((p) => (
          <Stepper.Step key={p.passo} label={p.nome} />
        ))}
      </Stepper>

      <Grid>
        <Grid.Col span={{ base: 12, md: 7 }}>
          <Card withBorder>
            <Title order={4} mb="md">
              {PASSI[passo].nome}
            </Title>
            {prodotto && pronto ? contenuto[passoCorrente] : contenuto.prodotto}
            <Group justify="space-between" mt="xl">
              <Button variant="default" disabled={passo === 0} onClick={() => setPasso(passo - 1)}>
                Indietro
              </Button>
              {passo < PASSI.length - 1 ? (
                <Button disabled={!prodotto} onClick={() => setPasso(passo + 1)}>
                  Avanti
                </Button>
              ) : (
                modificabile && (
                  <Button disabled={!dati || bloccante || calcolando} loading={salva.isPending} onClick={() => salva.mutate()}>
                    Salva configurazione
                  </Button>
                )
              )}
            </Group>
          </Card>
        </Grid.Col>

        <Grid.Col span={{ base: 12, md: 5 }}>
          <Stack style={{ position: "sticky", top: 16 }}>
            <Card withBorder>
              <Group justify="space-between" mb="xs">
                <Text fw={600}>La tua finestra</Text>
                <SegmentedControl
                  size="xs"
                  value={vista}
                  onChange={(v) => setVista(v as "interno" | "esterno")}
                  data={[
                    { value: "interno", label: "Interno" },
                    { value: "esterno", label: "Esterno" },
                  ]}
                />
              </Group>
              {calcolo ? (
                <>
                  <DisegnoCliccabile
                    svg={vista === "interno" ? calcolo.disegno_interno : calcolo.disegno_esterno}
                    larghezza={datiStabili?.larghezza_mm ?? (Number(larghezza) || 1)}
                    altezza={datiStabili?.altezza_mm ?? (Number(altezza) || 1)}
                    ante={ante}
                    vista={vista}
                    altezzaMassima={280}
                    disabilitato={!modificabile}
                    onScegli={(i, apertura, lato) => aggiornaAnta(i, { apertura, lato })}
                  />
                  {modificabile && (
                    <Text size="xs" c="dimmed" ta="center" mt={4}>
                      Clicca un'anta sul disegno per cambiarne l'apertura.
                    </Text>
                  )}
                </>
              ) : (
                <Text c="dimmed" size="sm">
                  Scegli il prodotto e le misure.
                </Text>
              )}
            </Card>
            <Card withBorder>
              <Group justify="space-between">
                <Text fw={600}>Prezzo di listino</Text>
                {calcolando && <Loader size="xs" />}
              </Group>
              {prezzo?.prezzo_totale ? (
                <>
                  <Text size="xl" fw={700}>
                    {euro(prezzo.prezzo_totale)}
                  </Text>
                  <Text size="sm" c="dimmed">
                    IVA esclusa · {euro(prezzo.prezzo_unitario)} a {prodotto?.unita_misura ?? "pz"} · {Number(prezzo.superficie_fatturata_mq).toLocaleString("it-IT")} m² fatturati
                  </Text>
                  <Accordion variant="contained" mt="xs">
                    <Accordion.Item value="dettaglio">
                      <Accordion.Control>
                        <Text size="sm">Dettaglio del prezzo</Text>
                      </Accordion.Control>
                      <Accordion.Panel>
                        <Table fz="xs">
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
                      </Accordion.Panel>
                    </Accordion.Item>
                  </Accordion>
                </>
              ) : (
                <Text c="dimmed" size="sm">
                  {prezzo?.avviso ?? "Il prezzo compare appena le scelte sono complete."}
                </Text>
              )}
            </Card>
            {calcolo && (
              <Card withBorder>
                <Text fw={600} mb="xs">
                  Controlli
                </Text>
                {calcolo.validazione.problemi.length === 0 ? (
                  <Text size="sm" c="green">
                    Nessun problema trovato.
                  </Text>
                ) : (
                  <ElencoProblemi problemi={calcolo.validazione.problemi} onVai={modificabile ? setPasso : undefined} />
                )}
              </Card>
            )}
          </Stack>
        </Grid.Col>
      </Grid>
    </>
  );
}
