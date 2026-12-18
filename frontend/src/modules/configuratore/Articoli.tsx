// Sezione Articoli del Configuratore (spec 03, Allegato R): elenco e scheda dell'articolo.
// L'Ufficio vede tutto (anche la descrizione interna); solo l'Amministratore crea, modifica, duplica,
// archivia e cambia i prezzi. Un prezzo cambiato non sovrascrive il vecchio: vale dalla data indicata.
import { useEffect, useState } from "react";
import {
  Badge,
  Button,
  Checkbox,
  Group,
  Modal,
  NumberInput,
  Paper,
  Select,
  SimpleGrid,
  Stack,
  Table,
  Text,
  TextInput,
  Textarea,
  Title,
} from "@mantine/core";
import { DateInput } from "@mantine/dates";
import { useDebouncedValue } from "@mantine/hooks";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useUtente } from "../../core/autenticazione";
import { formattaData, formattaEuro } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { elencoCategorie } from "./api";
import {
  TIPI_CALCOLO,
  UNITA,
  archiviaArticolo,
  creaArticolo,
  duplicaArticolo,
  elencoArticoli,
  elencoGruppiVarianti,
  elencoVarianti,
  leggiArticolo,
  leggiVariante,
  nuovoPrezzoVariante,
  modificaArticolo,
  nomeTipo,
  nomeUnita,
  nuovoPrezzo,
  ripristinaArticolo,
  tipoSemplice,
  type ArticoloDettaglio,
  type DatiArticolo,
  type PrezzoArticolo,
  type VarianteListino,
} from "./apiArticoli";

const MAX_RIGHE_PREZZI = 200;

const euro = (v: string | null) => (v === null ? "—" : formattaEuro(Number(v)));
const numeroONull = (v: string | number) => (v === "" || v === null ? null : Number(v));
const testoONull = (v: string | number | null) => (v === "" || v === null ? null : String(v));

function useAmministratore() {
  return useUtente().ruolo === "amministratore";
}

function useGruppi() {
  const { data: categorie = [] } = useQuery({ queryKey: ["configuratore", "categorie"], queryFn: elencoCategorie });
  return categorie.map((c) => ({ value: c.id, label: c.nome }));
}

// Allegato AC: profili e tinte esistono solo come varianti dei serramenti. Nel menu Gruppo hanno una parte
// propria; il valore scelto porta il prefisso "varianti:" per distinguerlo dai gruppi di articoli.
const PREFISSO_VARIANTI = "varianti:";

function useGruppiConVarianti() {
  const gruppi = useGruppi();
  const { data: varianti = [] } = useQuery({ queryKey: ["configuratore", "varianti", "gruppi"], queryFn: elencoGruppiVarianti });
  if (!varianti.length) return gruppi;
  return [
    { group: "Gruppi di articoli", items: gruppi },
    { group: "Varianti dei serramenti", items: varianti.map((g) => ({ value: PREFISSO_VARIANTI + g.codice, label: g.nome })) },
  ];
}

const importoVariante = (v: VarianteListino) => {
  if (v.importo_min === null) return "—";
  return v.importo_min === v.importo_max ? euro(v.importo_min) : `da ${euro(v.importo_min)} a ${euro(v.importo_max)}`;
};

/** Varianti di un gruppo (es. Profili alluminio) con prezzo e numero di articoli che le usano (Allegato AC). */
function ElencoVarianti({ gruppo, testo, amministratore }: { gruppo: string; testo: string; amministratore: boolean }) {
  const [aperta, setAperta] = useState<VarianteListino | null>(null);
  const { data: varianti = [], isFetching } = useQuery({
    queryKey: ["configuratore", "varianti", gruppo, testo],
    queryFn: () => elencoVarianti(gruppo, testo || undefined),
    placeholderData: keepPreviousData,
  });
  return (
    <>
      <Text size="sm" c="dimmed" mb="xs">
        {isFetching ? "Ricerca…" : `${varianti.length} varianti`}. Sono varianti dei serramenti: si scelgono nel dettaglio
        dell'articolo e il prezzo si somma a quello della voce.
      </Text>
      <Table highlightOnHover striped>
        <Table.Thead>
          <Table.Tr>
            <Table.Th>Codice</Table.Th>
            <Table.Th>Nome</Table.Th>
            <Table.Th>Prezzo nostro</Table.Th>
            <Table.Th>Calcolo</Table.Th>
            <Table.Th>Usata in</Table.Th>
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {varianti.map((v) => (
            <Table.Tr key={v.codice} style={{ cursor: "pointer" }} onClick={() => setAperta(v)}>
              <Table.Td>{v.codice}</Table.Td>
              <Table.Td>{v.nome}</Table.Td>
              <Table.Td>{importoVariante(v)}</Table.Td>
              <Table.Td>{v.tipo ? nomeTipo(v.tipo) : "—"}</Table.Td>
              <Table.Td>{v.articoli === 1 ? "1 articolo" : `${v.articoli} articoli`}</Table.Td>
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
      {aperta && <SchedaVariante gruppo={gruppo} codice={aperta.codice} amministratore={amministratore} chiudi={() => setAperta(null)} />}
    </>
  );
}

/** Scheda di una variante: descrizione, articoli che la usano e, per l'Amministratore, il prezzo nuovo per tutti. */
function SchedaVariante({ gruppo, codice, amministratore, chiudi }: {
  gruppo: string;
  codice: string;
  amministratore: boolean;
  chiudi: () => void;
}) {
  const qc = useQueryClient();
  const naviga = useNavigate();
  const { data: variante } = useQuery({
    queryKey: ["configuratore", "variante", gruppo, codice],
    queryFn: () => leggiVariante(gruppo, codice),
  });
  const [tipo, setTipo] = useState<string | null>(null);
  const [importo, setImporto] = useState<string | number>("");
  const [dal, setDal] = useState<string | null>(null);
  const salva = useMutation({
    mutationFn: () => nuovoPrezzoVariante(gruppo, codice, { tipo, importo: String(importo || 0), valido_dal: dal }),
    onSuccess: (v) => {
      qc.setQueryData(["configuratore", "variante", gruppo, codice], v);
      qc.invalidateQueries({ queryKey: ["configuratore", "varianti", gruppo] });
      qc.invalidateQueries({ queryKey: ["configuratore", "articolo"] });
      qc.invalidateQueries({ queryKey: ["configuratore", "prodotto"] });
      const dove = v.articoli === 1 ? "1 articolo" : `${v.articoli} articoli`;
      avvisaOk(`Prezzo salvato in ${dove}: vale ${dal ? `dal ${formattaData(dal)}` : "da oggi"}`);
      setImporto("");
      setDal(null);
    },
    onError: avvisaErrore,
  });
  return (
    <Modal opened onClose={chiudi} title={variante?.nome ?? "Variante"} size="xl">
      {variante && (
        <Stack>
          <Group gap="xs">
            <Badge variant="light">{variante.gruppo_nome}</Badge>
            <Text size="sm" c="dimmed">
              Codice {variante.codice}
            </Text>
          </Group>
          {variante.descrizione && (
            <Text size="sm" style={{ whiteSpace: "pre-line" }}>
              {variante.descrizione}
            </Text>
          )}
          <Text fw={600}>Articoli che la usano</Text>
          <Table striped highlightOnHover>
            <Table.Thead>
              <Table.Tr>
                <Table.Th>Articolo</Table.Th>
                <Table.Th>Prezzo nostro</Table.Th>
                <Table.Th>Calcolo</Table.Th>
                <Table.Th>Vale dal</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {variante.usi.map((u) => (
                <Table.Tr key={u.articolo_id} style={{ cursor: "pointer" }} onClick={() => naviga(`/configuratore/articoli/${u.articolo_id}`)}>
                  <Table.Td>{u.articolo_nome}</Table.Td>
                  <Table.Td>{u.importo === null ? "Compresa" : euro(u.importo)}</Table.Td>
                  <Table.Td>{u.tipo ? nomeTipo(u.tipo) : "—"}</Table.Td>
                  <Table.Td>{u.valido_dal ? formattaData(u.valido_dal) : "Inizio listino"}</Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
          {amministratore && (
            <Paper withBorder p="sm">
              <Text fw={600} mb="xs">
                Cambia prezzo in tutti gli articoli
              </Text>
              <SimpleGrid cols={3}>
                <Select label="Tipo di calcolo" placeholder="Come oggi in ogni articolo" data={TIPI_CALCOLO} value={tipo}
                  onChange={setTipo} clearable />
                <NumberInput label="Prezzo nostro" suffix=" €" min={0} decimalScale={2} decimalSeparator="," thousandSeparator="."
                  value={importo} onChange={setImporto} />
                <DateInput label="Vale dal" description="Vuoto = da oggi" valueFormat="DD/MM/YYYY" clearable minDate={new Date()}
                  value={dal} onChange={setDal} />
              </SimpleGrid>
              <Text size="sm" c="dimmed" mt="xs">
                I prezzi di oggi restano nello storico; le configurazioni già salvate tengono il loro prezzo.
              </Text>
              <Group justify="flex-end" mt="xs">
                <Button onClick={() => salva.mutate()} loading={salva.isPending} disabled={importo === ""}>
                  Salva prezzo
                </Button>
              </Group>
            </Paper>
          )}
        </Stack>
      )}
    </Modal>
  );
}

/** Elenco degli articoli per gruppo, con ricerca e filtro attivi / archiviati. */
export function Articoli() {
  const naviga = useNavigate();
  const amministratore = useAmministratore();
  const gruppi = useGruppiConVarianti();
  const [testo, setTesto] = useState("");
  const [cerca] = useDebouncedValue(testo, 300);
  const [gruppo, setGruppo] = useState<string | null>(null);
  const [stato, setStato] = useState<string | null>("attivo");
  const gruppoVarianti = gruppo?.startsWith(PREFISSO_VARIANTI) ? gruppo.slice(PREFISSO_VARIANTI.length) : null;
  const filtri = { testo: cerca.trim() || undefined, categoria_id: gruppo, stato: stato as "attivo" | "archiviato" | null };
  const { data: articoli = [], isFetching } = useQuery({
    queryKey: ["configuratore", "articoli", filtri],
    queryFn: () => elencoArticoli(filtri),
    placeholderData: keepPreviousData,
    enabled: !gruppoVarianti,
  });

  return (
    <>
      <Group justify="space-between" mb="md">
        <Title order={2}>Articoli</Title>
        <Group gap="xs">
          <Button variant="default" component={Link} to="/configuratore">
            Configurazioni
          </Button>
          {amministratore && (
            <Button component={Link} to="/configuratore/articoli/nuovo">
              Nuovo articolo
            </Button>
          )}
        </Group>
      </Group>
      <Group mb="md" align="flex-end">
        <TextInput label="Cerca" placeholder="Codice o descrizione" value={testo} onChange={(e) => setTesto(e.currentTarget.value)} w={280} />
        <Select label="Gruppo" placeholder="Tutti" data={gruppi} value={gruppo} onChange={setGruppo} clearable searchable w={260} />
        {!gruppoVarianti && (
          <>
            <Select
              label="Stato"
              data={[
                { value: "attivo", label: "Attivi" },
                { value: "archiviato", label: "Archiviati" },
              ]}
              value={stato}
              onChange={setStato}
              placeholder="Tutti"
              clearable
              w={160}
            />
            <Text size="sm" c="dimmed">
              {isFetching ? "Ricerca…" : `${articoli.length} articoli`}
            </Text>
          </>
        )}
      </Group>
      {gruppoVarianti && <ElencoVarianti gruppo={gruppoVarianti} testo={cerca.trim()} amministratore={amministratore} />}
      {!gruppoVarianti && <Table highlightOnHover striped>
        <Table.Thead>
          <Table.Tr>
            <Table.Th>Codice</Table.Th>
            <Table.Th>Nome</Table.Th>
            <Table.Th>Gruppo</Table.Th>
            <Table.Th>Unità</Table.Th>
            <Table.Th>Note</Table.Th>
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {articoli.map((a) => (
            <Table.Tr key={a.id} style={{ cursor: "pointer" }} onClick={() => naviga(`/configuratore/articoli/${a.id}`)}>
              <Table.Td>{a.codice_esterno ?? a.codice}</Table.Td>
              <Table.Td>{a.nome}</Table.Td>
              <Table.Td>{a.categoria_nome ?? "—"}</Table.Td>
              <Table.Td>{nomeUnita(a.unita_misura)}</Table.Td>
              <Table.Td>
                <Group gap={4}>
                  {a.stato === "archiviato" && <Badge color="gray">Archiviato</Badge>}
                  {a.nascondi_pdf && <Badge variant="light">Nascosto nel PDF</Badge>}
                  {a.importo_compreso && <Badge variant="light" color="grape">Compreso in altro articolo</Badge>}
                </Group>
              </Table.Td>
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>}
    </>
  );
}

const VUOTO: DatiArticolo = {
  categoria_id: "",
  nome: "",
  descrizione: null,
  descrizione_interna: null,
  unita_misura: "pz",
  larghezza_min_mm: null,
  larghezza_max_mm: null,
  altezza_min_mm: null,
  altezza_max_mm: null,
  nascondi_pdf: false,
  importo_compreso: false,
};

const daArticolo = (a: ArticoloDettaglio): DatiArticolo => ({
  categoria_id: a.categoria_id,
  nome: a.nome,
  descrizione: a.descrizione,
  descrizione_interna: a.descrizione_interna,
  unita_misura: a.unita_misura,
  larghezza_min_mm: a.larghezza_min_mm,
  larghezza_max_mm: a.larghezza_max_mm,
  altezza_min_mm: a.altezza_min_mm,
  altezza_max_mm: a.altezza_max_mm,
  nascondi_pdf: a.nascondi_pdf,
  importo_compreso: a.importo_compreso,
});

/** Campi dell'articolo (R.3). */
function CampiArticolo({ d, setD, solaLettura }: { d: DatiArticolo; setD: (d: DatiArticolo) => void; solaLettura: boolean }) {
  const gruppi = useGruppi();
  const misura = (campo: keyof DatiArticolo, etichetta: string) => (
    <NumberInput
      label={etichetta}
      suffix=" mm"
      min={0}
      allowDecimal={false}
      thousandSeparator="."
      decimalSeparator=","
      value={(d[campo] as number | null) ?? ""}
      onChange={(v) => setD({ ...d, [campo]: numeroONull(v) })}
      readOnly={solaLettura}
    />
  );
  return (
    <Stack gap="sm">
      <SimpleGrid cols={{ base: 1, sm: 3 }}>
        <Select label="Gruppo" data={gruppi} value={d.categoria_id || null} onChange={(v) => setD({ ...d, categoria_id: v ?? "" })}
          searchable required readOnly={solaLettura} />
        <TextInput label="Nome breve" value={d.nome} onChange={(e) => setD({ ...d, nome: e.currentTarget.value })} required readOnly={solaLettura} />
        <Select label="Unità di misura di vendita" data={UNITA} value={d.unita_misura} allowDeselect={false}
          onChange={(v) => setD({ ...d, unita_misura: v ?? "pz" })} readOnly={solaLettura} />
      </SimpleGrid>
      <Textarea label="Descrizione preventivo" description="Va nella riga del preventivo e nel PDF" autosize minRows={3} maxRows={12}
        value={d.descrizione ?? ""} onChange={(e) => setD({ ...d, descrizione: testoONull(e.currentTarget.value) })} readOnly={solaLettura} />
      <Textarea label="Descrizione interna" description="Solo per l'ufficio, non va mai nel PDF" autosize minRows={2} maxRows={8}
        value={d.descrizione_interna ?? ""} onChange={(e) => setD({ ...d, descrizione_interna: testoONull(e.currentTarget.value) })}
        readOnly={solaLettura} />
      <SimpleGrid cols={{ base: 2, sm: 4 }}>
        {misura("larghezza_min_mm", "Larghezza minima")}
        {misura("larghezza_max_mm", "Larghezza massima")}
        {misura("altezza_min_mm", "Altezza minima")}
        {misura("altezza_max_mm", "Altezza massima")}
      </SimpleGrid>
      <Group>
        <Checkbox label="Nascondi nel PDF" checked={d.nascondi_pdf} disabled={solaLettura}
          onChange={(e) => setD({ ...d, nascondi_pdf: e.currentTarget.checked })} />
        <Checkbox label="Importo compreso in un altro articolo" checked={d.importo_compreso} disabled={solaLettura}
          onChange={(e) => setD({ ...d, importo_compreso: e.currentTarget.checked })} />
      </Group>
    </Stack>
  );
}

/** Nuovo articolo: campi, codice e primo prezzo. */
export function NuovoArticoloPagina() {
  const naviga = useNavigate();
  const qc = useQueryClient();
  const amministratore = useAmministratore();
  const [d, setD] = useState<DatiArticolo>(VUOTO);
  const [codice, setCodice] = useState("");
  const [tipo, setTipo] = useState("pezzo");
  const [importo, setImporto] = useState<string | number>("");
  const [minimo, setMinimo] = useState<string | number>("");
  const crea = useMutation({
    mutationFn: () => creaArticolo({ ...d, codice, tipo_calcolo: tipo, importo: String(importo || 0), minimo: testoONull(minimo) }),
    onSuccess: (a) => {
      qc.invalidateQueries({ queryKey: ["configuratore"] });
      avvisaOk("Articolo creato");
      naviga(`/configuratore/articoli/${a.id}`, { replace: true });
    },
    onError: avvisaErrore,
  });
  if (!amministratore) return <Text>Solo l'Amministratore crea gli articoli.</Text>;
  return (
    <>
      <Group justify="space-between" mb="md">
        <Title order={2}>Nuovo articolo</Title>
        <Button variant="default" component={Link} to="/configuratore/articoli">
          Articoli
        </Button>
      </Group>
      <Paper withBorder p="md">
        <Stack>
          <TextInput label="Codice" description="Unico; dopo la creazione non cambia" value={codice} required w={280}
            onChange={(e) => setCodice(e.currentTarget.value.toUpperCase())} />
          <CampiArticolo d={d} setD={setD} solaLettura={false} />
          <SimpleGrid cols={{ base: 1, sm: 3 }}>
            <Select label="Tipo di calcolo del prezzo" data={TIPI_CALCOLO} value={tipo} allowDeselect={false} onChange={(v) => setTipo(v ?? "pezzo")} />
            <NumberInput label="Prezzo nostro" suffix=" €" min={0} decimalScale={2} decimalSeparator="," thousandSeparator="."
              value={importo} onChange={setImporto} />
            {(tipo === "mq" || tipo === "ml_larghezza") && (
              <NumberInput label={tipo === "mq" ? "Minimo fatturato (m²)" : "Minimo fatturato (m)"} min={0} decimalScale={3}
                decimalSeparator="," value={minimo} onChange={setMinimo} />
            )}
          </SimpleGrid>
          <Group justify="flex-end">
            <Button onClick={() => crea.mutate()} loading={crea.isPending} disabled={!codice.trim() || !d.nome.trim() || !d.categoria_id}>
              Crea articolo
            </Button>
          </Group>
        </Stack>
      </Paper>
    </>
  );
}

/** Finestra per un prezzo nuovo della voce o di una variante. */
function FinestraPrezzo({
  articolo,
  riga,
  aperta,
  chiudi,
}: {
  articolo: ArticoloDettaglio;
  riga: PrezzoArticolo | null;
  aperta: boolean;
  chiudi: () => void;
}) {
  const qc = useQueryClient();
  const [valore, setValore] = useState<string | null>(null);
  const [tipo, setTipo] = useState("pezzo");
  const [importo, setImporto] = useState<string | number>("");
  const [minimo, setMinimo] = useState<string | number>("");
  const [consigliato, setConsigliato] = useState<string | number>("");
  const [fonte, setFonte] = useState("");
  const [dal, setDal] = useState<string | null>(null);

  useEffect(() => {
    if (!aperta) return;
    setValore(riga?.valore_id ?? null);
    setTipo(riga?.tipo ?? "pezzo");
    setImporto(riga ? Number(riga.importo) : "");
    setMinimo(riga?.minimo_mq ?? riga?.minimo_ml ?? (riga?.tipo === "formula" ? riga.minimo_quantita : null) ?? "");
    setConsigliato(riga?.importo_consigliato ? Number(riga.importo_consigliato) : "");
    setFonte(riga?.fonte_consigliato ?? "");
    setDal(null);
  }, [aperta, riga]);

  // Varianti divise per gruppo: il nome del gruppo non va davanti alla variante (Mattia, 17/12/2026).
  const varianti = articolo.opzioni.map((o) => ({ group: o.nome, items: o.valori.map((v) => ({ value: v.id, label: v.nome })) }));
  const salva = useMutation({
    mutationFn: () =>
      nuovoPrezzo(articolo.id, {
        valore_id: riga ? riga.valore_id : valore,
        tipo,
        importo: String(importo || 0),
        minimo: testoONull(minimo),
        importo_consigliato: testoONull(consigliato),
        fonte_consigliato: testoONull(fonte),
        valido_dal: dal,
        larghezza_fino_mm: riga?.larghezza_fino_mm ?? null,
        altezza_fino_mm: riga?.altezza_fino_mm ?? null,
        larghezza_da_mm: riga?.larghezza_da_mm ?? null,
      }),
    onSuccess: (a) => {
      qc.setQueryData(["configuratore", "articolo", a.id], a);
      qc.invalidateQueries({ queryKey: ["configuratore", "prodotto"] });
      avvisaOk(dal ? `Prezzo salvato: vale dal ${formattaData(dal)}` : "Prezzo salvato: vale da oggi");
      chiudi();
    },
    onError: avvisaErrore,
  });
  const tipi = !riga || tipoSemplice(riga.tipo) ? TIPI_CALCOLO : [{ value: riga.tipo, label: nomeTipo(riga.tipo) }];
  return (
    <Modal opened={aperta} onClose={chiudi} title={riga ? "Cambia prezzo" : "Prezzo per una variante"} size="lg">
      <Stack>
        {riga ? (
          <Text fw={600}>
            {riga.valore_id ? riga.valore_nome : "Prezzo della voce"}
            {riga.larghezza_fino_mm ? ` · fino a ${riga.larghezza_fino_mm} × ${riga.altezza_fino_mm} mm` : ""}
          </Text>
        ) : (
          <Select label="Variante" data={varianti} value={valore} onChange={setValore} searchable required />
        )}
        <SimpleGrid cols={2}>
          <Select label="Tipo di calcolo" data={tipi} value={tipo} allowDeselect={false} onChange={(v) => setTipo(v ?? tipo)} />
          <NumberInput label="Prezzo nostro" suffix={tipo === "maggiorazione_percentuale" ? " %" : " €"} min={0} decimalScale={2}
            decimalSeparator="," thousandSeparator="." value={importo} onChange={setImporto} />
          {(tipo === "mq" || tipo === "ml_larghezza" || tipo === "formula") && (
            <NumberInput label={tipo === "mq" ? "Minimo fatturato (m²)" : tipo === "ml_larghezza" ? "Minimo fatturato (m)" : "Quantità minima"}
              min={0} decimalScale={3} decimalSeparator="," value={minimo} onChange={setMinimo} />
          )}
          <DateInput label="Vale dal" description="Vuoto = da oggi" valueFormat="DD/MM/YYYY" clearable minDate={new Date()} value={dal}
            onChange={setDal} />
          <NumberInput label="Prezzo consigliato" description="Solo confronto, non va al preventivo" suffix=" €" min={0} decimalScale={2}
            decimalSeparator="," thousandSeparator="." value={consigliato} onChange={setConsigliato} />
          <TextInput label="Fonte del consigliato" placeholder="Prezzario, fattura, sito, data" value={fonte}
            onChange={(e) => setFonte(e.currentTarget.value)} />
        </SimpleGrid>
        <Text size="sm" c="dimmed">
          Il prezzo di oggi resta nel listino {articolo.listino_codice ?? ""}: quello nuovo vale dalla data indicata e le configurazioni già
          salvate tengono il loro prezzo.
        </Text>
        <Group justify="flex-end">
          <Button variant="default" onClick={chiudi}>
            Annulla
          </Button>
          <Button onClick={() => salva.mutate()} loading={salva.isPending} disabled={importo === "" || (!riga && !valore)}>
            Salva prezzo
          </Button>
        </Group>
      </Stack>
    </Modal>
  );
}

const minimoRiga = (p: PrezzoArticolo) =>
  p.minimo_mq ? `${Number(p.minimo_mq).toLocaleString("it-IT")} m²` : p.minimo_ml ? `${Number(p.minimo_ml).toLocaleString("it-IT")} m`
    : p.minimo_quantita ? Number(p.minimo_quantita).toLocaleString("it-IT") : "—";

/** Prezzi in vigore oggi della voce e delle varianti (R.4). */
function PrezziArticolo({ articolo, amministratore }: { articolo: ArticoloDettaglio; amministratore: boolean }) {
  const [filtro, setFiltro] = useState("");
  const [riga, setRiga] = useState<PrezzoArticolo | null>(null);
  const [aperta, setAperta] = useState(false);
  const f = filtro.trim().toLowerCase();
  const righe = articolo.prezzi.filter(
    (p) => !f || `${p.opzione_nome ?? "prezzo della voce"} ${p.valore_nome ?? ""}`.toLowerCase().includes(f),
  );
  const apri = (r: PrezzoArticolo | null) => {
    setRiga(r);
    setAperta(true);
  };
  return (
    <Paper withBorder p="md">
      <Group justify="space-between" mb="sm">
        <Title order={4}>Prezzi {articolo.listino_codice ? `· listino ${articolo.listino_codice}` : ""}</Title>
        <Group gap="xs">
          <TextInput placeholder="Filtra per variante" value={filtro} onChange={(e) => setFiltro(e.currentTarget.value)} w={220} />
          {amministratore && articolo.opzioni.length > 0 && (
            <Button variant="default" onClick={() => apri(null)}>
              Prezzo per una variante
            </Button>
          )}
        </Group>
      </Group>
      <Table striped fz="sm">
        <Table.Thead>
          <Table.Tr>
            <Table.Th>Voce o variante</Table.Th>
            <Table.Th>Tipo di calcolo</Table.Th>
            <Table.Th ta="right">Prezzo nostro</Table.Th>
            <Table.Th ta="right">Consigliato</Table.Th>
            <Table.Th>Minimo</Table.Th>
            <Table.Th>Vale dal</Table.Th>
            {amministratore && <Table.Th />}
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {righe.slice(0, MAX_RIGHE_PREZZI).map((p) => (
            <Table.Tr key={p.id}>
              <Table.Td>
                {p.valore_id ? p.valore_nome : <Text span fw={600}>Prezzo della voce</Text>}
                {p.larghezza_fino_mm ? <Text span c="dimmed"> · fino a {p.larghezza_fino_mm} × {p.altezza_fino_mm} mm</Text> : null}
                {p.larghezza_da_mm ? <Text span c="dimmed"> · oltre {p.larghezza_da_mm} mm</Text> : null}
              </Table.Td>
              <Table.Td>
                {nomeTipo(p.tipo)}
                {p.formula_quantita ? <Text span c="dimmed"> ({p.formula_quantita})</Text> : null}
              </Table.Td>
              <Table.Td ta="right">{p.tipo === "maggiorazione_percentuale" ? `${Number(p.importo)}%` : euro(p.importo)}</Table.Td>
              <Table.Td ta="right" title={p.fonte_consigliato ?? undefined}>
                {p.importo_consigliato ? euro(p.importo_consigliato) : <Text span c="dimmed">= listino</Text>}
              </Table.Td>
              <Table.Td>{minimoRiga(p)}</Table.Td>
              <Table.Td>{p.valido_dal ? formattaData(p.valido_dal) : "inizio listino"}</Table.Td>
              {amministratore && (
                <Table.Td>
                  <Button size="compact-xs" variant="light" onClick={() => apri(p)}>
                    Cambia
                  </Button>
                </Table.Td>
              )}
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
      {righe.length > MAX_RIGHE_PREZZI && (
        <Text size="sm" c="dimmed" mt="xs">
          Mostrate {MAX_RIGHE_PREZZI} righe su {righe.length}: usa il filtro per trovare le altre.
        </Text>
      )}
      {righe.length === 0 && (
        <Text size="sm" c="dimmed" mt="xs">
          Nessun prezzo in vigore.
        </Text>
      )}
      <FinestraPrezzo articolo={articolo} riga={riga} aperta={aperta} chiudi={() => setAperta(false)} />
    </Paper>
  );
}

/** Scheda di un articolo esistente. */
export function SchedaArticolo() {
  const { id = "" } = useParams();
  const naviga = useNavigate();
  const qc = useQueryClient();
  const amministratore = useAmministratore();
  const { data: articolo, isLoading } = useQuery({ queryKey: ["configuratore", "articolo", id], queryFn: () => leggiArticolo(id) });
  const [d, setD] = useState<DatiArticolo>(VUOTO);
  const [modificato, setModificato] = useState(false);
  const [copia, setCopia] = useState<{ codice: string; nome: string } | null>(null);

  useEffect(() => {
    if (articolo) {
      setD(daArticolo(articolo));
      setModificato(false);
    }
  }, [articolo]);

  const aggiorna = (a: ArticoloDettaglio, messaggio: string) => {
    qc.setQueryData(["configuratore", "articolo", a.id], a);
    qc.invalidateQueries({ queryKey: ["configuratore", "articoli"] });
    qc.invalidateQueries({ queryKey: ["configuratore", "prodotti"] });
    avvisaOk(messaggio);
  };
  const salva = useMutation({ mutationFn: () => modificaArticolo(id, d), onSuccess: (a) => aggiorna(a, "Articolo salvato"), onError: avvisaErrore });
  const archivia = useMutation({
    mutationFn: () => (articolo?.stato === "archiviato" ? ripristinaArticolo(id) : archiviaArticolo(id)),
    onSuccess: (a) => aggiorna(a, a.stato === "archiviato" ? "Articolo archiviato" : "Articolo ripristinato"),
    onError: avvisaErrore,
  });
  const duplica = useMutation({
    mutationFn: () => duplicaArticolo(id, copia?.codice ?? "", copia?.nome || null),
    onSuccess: (a) => {
      aggiorna(a, "Articolo duplicato");
      setCopia(null);
      naviga(`/configuratore/articoli/${a.id}`);
    },
    onError: avvisaErrore,
  });

  if (isLoading || !articolo) return <Text>{isLoading ? "Caricamento…" : "Articolo non trovato"}</Text>;
  return (
    <>
      <Group justify="space-between" mb="md">
        <Group gap="sm">
          <Title order={2}>{articolo.nome}</Title>
          <Text c="dimmed">{articolo.codice_esterno ?? articolo.codice}</Text>
          {articolo.stato === "archiviato" && <Badge color="gray">Archiviato</Badge>}
        </Group>
        <Group gap="xs">
          <Button variant="default" component={Link} to="/configuratore/articoli">
            Articoli
          </Button>
          {amministratore && (
            <>
              <Button variant="default" onClick={() => setCopia({ codice: "", nome: `${articolo.nome} (copia)` })}>
                Duplica
              </Button>
              <Button variant="default" color={articolo.stato === "archiviato" ? undefined : "red"} loading={archivia.isPending}
                onClick={() => archivia.mutate()}>
                {articolo.stato === "archiviato" ? "Ripristina" : "Archivia"}
              </Button>
              <Button onClick={() => salva.mutate()} loading={salva.isPending} disabled={!modificato || !d.nome.trim()}>
                Salva
              </Button>
            </>
          )}
        </Group>
      </Group>
      <Stack>
        <Paper withBorder p="md">
          <CampiArticolo
            d={d}
            setD={(x) => {
              setD(x);
              setModificato(true);
            }}
            solaLettura={!amministratore}
          />
        </Paper>
        <PrezziArticolo articolo={articolo} amministratore={amministratore} />
      </Stack>
      <Modal opened={copia !== null} onClose={() => setCopia(null)} title="Duplica articolo">
        <Stack>
          <Text size="sm">Si copiano campi, gruppi di varianti, regole e prezzi in vigore oggi.</Text>
          <TextInput label="Codice del nuovo articolo" required value={copia?.codice ?? ""}
            onChange={(e) => setCopia({ codice: e.currentTarget.value.toUpperCase(), nome: copia?.nome ?? "" })} />
          <TextInput label="Nome breve" value={copia?.nome ?? ""} onChange={(e) => setCopia({ codice: copia?.codice ?? "", nome: e.currentTarget.value })} />
          <Group justify="flex-end">
            <Button onClick={() => duplica.mutate()} loading={duplica.isPending} disabled={!copia?.codice.trim()}>
              Duplica
            </Button>
          </Group>
        </Stack>
      </Modal>
    </>
  );
}
