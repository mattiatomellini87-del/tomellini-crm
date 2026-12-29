// Configurazioni dei prodotti (spec 03, §4.1, §4.4 e Allegato C): elenco e percorso guidato "Configura".
import { Fragment, useEffect, useMemo, useState } from "react";
import {
  Alert,
  Badge,
  Button,
  Card,
  Checkbox,
  CloseButton,
  Divider,
  ColorSwatch,
  Group,
  Loader,
  Menu,
  Modal,
  MultiSelect,
  NumberInput,
  SegmentedControl,
  Select,
  Stack,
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
import { immagineSvg } from "../../core/disegni";
import { Pagina, Scorre } from "../../core/Pagina";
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
  isFissa,
  leggiConfigurazione,
  leggiProdotto,
  modificaConfigurazione,
  numero,
  nuovaVersione,
  validaFuoriStandard,
  type Anta,
  type ParapettoInfo,
  type PortoneInfo,
  type PortaInfo,
  type VarianteDisegno,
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
import { FonteBreve, RiepilogoComposizione, RigaComposizione, totaleConMontaggio } from "./Consigliato";
import classi from "./Configura.module.css";
import layout from "./configura.module.css";

const PER_PAGINA = 50;

const euro = (v: string | null | undefined) => {
  const n = numero(v);
  return n === null ? "—" : formattaEuro(n);
};
const mm = (n: number) => new Intl.NumberFormat("it-IT").format(n);

/** Persiana del listino con ante diverse sui due lati (1 anta, 1 e mezza, 3 ante): come persiane.py (Allegato W). */
function persianaConLato(nome: string): boolean {
  const n = nome.toUpperCase();
  if (!n.includes("PERSIAN")) return false;
  const numero = Number(/(\d)\s+ANT/.exec(n)?.[1] ?? 2);
  return numero === 1 || numero === 3;
}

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
    <Pagina
      titolo={<Title order={2}>Configuratore</Title>}
      azioni={
        <>
          <Button variant="default" component={Link} to="/configuratore/articoli">
            Articoli
          </Button>
          {amministratore && (
            <Button variant="default" component={Link} to="/configuratore/catalogo">
              Catalogo e listini
            </Button>
          )}
          <Button component={Link} to="/configuratore/nuova">
            Nuova configurazione
          </Button>
        </>
      }
    >
      <Group align="flex-end">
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

      <Scorre>
        <Table highlightOnHover stickyHeader>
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
        {elenco.length === 0 && !isFetching && (
          <Text c="dimmed" ta="center" mt="lg">
            Nessuna configurazione. Crea la prima con "Nuova configurazione".
          </Text>
        )}
      </Scorre>
      <Group justify="center">
        <Button variant="default" disabled={pagina === 0} onClick={() => setPagina(pagina - 1)}>
          Precedenti
        </Button>
        <Button variant="default" disabled={elenco.length < PER_PAGINA} onClick={() => setPagina(pagina + 1)}>
          Successive
        </Button>
      </Group>
    </Pagina>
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
// USO lo decide il Tipo (finestra o porta-finestra) nella colonna di sinistra (Allegato O).
const SPECIALI = new Set(["TIPOLOGIA", "APERTURA", "USO", "FINITURA", "COLORE_INTERNO", "COLORE_ESTERNO", "COLORE_ALTRO"]);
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
// Gli articoli del listino Tomellini (Allegato P) non hanno tipi: si sceglie direttamente la voce.
const tipiDi = (p: Prodotto) => (p.tipi?.length ? p.tipi : p.codice_esterno ? [] : TIPI_BASE);

/** Ante di un articolo del listino Tomellini dal suo nome: "2 ante" → 2, "fissa" → fissa. */
/** Ante iniziali di una porta (Allegato T): con 2 ante cerniere ai lati e la seconda semifissa. */
function antePorta(porta: PortaInfo): Anta[] {
  const apertura: AperturaAnta =
    porta.tipo === "battente" ? "battente" : porta.tipo === "libro" || porta.tipo === "soffietto" ? "libro" : porta.tipo === "rototraslante" ? "rototraslante" : "scorrevole";
  if (porta.ante === 2)
    return [
      { larghezza_mm: null, apertura, lato: "sinistra", semifissa: false },
      { larghezza_mm: null, apertura, lato: "destra", semifissa: apertura === "battente" },
    ];
  return [{ larghezza_mm: null, apertura, lato: "sinistra" }];
}

/** Ante iniziali di parapetti e cancelli (Allegato X): inclinato = verso in cui sale, cancello = 2 ante battenti. */
function anteParapetto(p: ParapettoInfo): Anta[] {
  if (p.inclinato) return [{ larghezza_mm: null, apertura: "fissa", lato: "destra" }];
  if (p.tipo === "cancello_carraio" || p.tipo === "cancello_pedonale")
    return [
      { larghezza_mm: null, apertura: "battente", lato: "sinistra" },
      { larghezza_mm: null, apertura: "battente", lato: "destra" },
    ];
  return [];
}

/** Ante iniziali di portoni e serrande (Allegato AD, lati visti dall'esterno): porta pedonale a sinistra,
 * scorrevole verso sinistra, motore della porta rapida a destra, battente a tirare (2 ante: principale a destra). */
function antePortone(p: PortoneInfo): Anta[] {
  if (p.scelta === "porta_pedonale") return [{ larghezza_mm: null, apertura: "fissa", lato: "sinistra" }];
  if (p.scelta === "verso") return [{ larghezza_mm: null, apertura: "scorrevole", lato: "sinistra" }];
  if (p.scelta === "lato_motore") return [{ larghezza_mm: null, apertura: "fissa", lato: "destra" }];
  if (p.scelta === "battente")
    return p.ante === 2
      ? [
          { larghezza_mm: null, apertura: "battente", lato: "sinistra", semifissa: true },
          { larghezza_mm: null, apertura: "battente", lato: "destra", semifissa: false },
        ]
      : [{ larghezza_mm: null, apertura: "battente", lato: "sinistra" }];
  return [];
}

/** Scelte di apertura di un'anta della porta (Allegato T, T.3), vista dal lato da cui si tira. */
function sceltePorta(porta: PortaInfo, anta: Anta): { etichetta: string; apertura: AperturaAnta; lato: Lato | null }[] {
  if (porta.tipo === "battente") {
    const lati: Lato[] = porta.ante === 2 ? [anta.lato ?? "sinistra"] : ["sinistra", "destra"];
    return (["battente", "battente_esterna"] as AperturaAnta[]).flatMap((apertura) =>
      lati.map((lato) => ({
        etichetta: `${apertura === "battente" ? "A tirare" : "A spingere"}${porta.ante === 2 ? "" : `, cerniere a ${lato}`}`,
        apertura,
        lato,
      })),
    );
  }
  const apertura = anta.apertura;
  return (["sinistra", "destra"] as Lato[]).map((lato) => ({ etichetta: `Si apre verso ${lato}`, apertura, lato }));
}

function anteDaNome(nome: string): Anta[] {
  const n = Number(/(\d)\s*ant[ae]\b/i.exec(nome)?.[1] ?? 0);
  if (!n && /\bfiss[oa]\b/i.test(nome)) return anteDaTipologia("FISSO", undefined);
  return anteDaTipologia(`ANTE_${n || 1}`, "BATTENTE");
}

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
  const fisso = ante.length === 1 && isFissa(ante[0].apertura);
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
    // Allegato V: valori già scelti (es. serratura di sicurezza nelle porte), che si possono togliere.
    for (const c of o.valori_proposti ?? [])
      if (o.valori.some((v) => v.codice === c) && !scelte[o.codice].includes(c)) scelte[o.codice] = [...scelte[o.codice], c];
  }
  return scelte;
}

/** Cambio di voce: le varianti già scelte che la nuova voce ha; per le altre la scelta di base. Una variante di base
 *  che c'era anche nella voce di prima e non era scelta (es. smaltimento tolto) resta tolta. */
function tieniScelte(p: ProdottoDettaglio, base: Scelte, prima: Scelte, conosciute: string[]): Scelte {
  const scelte: Scelte = {};
  for (const o of p.opzioni) {
    const tenute = (prima[o.codice] ?? []).filter((c) => o.valori.some((v) => v.codice === c));
    if (tenute.length) scelte[o.codice] = tenute;
    else scelte[o.codice] = conosciute.includes(o.codice) && !o.obbligatoria ? [] : (base[o.codice] ?? []);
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
  // Allegato Q (16/12/2026): per i prodotti senza l'opzione APERTURA, cioè gli articoli del listino Tomellini.
  { etichetta: "Fissa nel telaio", apertura: "fissa_telaio", lato: null },
  { etichetta: "Porta a spingere, cerniere a sinistra", apertura: "battente_esterna", lato: "sinistra" },
  { etichetta: "Porta a spingere, cerniere a destra", apertura: "battente_esterna", lato: "destra" },
  { etichetta: "Ribalta, maniglia in basso", apertura: "ribalta_maniglia_basso", lato: null },
  { etichetta: "Ribalta, maniglia a sinistra", apertura: "ribalta_maniglia_sinistra", lato: null },
  { etichetta: "Ribalta, maniglia a destra", apertura: "ribalta_maniglia_destra", lato: null },
  { etichetta: "Scorrevole, apre verso sinistra", apertura: "scorrevole", lato: "sinistra" },
  { etichetta: "Scorrevole, apre verso destra", apertura: "scorrevole", lato: "destra" },
  { etichetta: "Alzante scorrevole, apre verso sinistra", apertura: "alzante_scorrevole", lato: "sinistra" },
  { etichetta: "Alzante scorrevole, apre verso destra", apertura: "alzante_scorrevole", lato: "destra" },
  { etichetta: "Traslante, apre verso sinistra", apertura: "traslante", lato: "sinistra" },
  { etichetta: "Traslante, apre verso destra", apertura: "traslante", lato: "destra" },
  { etichetta: "Bilico orizzontale", apertura: "bilico_orizzontale", lato: null },
  { etichetta: "Bilico verticale", apertura: "bilico_verticale", lato: null },
];

/** Riquadro del disegno nel viewBox dell'SVG (le quote e i complementi lo allargano). */
function riquadroSvg(svg: string, larghezza: number, altezza: number) {
  const m = /viewBox="([-\d.]+) ([-\d.]+) ([\d.]+) ([\d.]+)"/.exec(svg);
  if (m) return { x: Number(m[1]), y: Number(m[2]), w: Number(m[3]), h: Number(m[4]) };
  const margine = Math.max(larghezza, altezza) * 0.04;
  return { x: -margine, y: -margine, w: larghezza + 2.5 * margine, h: altezza + 2.5 * margine };
}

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
  const vista_ = riquadroSvg(svg, larghezza, altezza);
  const larghezzaVista = vista_.w;
  const altezzaVista = vista_.h;
  const larghezze = ante.map((a) => a.larghezza_mm ?? larghezza / ante.length);
  const totale = larghezze.reduce((x, y) => x + y, 0) || larghezza;
  const scala = (larghezza - 2 * TELAIO_MM) / totale;
  // Dall'esterno le ante sono specchiate: la prima a sinistra è l'ultima vista dall'interno.
  const ordine = vista === "interno" ? ante.map((_, i) => i) : ante.map((_, i) => ante.length - 1 - i);
  let x = TELAIO_MM;
  const zone = ordine.map((i) => {
    const w = larghezze[i] * scala;
    const zona = { indice: i, left: ((x - vista_.x) / larghezzaVista) * 100, width: (w / larghezzaVista) * 100 };
    x += w;
    return zona;
  });
  const top = ((TELAIO_MM - vista_.y) / altezzaVista) * 100;
  const height = ((altezza - 2 * TELAIO_MM) / altezzaVista) * 100;

  return (
    <div style={{ position: "relative", width: "100%", maxWidth: (altezzaMassima * larghezzaVista) / altezzaVista, margin: "0 auto" }}>
      <img src={immagineSvg(svg)} alt={`Disegno della finestra, vista ${vista}`} style={{ width: "100%", display: "block" }} />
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

/** Traversi e inglesine di ogni anta: solo disegno, il prezzo non cambia (Allegato Q). */
function TraversiInglesine({
  ante,
  disabilitato,
  onCambia,
}: {
  ante: Anta[];
  disabilitato: boolean;
  onCambia: (indice: number, modifica: Partial<Anta>) => void;
}) {
  return (
    <Card withBorder mt="md">
      <Text fw={600} size="sm">
        Traversi e inglesine
      </Text>
      <Text size="xs" c="dimmed" mb="xs">
        Solo nel disegno: il prezzo delle inglesine resta la variante del listino.
      </Text>
      <Stack gap="xs">
        {ante.map((a, i) => (
          <Group key={i} gap="xs" grow align="flex-end" wrap="nowrap">
            <TextInput
              key={(a.traversi_mm ?? []).join(",")}
              size="xs"
              label={`Anta ${i + 1}: traversi (mm dal basso)`}
              placeholder="es. 900"
              disabled={disabilitato}
              defaultValue={(a.traversi_mm ?? []).join(", ")}
              onBlur={(e) => {
                const valori = e.currentTarget.value
                  .split(/[,;\s]+/)
                  .map((x) => Number(x.replace(/\./g, "")))
                  .filter((x) => Number.isInteger(x) && x > 0)
                  .slice(0, 4);
                onCambia(i, { traversi_mm: valori });
              }}
            />
            <NumberInput
              size="xs"
              label="Inglesine righe"
              min={0}
              max={10}
              allowDecimal={false}
              disabled={disabilitato}
              value={a.inglesine_righe ?? 0}
              onChange={(v) => onCambia(i, { inglesine_righe: Number(v) || 0 })}
            />
            <NumberInput
              size="xs"
              label="colonne"
              min={0}
              max={10}
              allowDecimal={false}
              disabled={disabilitato}
              value={a.inglesine_colonne ?? 0}
              onChange={(v) => onCambia(i, { inglesine_colonne: Number(v) || 0 })}
            />
          </Group>
        ))}
        {ante.some((a) => a.apertura === "battente" || a.apertura === "battente_esterna") && (
          <Group gap="md">
            {ante.map((a, i) =>
              a.apertura === "battente" || a.apertura === "battente_esterna" ? (
                <Switch
                  key={i}
                  size="xs"
                  label={`Antipanico anta ${i + 1}`}
                  disabled={disabilitato}
                  checked={!!a.antipanico}
                  onChange={(e) => onCambia(i, { antipanico: e.currentTarget.checked })}
                />
              ) : null,
            )}
          </Group>
        )}
      </Stack>
    </Card>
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
      <Button color="green" onClick={() => setAperta(true)}>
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
            <Button color="green" disabled={!nota.trim()} loading={valida.isPending} onClick={() => valida.mutate()}>
              Valida
            </Button>
          </Group>
        </Stack>
      </Modal>
    </>
  );
}

/** Maggiorazione della scelta, es. "+35 € a pezzo" (Mattia, 12/12/2026). */
function Maggiorazione({ testo }: { testo: string | null | undefined }) {
  if (!testo) return <Text span size="xs" c="dimmed">—</Text>;
  return (
    <Text span size="xs" fw={600}>
      {testo}
    </Text>
  );
}

/** Tendina con il campione di colore accanto al nome. */
function opzioneConCampione(o: Opzione) {
  const valori = new Map(o.valori.map((v) => [v.codice, v]));
  return ({ option }: { option: { value: string; label: string } }) => {
    const v = valori.get(option.value);
    return (
      <Group gap="xs" wrap="nowrap">
        {v && (
          <ColorSwatch color={v.colore_hex ?? "#ffffff"} size={16} radius="xs" withShadow>
            {!v.colore_hex && <Text size="9px">{v.codice === "COME_SERRAMENTO" ? "=" : "?"}</Text>}
          </ColorSwatch>
        )}
        <Text size="sm">{option.label}</Text>
      </Group>
    );
  };
}

/** Il controllo di una variante nella tabella (Allegato O): tendina, scelta multipla o testo. */
function SceltaVariante({
  opzione,
  scelte,
  testi,
  setScelte,
  setTesti,
  disabilitato,
  apri,
  chiudiDopoScelta,
}: {
  opzione: Opzione;
  scelte: Scelte;
  testi: Testi;
  setScelte: (s: Scelte) => void;
  setTesti: (t: Testi) => void;
  disabilitato: boolean;
  /** Menu già aperto quando la riga compare (Allegato P.6, 17/12/2026). */
  apri?: boolean;
  /** Scelta multipla che si chiude alla prima scelta (tapparella: poi si apre il colore, Allegato P.7). */
  chiudiDopoScelta?: boolean;
}) {
  const o = opzione;
  const [aperto, setAperto] = useState(!!apri);
  const menu = { dropdownOpened: aperto, onDropdownOpen: () => setAperto(true), onDropdownClose: () => setAperto(false) };
  const data = o.valori.map((v) => ({ value: v.codice, label: v.nome }));
  if (o.tipo === "scelta_singola") {
    const colori = o.valori.some((v) => v.colore_hex);
    const scelto = o.valori.find((v) => v.codice === scelte[o.codice]?.[0]);
    return (
      <Select
        size="xs"
        aria-label={o.nome}
        data={data}
        value={scelte[o.codice]?.[0] ?? null}
        onChange={(v) => setScelte({ ...scelte, [o.codice]: v ? [v] : [] })}
        disabled={disabilitato}
        clearable={!o.obbligatoria}
        allowDeselect={!o.obbligatoria}
        placeholder="Scegli…"
        {...menu}
        renderOption={colori ? opzioneConCampione(o) : undefined}
        leftSection={colori && scelto ? <ColorSwatch color={scelto.colore_hex ?? "#ffffff"} size={14} radius="xs" withShadow /> : undefined}
        comboboxProps={{ withinPortal: true }}
      />
    );
  }
  if (o.tipo === "scelta_multipla")
    return (
      <MultiSelect
        size="xs"
        aria-label={o.nome}
        data={data}
        value={scelte[o.codice] ?? []}
        onChange={(v) => {
          if (chiudiDopoScelta) setAperto(false);
          setScelte({ ...scelte, [o.codice]: v });
        }}
        disabled={disabilitato}
        placeholder={(scelte[o.codice] ?? []).length ? undefined : "Nessuno"}
        {...menu}
        comboboxProps={{ withinPortal: true }}
      />
    );
  return (
    <TextInput
      size="xs"
      aria-label={o.nome}
      disabled={disabilitato}
      inputMode={o.tipo === "numero" ? "decimal" : undefined}
      value={testi[o.codice] ?? ""}
      onChange={(e) => setTesti({ ...testi, [o.codice]: e.currentTarget.value })}
    />
  );
}

/** Maggiorazione della scelta fatta, per la colonna della tabella. */
function maggiorazioneDi(o: Opzione, scelte: Scelte): string | null {
  const testi = (scelte[o.codice] ?? []).map((c) => o.valori.find((v) => v.codice === c)?.maggiorazione).filter((x): x is string => !!x);
  return testi.length ? testi.join(" · ") : null;
}

/** Una riga della tabella delle varianti. */
function RigaVariante({
  nome,
  obbligatoria,
  aiuto,
  rientrata,
  maggiorazione,
  onRimuovi,
  children,
}: {
  nome: string;
  obbligatoria?: boolean;
  aiuto?: string | null;
  rientrata?: boolean;
  maggiorazione?: string | null;
  /** Se c'è, la riga ha la × per togliere il gruppo (Allegato P.6). */
  onRimuovi?: () => void;
  children: React.ReactNode;
}) {
  return (
    <Table.Tr>
      <Table.Td pl={rientrata ? "xl" : undefined} style={{ verticalAlign: "middle" }}>
        <Text size="sm" fw={rientrata ? 400 : 500} title={aiuto ?? undefined}>
          {rientrata && "↳ "}
          {nome}
          {obbligatoria && (
            <Text span c="red">
              {" "}
              *
            </Text>
          )}
        </Text>
      </Table.Td>
      <Table.Td>
        {onRimuovi ? (
          <Group gap={4} wrap="nowrap">
            <div style={{ flex: 1, minWidth: 0 }}>{children}</div>
            <CloseButton size="sm" aria-label={`Togli ${nome}`} title="Togli questa variante" onClick={onRimuovi} />
          </Group>
        ) : (
          children
        )}
      </Table.Td>
      <Table.Td ta="right">
        <Maggiorazione testo={maggiorazione} />
      </Table.Td>
    </Table.Tr>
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
  const { data: tuttiProdotti = [] } = useQuery({ queryKey: ["configuratore", "prodotti"], queryFn: elencoProdotti });
  // Con il listino Tomellini caricato si vedono solo i suoi articoli (Allegato P); una configurazione salvata
  // con un prodotto di prima si apre lo stesso.
  const listinoTomellini = tuttiProdotti.some((p) => p.codice_esterno);
  const prodotti = listinoTomellini ? tuttiProdotti.filter((p) => p.codice_esterno || p.id === salvata?.prodotto_id) : tuttiProdotti;
  const { data: categorie = [] } = useQuery({ queryKey: ["configuratore", "categorie"], queryFn: elencoCategorie });

  const [prodottoId, setProdottoId] = useState<string | null>(null);
  const [tipo, setTipo] = useState<string | null>(null);
  const [materiale, setMateriale] = useState<string | null>(null);
  const [quantita, setQuantita] = useState<number | string>(1);
  const [larghezza, setLarghezza] = useState<number | string>(1200);
  const [altezza, setAltezza] = useState<number | string>(1400);
  const [ante, setAnte] = useState<Anta[]>([{ larghezza_mm: null, apertura: "battente", lato: "sinistra" }]);
  // Allegato U: ante e cerniere dell'inferriata scelta come variante del serramento.
  const [variantiDisegno, setVariantiDisegno] = useState<Record<string, VarianteDisegno>>({});
  const [divisione, setDivisione] = useState(false);
  const [sopraluceMm, setSopraluceMm] = useState<number | string>(400);
  const [scelte, setScelte] = useState<Scelte>({});
  // Gruppi facoltativi aggiunti dalla riga "Selezionare..." (Allegato P.6).
  const [aggiunti, setAggiunti] = useState<string[]>([]);
  // Menu da aprire da solo: la riga appena aggiunta, il colore della tapparella, la Voce dopo il Gruppo.
  const [daAprire, setDaAprire] = useState<string | null>(null);
  const [vociAperte, setVociAperte] = useState(false);
  const [testi, setTesti] = useState<Testi>({});
  const [stessoColore, setStessoColore] = useState(true);
  const [pronto, setPronto] = useState(false);
  // Opzioni e tipo di disegno della voce di prima, per il cambio di voce su una configurazione salvata.
  const [conosciute, setConosciute] = useState<string[]>([]);
  const [eraFormaPropria, setEraFormaPropria] = useState(false);
  const [vista, setVista] = useState<"interno" | "esterno">("interno");

  // Con un solo prodotto in catalogo lo si sceglie subito.
  // In bozza Gruppo e Voce si cambiano anche dopo il salvataggio (22/12/2026): vale la voce scelta qui; cambiato il
  // Gruppo e non ancora la Voce, non c'è nessuna voce.
  const idProdotto = prodottoId ?? (materiale ? null : salvata?.prodotto_id) ?? (!id && prodotti.length === 1 ? prodotti[0].id : null);
  const { data: prodotto } = useQuery({
    queryKey: ["configuratore", "prodotto", idProdotto],
    queryFn: () => leggiProdotto(idProdotto!),
    enabled: !!idProdotto,
  });
  const modificabile = !salvata || salvata.stato === "bozza";
  // Disegno della finestra e ante solo per i serramenti (Allegato S); senza prodotto il riquadro resta come guida.
  const conDisegno = prodotto?.con_disegno !== false;
  // Porte (Allegato T): ante e tipo dal nome della voce, si sceglie solo il verso.
  const porta = prodotto?.porta ?? null;
  // Inferriata da sola (Allegato U): si scelgono solo ante e cerniere; porte e inferriate hanno un disegno proprio.
  const inferriata = prodotto?.inferriata ?? null;
  // Zanzariera da sola (Allegato Y): solo le orizzontali hanno ante (1 o 2) e lato del cassonetto.
  const zanzariera = prodotto?.zanzariera ?? null;
  const zanzarieraOrizzontale = zanzariera?.tipo === "orizzontale";
  // Tapparella da sola (Allegato Z): si sceglie solo il lato del comando, visto dall'interno.
  const tapparella = prodotto?.tapparella ?? null;
  // Parapetti, recinzione e cancelli (Allegato X): si sceglie solo "sale verso" (inclinati) o l'apertura (carraio).
  const parapetto = prodotto?.parapetto ?? null;
  // Persiana da sola (Allegato AB): si sceglie solo il lato persiana, se le ante sono diverse sui due lati.
  const persiana = prodotto?.persiana ?? null;
  // Portoni e serrande (Allegato AD): porta pedonale, verso di scorrimento, lato motore o apertura del battente.
  const portone = prodotto?.portone ?? null;
  const formaPropria = !!porta || !!inferriata || !!parapetto || !!tapparella || !!zanzariera || !!persiana || !!portone;
  const carraio = parapetto?.tipo === "cancello_carraio";
  const cancello = carraio || parapetto?.tipo === "cancello_pedonale";

  // Riempie la schermata: valori predefiniti per una nuova, valori salvati per una esistente.
  useEffect(() => {
    if (!prodotto) return;
    setAggiunti([]);
    setDaAprire(null);
    if (salvata && salvata.prodotto_id === prodotto.id) {
      const s = scelteDaConfigurazione(prodotto, salvata);
      setScelte(s.scelte);
      setTesti(s.testi);
      setQuantita(numero(salvata.quantita) ?? 1);
      setLarghezza(salvata.larghezza_mm);
      setAltezza(salvata.altezza_mm);
      setAnte(salvata.ante.length ? salvata.ante : anteDaTipologia(s.scelte.TIPOLOGIA?.[0], s.scelte.APERTURA?.[0]));
      setDivisione(salvata.ante.length > 0 && new Set(salvata.ante.map((a) => a.larghezza_mm)).size > 1);
      if (salvata.altezza_sopraluce_mm) setSopraluceMm(salvata.altezza_sopraluce_mm);
      setVariantiDisegno(salvata.varianti_disegno ?? {});
      setTipo(tipoDa(prodotto, s.scelte));
      const est = s.scelte.COLORE_ESTERNO?.[0];
      setStessoColore(!est || est === s.scelte.COLORE_INTERNO?.[0]);
      setConosciute(prodotto.opzioni.map((o) => o.codice));
      setEraFormaPropria(formaPropria);
    } else {
      const base = sceltePredefinite(prodotto);
      // Cambio di voce su una configurazione salvata: misure e quantità restano, le varianti dove la nuova voce le ha.
      const s = salvata ? tieniScelte(prodotto, base, scelte, conosciute) : base;
      setVariantiDisegno({});
      const anteIniziali = prodotto.portone
        ? antePortone(prodotto.portone)
        : prodotto.parapetto
        ? anteParapetto(prodotto.parapetto)
        : prodotto.porta
        ? antePorta(prodotto.porta)
        : prodotto.inferriata
          ? prodotto.inferriata.apribile
            ? [
                { larghezza_mm: null, apertura: "battente" as AperturaAnta, lato: "sinistra" as Lato },
                { larghezza_mm: null, apertura: "battente" as AperturaAnta, lato: "destra" as Lato },
              ]
            : [{ larghezza_mm: null, apertura: "fissa" as AperturaAnta, lato: null }]
        : prodotto.zanzariera
          ? prodotto.zanzariera.tipo === "orizzontale"
            ? [{ larghezza_mm: null, apertura: "scorrevole" as AperturaAnta, lato: "sinistra" as Lato }]
            : [{ larghezza_mm: null, apertura: "fissa" as AperturaAnta, lato: null }]
          : prodotto.tapparella
            ? [{ larghezza_mm: null, apertura: "fissa" as AperturaAnta, lato: "destra" as Lato }]
          : prodotto.persiana
            ? [{ larghezza_mm: null, apertura: "fissa" as AperturaAnta, lato: prodotto.persiana.con_lato ? ("sinistra" as Lato) : null }]
        : prodotto.codice_esterno
          ? anteDaNome(prodotto.nome)
          : anteDaTipologia(s.TIPOLOGIA?.[0], s.APERTURA?.[0]);
      const t = conTipo(tipo, s, anteIniziali, prodotto);
      setScelte(t.scelte);
      if (salvata) {
        // Stesso numero di ante apribili: restano aperture e lati già scelti.
        const stesse =
          prodotto.con_disegno !== false && !formaPropria && !eraFormaPropria && ante.length === t.ante.length &&
          ante.every((a, i) => isFissa(a.apertura) === isFissa(t.ante[i].apertura));
        if (!stesse) {
          setAnte(t.ante);
          setDivisione(false);
        }
        setTesti(Object.fromEntries(Object.entries(testi).filter(([c]) => prodotto.opzioni.some((o) => o.codice === c))));
        setConosciute(prodotto.opzioni.map((o) => o.codice));
        setEraFormaPropria(formaPropria);
        setPronto(true);
        return;
      }
      setTesti({});
      setAnte(t.ante);
      // Una porta parte da misure da porta (Allegato J).
      if (prodotto.tipi?.length === 1 && prodotto.tipi[0] === "PORTA") {
        setLarghezza(1000);
        setAltezza(2200);
      }
      // Porte del listino (Allegato T): misure da porta, 900 o 1400 × 2100.
      if (prodotto.porta) {
        setLarghezza(prodotto.porta.ante === 2 ? 1400 : 900);
        setAltezza(2100);
      }
      // Persiane da sole (Allegato AB): 1000 × 1400, le porte finestre 1000 × 2200.
      if (prodotto.persiana) {
        setLarghezza(1000);
        setAltezza(/porta\s*finestra/i.test(prodotto.nome) ? 2200 : 1400);
      }
      // Portoni (Allegato AD): 3000 × 2500, il battente a 1 anta 1200 × 2200.
      if (prodotto.portone) {
        const unaAnta = prodotto.portone.tipo === "battente" && prodotto.portone.ante === 1;
        setLarghezza(unaAnta ? 1200 : 3000);
        setAltezza(unaAnta ? 2200 : 2500);
      }
      // Parapetti (Allegato X): altezza dal nome; cancelli 1500 × 1800 (pedonale) o 4000 × 1800 (carraio).
      if (prodotto.parapetto) {
        if (prodotto.parapetto.tipo === "cancello_carraio") setLarghezza(4000);
        else if (prodotto.parapetto.tipo === "cancello_pedonale") setLarghezza(1500);
        setAltezza(prodotto.parapetto.altezza_mm);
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
      // Fuori dai serramenti niente ante (Allegato S): il backend le ignorerebbe comunque.
      ante: prodotto.con_disegno === false ? [] : ante.map((a) => ({ ...a, larghezza_mm: divisione ? a.larghezza_mm : null })),
      altezza_sopraluce_mm: conSopraluce ? Number(sopraluceMm) || null : null,
      varianti_disegno: variantiDisegno,
    };
  }, [prodotto, pronto, larghezza, altezza, quantita, scelteInviate, testi, ante, divisione, conSopraluce, sopraluceMm, variantiDisegno]);
  const [datiStabili] = useDebouncedValue(dati, 300);

  // Prezzo, controlli e disegno si aggiornano a ogni scelta (spec 03, §4.1 e Allegato C, C.1).
  const { data: calcolo, isFetching: calcolando } = useQuery({
    queryKey: ["configuratore", "anteprima", datiStabili],
    queryFn: () => anteprima(datiStabili!),
    enabled: !!datiStabili,
    placeholderData: keepPreviousData,
  });

  const aggiorna = () => qc.invalidateQueries({ queryKey: ["configuratore"] });
  const registra = () => (salvata ? modificaConfigurazione(salvata.id, dati!) : creaConfigurazione(dati!));
  // "Aggiungi al preventivo" registra da solo (22/12/2026): prima, senza "Registra", le modifiche si perdevano.
  const aggiungi = useMutation({
    mutationFn: async () => (modificabile ? await registra() : salvata!),
    onSuccess: (c) => {
      aggiorna();
      naviga(urlRitorno(ritorno!, c.id));
    },
    onError: avvisaErrore,
  });
  const salva = useMutation({
    mutationFn: registra,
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
      naviga(`/configuratore/configurazioni/${c.id}${coda}`);
    },
    onError: avvisaErrore,
  });

  if (erroreSalvata) return <Alert color="red">{(erroreSalvata as Error).message}</Alert>;
  if (id && !salvata) return <Loader />;

  const materiali = categorie.filter((c) => prodotti.some((p) => p.categoria_id === c.id));
  // Listino Tomellini: gruppi in ordine alfabetico (Allegato P.6).
  if (listinoTomellini) materiali.sort((a, b) => a.nome.localeCompare(b.nome, "it"));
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
  // Gruppo senza tipi (listino Tomellini): si sceglie subito la voce.
  const conTipi = !materialeScelto || prodottiDelMateriale.some((p) => tipiDi(p).length > 0);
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
    setMateriale(materialeScelto);
    setProdottoId(adatti.length === 1 ? adatti[0].id : null);
  };
  const bloccante = calcolo?.validazione.bloccante ?? false;
  const prezzo = calcolo?.prezzo;
  const disabilitato = !modificabile;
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
  const tuttoFisso = ante.length > 0 && ante.every((a) => isFissa(a.apertura));
  const opzioniDelPasso = (p: string, solo?: (codice: string) => boolean) =>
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
      .filter((o) => o.codice !== "POSA_MONOBLOCCO" || (conTapparella(scelte) && scelte.CASSONETTO?.[0] === "MONOBLOCCO"));
  /** Righe della tabella per le varianti di un passaggio; le domande figlie vanno rientrate sotto la principale. */
  const righe = (p: string, solo?: (codice: string) => boolean) => {
    const visibili = opzioniDelPasso(p, solo);
    const figlie = new Set(Object.values(SOTTO_DOMANDE).flat());
    const riga = (o: Opzione, rientrata = false) => (
      <RigaVariante key={o.id} nome={o.nome} obbligatoria={o.obbligatoria} aiuto={o.aiuto} rientrata={rientrata} maggiorazione={maggiorazioneDi(o, scelte)}>
        <SceltaVariante opzione={o} scelte={scelte} testi={testi} setScelte={impostaScelte} setTesti={setTesti} disabilitato={disabilitato} />
      </RigaVariante>
    );
    return visibili.flatMap((o) =>
      figlie.has(o.codice) ? [] : [riga(o), ...visibili.filter((x) => (SOTTO_DOMANDE[o.codice] ?? []).includes(x.codice)).map((x) => riga(x, true))],
    );
  };

  /** Listino Tomellini (Allegato P.6): gruppi obbligatori e già scelti (profili, vetri, pannelli, colore, poi alfabetico), poi "Selezionare..." per aggiungerne. */
  const righeTomellini = () => {
    const alfabetico = (a: Opzione, b: Opzione) => a.nome.localeCompare(b.nome, "it");
    // Ordine delle righe (P.6, Mattia 18/12): profili, vetri, pannelli, colore, poi gli altri gruppi in ordine alfabetico.
    const PRIMI = [
      ["TOM_PROFILI_NEW", "TOM_PROFI_LEGNO_NEW", "TOM_PROFILI_PVC_NEW", "TOM_PROFILI_ACCIAIO", "TOM_PROFILO_REI", "TOM_PROFILO_PERSIAN"],
      ["TOM_VETRI"],
      ["TOM_PANNELLI_NEW"],
      ["TOM_TINTA_NEW", "TOM_TINTA_SCURI_NEW"],
    ];
    const posto = (o: Opzione) => {
      const i = PRIMI.findIndex((g) => g.includes(o.codice));
      return i < 0 ? PRIMI.length : i;
    };
    const ordinate = (a: Opzione, b: Opzione) => posto(a) - posto(b) || alfabetico(a, b);
    // Il colore della tapparella (Allegato P.7) non è un gruppo: sta sotto la tapparella.
    const COLORE_TAPP = ["COLORE_TAPPARELLA", "COLORE_TAPPARELLA_RAL"];
    // Profilo e tinta della persiana (Allegato P.11): su un serramento stanno sotto la persiana, non tra i gruppi.
    const SOTTO_PERSIANA = ["TOM_PROFILO_PERSIAN", "TOM_TINTA_SCURI_NEW"];
    // Smaltimento (Allegato P.12): una casella in fondo, non un gruppo da aggiungere.
    const CASELLE = ["TOM_SMALTIMENTO"];
    const conFigliPersiana = opzioni.has("TOM_PERSIANE_NEW");
    const tutte = ["prodotto", "misure", "apertura", "colori", "vetri_accessori"]
      .flatMap((p) => opzioniDelPasso(p))
      .filter((o) => !COLORE_TAPP.includes(o.codice) && !CASELLE.includes(o.codice))
      .filter((o) => !(conFigliPersiana && SOTTO_PERSIANA.includes(o.codice)))
      .sort(ordinate);
    // Persiana da sola (Allegato AB): il profilo porta il prezzo ed è obbligatorio.
    const obbligatoriaQui = (o: Opzione) => o.obbligatoria || (!!persiana && o.codice === "TOM_PROFILO_PERSIAN");
    const usata = (o: Opzione) => obbligatoriaQui(o) || aggiunti.includes(o.codice) || (scelte[o.codice] ?? []).length > 0 || !!testi[o.codice];
    const mostrate = tutte.filter(usata);
    const libere = tutte.filter((o) => !usata(o));
    const conTapp = (x: Scelte) => (x.TOM_TAPPARELLE ?? []).length > 0;
    const conPersiana = (x: Scelte) => conFigliPersiana && (x.TOM_PERSIANE_NEW ?? []).length > 0;
    const conProfiloPersiana = (x: Scelte) => (x.TOM_PROFILO_PERSIAN ?? []).length > 0;
    /** Scelta una tapparella si apre il menu del colore; senza tapparella il colore si toglie. */
    const scegli = (nuove: Scelte) => {
      if (conTapp(nuove) && !conTapp(scelte)) setDaAprire("COLORE_TAPPARELLA");
      // Scelta la persiana si apre il profilo, scelto il profilo si apre la tinta; senza persiana si tolgono.
      if (conPersiana(nuove) && !conPersiana(scelte) && !conProfiloPersiana(nuove)) setDaAprire("TOM_PROFILO_PERSIAN");
      if (conPersiana(nuove) && conProfiloPersiana(nuove) && !conProfiloPersiana(scelte) && !(nuove.TOM_TINTA_SCURI_NEW ?? []).length)
        setDaAprire("TOM_TINTA_SCURI_NEW");
      if (conFigliPersiana && !conPersiana(nuove)) {
        const { TOM_PROFILO_PERSIAN: _p, TOM_TINTA_SCURI_NEW: _t, ...resto } = nuove;
        nuove = resto;
      }
      if (!conTapp(nuove)) {
        const { COLORE_TAPPARELLA: _c, ...resto } = nuove;
        nuove = resto;
      }
      // Il codice RAL serve solo con "Altro RAL".
      if (testi.COLORE_TAPPARELLA_RAL && nuove.COLORE_TAPPARELLA?.[0] !== "ALTRO") {
        const { COLORE_TAPPARELLA_RAL: _r, ...altri } = testi;
        setTesti(altri);
      }
      impostaScelte(nuove);
    };
    const togli = (o: Opzione) => {
      const { [o.codice]: _s, ...resto } = scelte;
      const { [o.codice]: _t, ...altriTesti } = testi;
      setAggiunti(aggiunti.filter((c) => c !== o.codice));
      setTesti(altriTesti);
      scegli(resto);
    };
    const riga = (o: Opzione, rientrata = false, obbligatoria = o.obbligatoria) => (
      <RigaVariante
        key={o.id}
        nome={o.nome}
        obbligatoria={obbligatoria}
        aiuto={o.aiuto}
        rientrata={rientrata}
        // Nel listino Tomellini la variante ha il suo prezzo, non un sovrapprezzo: niente "+" (Allegato P.9).
        maggiorazione={maggiorazioneDi(o, scelte)?.replace(/(^|· )\+/g, "$1")}
        onRimuovi={!rientrata && !obbligatoria && !disabilitato ? () => togli(o) : undefined}
      >
        <SceltaVariante opzione={o} scelte={scelte} testi={testi} setScelte={scegli} setTesti={setTesti} disabilitato={disabilitato} apri={daAprire === o.codice} chiudiDopoScelta={o.codice === "TOM_TAPPARELLE"} />
      </RigaVariante>
    );
    const colore = opzioni.get("COLORE_TAPPARELLA");
    const ral = opzioni.get("COLORE_TAPPARELLA_RAL");
    const profiloPersiana = conFigliPersiana ? opzioni.get("TOM_PROFILO_PERSIAN") : undefined;
    const tintaPersiana = conFigliPersiana ? opzioni.get("TOM_TINTA_SCURI_NEW") : undefined;
    /** Inferriata scelta nel serramento (Allegato U): ante e cerniere in righe rientrate sotto la variante. */
    const righeInferriata = (o: Opzione) => {
      const scelto = o.valori.find((v) => v.codice === scelte[o.codice]?.[0]);
      if (!scelto || !/apribil/i.test(scelto.nome)) return [];
      const v = variantiDisegno[o.codice] ?? {};
      const nAnte = v.ante ?? (Number(larghezza) > 1000 ? 2 : 1);
      const cambia = (modifica: VarianteDisegno) =>
        setVariantiDisegno({ ...variantiDisegno, [o.codice]: { ante: nAnte, lato: v.lato ?? null, ...modifica } });
      return [
        <RigaVariante key="inferriata-ante" nome="Ante inferriata" rientrata>
          <SegmentedControl
            size="xs"
            disabled={disabilitato}
            value={String(nAnte)}
            onChange={(x) => cambia({ ante: Number(x) })}
            data={[
              { value: "1", label: "1 anta" },
              { value: "2", label: "2 ante" },
            ]}
          />
        </RigaVariante>,
        ...(nAnte === 1
          ? [
              <RigaVariante key="inferriata-lato" nome="Cerniere inferriata" aiuto="Viste dall'esterno" rientrata>
                <SegmentedControl
                  size="xs"
                  disabled={disabilitato}
                  value={v.lato ?? "sinistra"}
                  onChange={(x) => cambia({ lato: x as Lato })}
                  data={[
                    { value: "sinistra", label: "Sinistra" },
                    { value: "destra", label: "Destra" },
                  ]}
                />
              </RigaVariante>,
            ]
          : []),
      ];
    };
    /** Zanzariera orizzontale scelta nel serramento (Allegato Y): ante e lato del cassonetto, righe rientrate. */
    const righeZanzariera = (o: Opzione) => {
      const scelto = o.valori.find((v) => (scelte[o.codice] ?? []).includes(v.codice));
      if (!scelto || !/orizzont/i.test(scelto.nome)) return [];
      const v = variantiDisegno[o.codice] ?? {};
      const nAnte = v.ante ?? (Number(larghezza) > 1600 ? 2 : 1);
      const cambia = (modifica: VarianteDisegno) =>
        setVariantiDisegno({ ...variantiDisegno, [o.codice]: { ante: nAnte, lato: v.lato ?? null, ...modifica } });
      return [
        <RigaVariante key="zanzariera-ante" nome="Ante zanzariera" rientrata>
          <SegmentedControl
            size="xs"
            disabled={disabilitato}
            value={String(nAnte)}
            onChange={(x) => cambia({ ante: Number(x) })}
            data={[
              { value: "1", label: "1 anta" },
              { value: "2", label: "2 ante, chiusura al centro" },
            ]}
          />
        </RigaVariante>,
        ...(nAnte === 1
          ? [
              <RigaVariante key="zanzariera-lato" nome="Cassonetto zanzariera" aiuto="Visto dall'esterno" rientrata>
                <SegmentedControl
                  size="xs"
                  disabled={disabilitato}
                  value={v.lato ?? "sinistra"}
                  onChange={(x) => cambia({ lato: x as Lato })}
                  data={[
                    { value: "sinistra", label: "Sinistra" },
                    { value: "destra", label: "Destra" },
                  ]}
                />
              </RigaVariante>,
            ]
          : []),
      ];
    };
    /** Tapparella nel serramento (Allegato Z): con un telo scelto, il lato del comando in una riga rientrata. */
    const righeTapparella = (o: Opzione) => {
      if (!conDisegno || formaPropria) return [];
      const teli = o.valori.filter((v) => (scelte[o.codice] ?? []).includes(v.codice) && /^\s*tapparella/i.test(v.nome));
      if (!teli.length) return [];
      const v = variantiDisegno[o.codice] ?? {};
      return [
        <RigaVariante key="tapparella-lato" nome="Lato comando" aiuto="Cinghia o motore, visto dall'interno" rientrata>
          <SegmentedControl
            size="xs"
            disabled={disabilitato}
            value={v.lato ?? "destra"}
            onChange={(x) => setVariantiDisegno({ ...variantiDisegno, [o.codice]: { lato: x as Lato } })}
            data={[
              { value: "sinistra", label: "Sinistra" },
              { value: "destra", label: "Destra" },
            ]}
          />
        </RigaVariante>,
      ];
    };
    /** Persiana nel serramento con ante diverse per lato (Allegato W): da che parte stanno quelle in più. */
    const righePersiana = (o: Opzione) => {
      const scelto = o.valori.find((v) => v.codice === scelte[o.codice]?.[0]);
      if (!scelto || !persianaConLato(scelto.nome)) return [];
      const v = variantiDisegno[o.codice] ?? {};
      return [
        <RigaVariante key="persiana-lato" nome="Lato persiana" aiuto="Dove stanno le ante in più, visto dall'esterno" rientrata>
          <SegmentedControl
            size="xs"
            disabled={disabilitato}
            value={v.lato ?? "sinistra"}
            onChange={(x) => setVariantiDisegno({ ...variantiDisegno, [o.codice]: { lato: x as Lato } })}
            data={[
              { value: "sinistra", label: "Sinistra" },
              { value: "destra", label: "Destra" },
            ]}
          />
        </RigaVariante>,
      ];
    };
    return [
      ...mostrate.flatMap((o) => [
        riga(o, false, obbligatoriaQui(o)),
        ...(o.codice === "TOM_INFERRIATE_NEW" ? righeInferriata(o) : []),
        ...(o.codice === "TOM_ZANZARIERE_NEW" ? righeZanzariera(o) : []),
        ...(o.codice === "TOM_PERSIANE_NEW" ? righePersiana(o) : []),
        ...(o.codice === "TOM_PERSIANE_NEW" && conPersiana(scelte)
          ? [
              ...(profiloPersiana ? [riga(profiloPersiana, true, true)] : []),
              ...(tintaPersiana && (conProfiloPersiana(scelte) || (scelte.TOM_TINTA_SCURI_NEW ?? []).length > 0) ? [riga(tintaPersiana, true, true)] : []),
            ]
          : []),
        ...(o.codice === "TOM_TAPPARELLE" && conTapp(scelte) && colore
          ? [riga(colore, true), ...(ral && scelte.COLORE_TAPPARELLA?.[0] === "ALTRO" ? [riga(ral, true)] : [])]
          : []),
        ...(o.codice === "TOM_TAPPARELLE" ? righeTapparella(o) : []),
      ]),
      ...CASELLE.flatMap((codice) => {
        const o = opzioni.get(codice);
        const valore = o?.valori[0];
        if (!o || !valore) return [];
        const spuntata = (scelte[codice] ?? []).includes(valore.codice);
        return [
          <RigaVariante key={o.id} nome={o.nome} maggiorazione={spuntata ? maggiorazioneDi(o, scelte)?.replace(/(^|· )\+/g, "$1") : null}>
            <Checkbox
              size="sm"
              aria-label={o.nome}
              label={spuntata ? "Compreso" : "Non compreso"}
              disabled={disabilitato}
              checked={spuntata}
              onChange={(e) => scegli({ ...scelte, [codice]: e.currentTarget.checked ? [valore.codice] : [] })}
            />
          </RigaVariante>,
        ];
      }),
      libere.length > 0 && !disabilitato ? (
        <RigaVariante key="aggiungi-gruppo" nome="Aggiungi variante">
          <Select
            size="xs"
            aria-label="Aggiungi variante"
            placeholder="Selezionare..."
            searchable
            data={libere.map((o) => ({ value: o.codice, label: o.nome }))}
            value={null}
            onChange={(v) => {
              if (!v) return;
              setAggiunti([...aggiunti, v]);
              setDaAprire(v);
            }}
            comboboxProps={{ withinPortal: true }}
          />
        </RigaVariante>
      ) : null,
    ];
  };

  const sommaAnte = ante.reduce((s, a) => s + (a.larghezza_mm ?? 0), 0);
  const aggiornaAnta = (i: number, modifica: Partial<Anta>) => setAnte(ante.map((a, j) => (j === i ? { ...a, ...modifica } : a)));
  const chiaveAnta = (a: Anta) => `${a.apertura}|${a.lato ?? ""}`;
  const scelteAnta = SCELTE_ANTA.filter((x) => apertureAmmesse.includes(x.apertura));
  const finitura = opzioni.get("FINITURA");
  const bicoloreMaggiorazione = finitura?.valori.find((v) => v.codice === `${finituraBase}${SUFFISSO_BICOLORE}`)?.maggiorazione;
  const sezione = (titolo: string) => (
    <Table.Tr key={`sez-${titolo}`}>
      <Table.Td colSpan={3} bg="gray.0" py={4}>
        <Text size="xs" fw={700} c="dimmed">
          {titolo}
        </Text>
      </Table.Td>
    </Table.Tr>
  );
  const indietro = ritorno ?? "/configuratore";
  // Prezzo consigliato accanto a quello di listino (Allegato P).
  const conStime = !!prezzo?.prezzo_totale_consigliato;
  const differenza = (() => {
    const l = numero(prezzo?.prezzo_totale);
    return l && conStime ? ((totaleConMontaggio(prezzo?.prezzo_totale_consigliato, prezzo?.montaggio_medio) - l) / l) * 100 : null;
  })();

  return (
    <Pagina
      titolo={
        <>
          <Title order={2}>{salvata ? `${salvata.codice} · v${salvata.versione}` : "Nuovo articolo"}</Title>
          {salvata && (
            <Badge color={STATI[salvata.stato].colore} variant="outline">
              {STATI[salvata.stato].nome}
            </Badge>
          )}
          {salvata && (
            <Badge color={ESITI[salvata.esito_tecnico].colore} variant="light" title="Esito del controllo salvato">
              {ESITI[salvata.esito_tecnico].nome}
            </Badge>
          )}
          {ritorno && (
            <Text size="xs" c="dimmed">
              per il preventivo
            </Text>
          )}
        </>
      }
      azioni={
        <>
          {calcolando && <Loader size="xs" />}
          <Text size="md" fw={700} mr="sm">
            Totale {euro(prezzo?.prezzo_totale)}
          </Text>
          {modificabile && (
            <Button disabled={!dati || bloccante || calcolando} loading={salva.isPending || aggiungi.isPending} onClick={() => salva.mutate()}>
              Registra
            </Button>
          )}
          {ritorno && (
            <Button
              color="green"
              disabled={modificabile && (!dati || bloccante || calcolando || salva.isPending)}
              loading={aggiungi.isPending}
              onClick={() => aggiungi.mutate()}
            >
              Aggiungi al preventivo
            </Button>
          )}
          {salvata && !modificabile && (
            <Button loading={versione.isPending} onClick={() => versione.mutate()}>
              Nuova versione
            </Button>
          )}
          <Button variant="default" component={Link} to={indietro}>
            {ritorno ? "Annulla e torna al preventivo" : "Annulla"}
          </Button>
          {ritorno && amministratore && (
            <Button variant="default" component={Link} to="/configuratore">
              Elenco
            </Button>
          )}
        </>
      }
    >
      {salvata && !modificabile && (
        <Alert color="blue" p={4}>
          Questa configurazione è già usata in un preventivo e non si modifica. Per cambiarla crea una nuova versione.
        </Alert>
      )}

      <div className={layout.colonne}>
        {/* A sinistra l'articolo: voce, misure e disegno (Allegato O.1). */}
        <div className={layout.colonna}>
          <Card padding="xs" withBorder>
            <Stack gap="xs">
              <Select
                size="xs"
                label={listinoTomellini ? "Gruppo" : "Materiale"}
                searchable
                data={materiali.map((c) => ({ value: c.id, label: listinoTomellini ? c.nome : nomeMateriale(c.nome) }))}
                value={materialeScelto}
                disabled={disabilitato}
                allowDeselect={false}
                onChange={(v) => {
                  setMateriale(v);
                  setTipo(null);
                  setProdottoId(null);
                  setPronto(false);
                  // Listino Tomellini: scelto il Gruppo si apre subito il menu Voce (Allegato P.6).
                  if (listinoTomellini) setTimeout(() => setVociAperte(true), 0);
                }}
              />
              {!conTipi && (
                <Select
                  size="xs"
                  label="Voce"
                  searchable
                  data={prodottiDelMateriale.map((p) => ({ value: p.id, label: p.nome }))}
                  value={idProdotto}
                  disabled={disabilitato || !materialeScelto}
                  allowDeselect={false}
                  dropdownOpened={vociAperte}
                  onDropdownOpen={() => setVociAperte(true)}
                  onDropdownClose={() => setVociAperte(false)}
                  onChange={(v) => {
                    setPronto(false);
                    setProdottoId(v);
                  }}
                />
              )}
              {conTipi && (
              <Group grow align="flex-start" gap="xs">
                <Select
                  size="xs"
                  label="Tipo"
                  data={TIPI.filter((t) => prodottiDelMateriale.some((p) => tipiDi(p).includes(t.value)))}
                  value={tipoScelto}
                  disabled={disabilitato || !materialeScelto}
                  allowDeselect={false}
                  onChange={(v) => v && sceltaTipo(v)}
                />
                <Select
                  size="xs"
                  label="Profilo"
                  data={prodottiDelMateriale.filter((p) => !tipoScelto || tipiDi(p).includes(tipoScelto)).map((p) => ({ value: p.id, label: p.nome }))}
                  value={idProdotto}
                  disabled={disabilitato || !tipoScelto}
                  allowDeselect={false}
                  onChange={(v) => {
                    setPronto(false);
                    setProdottoId(v);
                  }}
                />
              </Group>
              )}
              {prodotto && (
                <Text size="xs" c="dimmed">
                  {[prodotto.sistema && `Sistema ${prodotto.sistema}`, prodotto.altezza_max_mm && `altezza fino a ${mm(prodotto.altezza_max_mm)} mm`, prodotto.peso_anta_max_kg && `anta fino a ${Number(prodotto.peso_anta_max_kg)} kg`]
                    .filter(Boolean)
                    .join(" · ")}
                </Text>
              )}
              {prodotto && pronto && (
                <>
                  <Divider />
                  {conDisegno && !formaPropria && (
                  <div>
                    <Text size="xs" fw={500} mb={4}>
                      Numero di ante
                    </Text>
                    <SegmentedControl
                      size="xs"
                      fullWidth
                      disabled={disabilitato || tipoScelto === "FISSO"}
                      value={String(ante.length)}
                      onChange={(v) => setAnte(cambiaNumeroAnte(ante, Number(v)))}
                      data={numeriAnte.map((n) => ({ value: n, label: n === "1" ? "1 anta" : `${n} ante` }))}
                    />
                  </div>
                  )}
                  <Group grow align="flex-start" gap="xs">
                    <NumberInput
                      size="xs"
                      label={parapetto && !cancello ? "Lunghezza mm" : "Larghezza mm"}
                      description={prodotto.larghezza_max_mm ? `max ${mm(prodotto.larghezza_max_mm)}` : undefined}
                      min={1}
                      disabled={disabilitato}
                      value={larghezza}
                      onChange={setLarghezza}
                      thousandSeparator="."
                      decimalSeparator=","
                      allowDecimal={false}
                    />
                    <NumberInput
                      size="xs"
                      label="Altezza mm"
                      description={prodotto.altezza_max_mm ? `max ${mm(prodotto.altezza_max_mm)}` : undefined}
                      min={1}
                      disabled={disabilitato}
                      value={altezza}
                      onChange={setAltezza}
                      thousandSeparator="."
                      decimalSeparator=","
                      allowDecimal={false}
                    />
                    <NumberInput
                      size="xs"
                      label={`Qtà (${prodotto.unita_misura ?? "pz"})`}
                      min={1}
                      disabled={disabilitato}
                      value={quantita}
                      onChange={setQuantita}
                      decimalSeparator=","
                    />
                  </Group>
                  {ante.length > 1 && !formaPropria && (
                    <Switch
                      size="xs"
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
                  )}
                  {ante.length > 1 && divisione && (
                    <>
                      <Group grow gap="xs">
                        {ante.map((a, i) => (
                          <NumberInput
                            key={i}
                            size="xs"
                            label={`Anta ${i + 1}`}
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
                        Somma {mm(sommaAnte)} su {mm(Number(larghezza) || 0)} mm, viste dall'interno da sinistra.
                      </Text>
                    </>
                  )}
                  {conSopraluce && (
                    <NumberInput
                      size="xs"
                      label="Altezza sopraluce o sottoluce (mm)"
                      description="Compresa nell'altezza totale"
                      min={1}
                      disabled={disabilitato}
                      value={sopraluceMm}
                      onChange={setSopraluceMm}
                      thousandSeparator="."
                      decimalSeparator=","
                      allowDecimal={false}
                    />
                  )}
                </>
              )}
            </Stack>
          </Card>
          {conDisegno && (
            <Card padding="xs" withBorder>
              <Group justify="space-between" mb="xs">
                <Text fw={600} size="sm">
                  Disegno
                </Text>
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
                    altezzaMassima={300}
                    disabilitato={!modificabile || formaPropria}
                    onScegli={(i, apertura, lato) => aggiornaAnta(i, { apertura, lato })}
                  />
                  {/* Trasmittanza termica Uw (Allegato AA). */}
                  {calcolo.uw ? (
                    <Text size="sm" ta="center" mt={4}>
                      Trasmittanza Uw <b>{Number(calcolo.uw).toLocaleString("it-IT", { minimumFractionDigits: 2 })} W/m²K</b>
                    </Text>
                  ) : calcolo.uw_nota ? (
                    <Text size="xs" c="dimmed" ta="center" mt={4}>
                      {calcolo.uw_nota}
                    </Text>
                  ) : null}
                </>
              ) : (
                <Text c="dimmed" size="sm">
                  Scegli materiale, tipo e profilo.
                </Text>
              )}
            </Card>
          )}
          {calcolo && conDisegno && !formaPropria && ante.length > 0 && <TraversiInglesine ante={ante} disabilitato={disabilitato} onCambia={aggiornaAnta} />}
        </div>

        {/* Al centro le varianti, a destra prezzo, controlli e descrizione. */}
        <div className={layout.colonna}>
          {prodotto && pronto && (
            <Card withBorder p={0} style={{ flexShrink: 0 }}>
              <Table.ScrollContainer minWidth={420}>
                <Table verticalSpacing={1} striped={false} withRowBorders layout="fixed">
                  <Table.Thead bg="gray.0">
                    <Table.Tr>
                      <Table.Th w="28%">Variante</Table.Th>
                      <Table.Th>Scelta</Table.Th>
                      <Table.Th ta="right" w="22%">
                        {prodotto.codice_esterno ? "Prezzo" : "Maggiorazione"}
                      </Table.Th>
                    </Table.Tr>
                  </Table.Thead>
                  <Table.Tbody>
                    {!prodotto.codice_esterno && righe("prodotto")}
                    {!prodotto.codice_esterno && righe("misure")}
                    {conDisegno && (!parapetto || parapetto.inclinato || carraio) && (!portone || !!portone.scelta) && sezione("Apertura")}
                    {parapetto?.inclinato && (
                      <RigaVariante key="parapetto-sale" nome="Sale verso" aiuto="Vista di fronte">
                        <SegmentedControl
                          size="xs"
                          disabled={disabilitato}
                          value={ante[0]?.lato ?? "destra"}
                          onChange={(v) => setAnte([{ larghezza_mm: null, apertura: "fissa", lato: v as Lato }])}
                          data={[
                            { value: "sinistra", label: "Sinistra" },
                            { value: "destra", label: "Destra" },
                          ]}
                        />
                      </RigaVariante>
                    )}
                    {carraio && (
                      <RigaVariante key="cancello-apertura" nome="Apertura" aiuto="Vista dall'esterno">
                        <Select
                          size="xs"
                          aria-label="Apertura del cancello"
                          data={[
                            { value: "battente|", label: "2 ante battenti" },
                            { value: "scorrevole|sinistra", label: "Scorrevole verso sinistra" },
                            { value: "scorrevole|destra", label: "Scorrevole verso destra" },
                          ]}
                          value={ante.length === 1 && ante[0].apertura === "scorrevole" ? `scorrevole|${ante[0].lato ?? "destra"}` : "battente|"}
                          disabled={disabilitato}
                          allowDeselect={false}
                          onChange={(v) => {
                            if (!v) return;
                            const [apertura, lato] = v.split("|");
                            setAnte(
                              apertura === "scorrevole" ? [{ larghezza_mm: null, apertura: "scorrevole", lato: lato as Lato }] : anteParapetto(parapetto!),
                            );
                          }}
                          comboboxProps={{ withinPortal: true }}
                        />
                      </RigaVariante>
                    )}
                    {conDisegno &&
                      !formaPropria &&
                      ante.map((a, i) => (
                        <RigaVariante key={`anta-${i}`} nome={`Anta ${i + 1}`} aiuto="Vista dall'interno, da sinistra">
                          <Select
                            size="xs"
                            aria-label={`Apertura anta ${i + 1}`}
                            data={scelteAnta.map((x) => ({ value: `${x.apertura}|${x.lato ?? ""}`, label: x.etichetta }))}
                            value={chiaveAnta(a)}
                            disabled={disabilitato}
                            allowDeselect={false}
                            onChange={(v) => {
                              const x = scelteAnta.find((s) => `${s.apertura}|${s.lato ?? ""}` === v);
                              if (x) aggiornaAnta(i, { apertura: x.apertura, lato: x.lato });
                            }}
                            comboboxProps={{ withinPortal: true }}
                          />
                        </RigaVariante>
                      ))}
                    {inferriata?.apribile && (
                      <RigaVariante key="inferriata-ante" nome="Ante">
                        <SegmentedControl
                          size="xs"
                          disabled={disabilitato}
                          value={String(ante.length)}
                          onChange={(v) =>
                            setAnte(
                              v === "2"
                                ? [
                                    { larghezza_mm: null, apertura: "battente", lato: "sinistra" },
                                    { larghezza_mm: null, apertura: "battente", lato: "destra" },
                                  ]
                                : [{ larghezza_mm: null, apertura: "battente", lato: ante[0]?.lato ?? "sinistra" }],
                            )
                          }
                          data={[
                            { value: "1", label: "1 anta" },
                            { value: "2", label: "2 ante" },
                          ]}
                        />
                      </RigaVariante>
                    )}
                    {inferriata?.apribile && ante.length === 1 && (
                      <RigaVariante key="inferriata-lato" nome="Cerniere" aiuto="Viste dall'esterno">
                        <SegmentedControl
                          size="xs"
                          disabled={disabilitato}
                          value={ante[0].lato ?? "sinistra"}
                          onChange={(v) => aggiornaAnta(0, { lato: v as Lato })}
                          data={[
                            { value: "sinistra", label: "Sinistra" },
                            { value: "destra", label: "Destra" },
                          ]}
                        />
                      </RigaVariante>
                    )}
                    {zanzarieraOrizzontale && (
                      <RigaVariante key="zanzariera-ante" nome="Ante">
                        <SegmentedControl
                          size="xs"
                          disabled={disabilitato}
                          value={String(ante.length)}
                          onChange={(v) =>
                            setAnte(
                              v === "2"
                                ? [
                                    { larghezza_mm: null, apertura: "scorrevole", lato: "sinistra" },
                                    { larghezza_mm: null, apertura: "scorrevole", lato: "destra" },
                                  ]
                                : [{ larghezza_mm: null, apertura: "scorrevole", lato: ante[0]?.lato ?? "sinistra" }],
                            )
                          }
                          data={[
                            { value: "1", label: "1 anta" },
                            { value: "2", label: "2 ante, chiusura al centro" },
                          ]}
                        />
                      </RigaVariante>
                    )}
                    {zanzarieraOrizzontale && ante.length === 1 && (
                      <RigaVariante key="zanzariera-lato" nome="Cassonetto" aiuto="Visto dall'esterno">
                        <SegmentedControl
                          size="xs"
                          disabled={disabilitato}
                          value={ante[0].lato ?? "sinistra"}
                          onChange={(v) => aggiornaAnta(0, { lato: v as Lato })}
                          data={[
                            { value: "sinistra", label: "Sinistra" },
                            { value: "destra", label: "Destra" },
                          ]}
                        />
                      </RigaVariante>
                    )}
                    {persiana?.con_lato && (
                      <RigaVariante key="persiana-lato" nome="Lato persiana" aiuto="Dove stanno le ante in più, visto dall'esterno">
                        <SegmentedControl
                          size="xs"
                          disabled={disabilitato}
                          value={ante[0]?.lato ?? "sinistra"}
                          onChange={(v) => setAnte([{ larghezza_mm: null, apertura: "fissa", lato: v as Lato }])}
                          data={[
                            { value: "sinistra", label: "Sinistra" },
                            { value: "destra", label: "Destra" },
                          ]}
                        />
                      </RigaVariante>
                    )}
                    {portone?.scelta === "porta_pedonale" && (
                      <RigaVariante key="portone-porta" nome="Porta pedonale" aiuto="Vista dall'esterno">
                        <SegmentedControl
                          size="xs"
                          disabled={disabilitato}
                          value={ante[0]?.lato ?? "centro"}
                          onChange={(v) => setAnte([{ larghezza_mm: null, apertura: "fissa", lato: v === "centro" ? null : (v as Lato) }])}
                          data={[
                            { value: "sinistra", label: "Sinistra" },
                            { value: "centro", label: "Centro" },
                            { value: "destra", label: "Destra" },
                          ]}
                        />
                      </RigaVariante>
                    )}
                    {(portone?.scelta === "verso" || portone?.scelta === "lato_motore") && (
                      <RigaVariante key="portone-lato" nome={portone.scelta === "verso" ? "Scorre verso" : "Lato motore"} aiuto="Vista dall'esterno">
                        <SegmentedControl
                          size="xs"
                          disabled={disabilitato}
                          value={ante[0]?.lato ?? (portone.scelta === "verso" ? "sinistra" : "destra")}
                          onChange={(v) => setAnte([{ larghezza_mm: null, apertura: portone.scelta === "verso" ? "scorrevole" : "fissa", lato: v as Lato }])}
                          data={[
                            { value: "sinistra", label: "Sinistra" },
                            { value: "destra", label: "Destra" },
                          ]}
                        />
                      </RigaVariante>
                    )}
                    {portone?.scelta === "battente" && (
                      <RigaVariante key="portone-verso" nome="Si apre" aiuto="Verso l'interno = a tirare dall'esterno">
                        <SegmentedControl
                          size="xs"
                          disabled={disabilitato}
                          value={ante[0]?.apertura === "battente_esterna" ? "battente_esterna" : "battente"}
                          onChange={(v) => setAnte(ante.map((a) => ({ ...a, apertura: v as AperturaAnta })))}
                          data={[
                            { value: "battente", label: "Verso l'interno" },
                            { value: "battente_esterna", label: "Verso l'esterno" },
                          ]}
                        />
                      </RigaVariante>
                    )}
                    {portone?.scelta === "battente" && portone.ante === 1 && (
                      <RigaVariante key="portone-cerniere" nome="Cerniere" aiuto="Vista dall'esterno">
                        <SegmentedControl
                          size="xs"
                          disabled={disabilitato}
                          value={ante[0]?.lato ?? "sinistra"}
                          onChange={(v) => setAnte([{ ...ante[0], lato: v as Lato }])}
                          data={[
                            { value: "sinistra", label: "Sinistra" },
                            { value: "destra", label: "Destra" },
                          ]}
                        />
                      </RigaVariante>
                    )}
                    {tapparella && (
                      <RigaVariante key="tapparella-lato" nome="Lato comando" aiuto="Cinghia o motore, visto dall'interno">
                        <SegmentedControl
                          size="xs"
                          disabled={disabilitato}
                          value={ante[0]?.lato ?? "destra"}
                          onChange={(v) => setAnte([{ larghezza_mm: null, apertura: "fissa", lato: v as Lato }])}
                          data={[
                            { value: "sinistra", label: "Sinistra" },
                            { value: "destra", label: "Destra" },
                          ]}
                        />
                      </RigaVariante>
                    )}
                    {porta &&
                      (porta.ante === 2 && porta.tipo !== "battente" ? (
                        <RigaVariante key="porta-ante" nome="Ante">
                          <Text size="xs">Le due ante si aprono verso i lati</Text>
                        </RigaVariante>
                      ) : (
                        ante.map((a, i) => (
                          <RigaVariante key={`porta-${i}`} nome={porta.ante === 2 ? `Anta ${i + 1}` : "Apertura"} aiuto="Vista dal lato da cui si tira">
                            <Select
                              size="xs"
                              aria-label={`Apertura anta ${i + 1}`}
                              data={sceltePorta(porta, a).map((x) => ({ value: `${x.apertura}|${x.lato ?? ""}`, label: x.etichetta }))}
                              value={chiaveAnta(a)}
                              disabled={disabilitato}
                              allowDeselect={false}
                              onChange={(v) => {
                                const x = sceltePorta(porta, a).find((s) => `${s.apertura}|${s.lato ?? ""}` === v);
                                if (x) aggiornaAnta(i, { apertura: x.apertura, lato: x.lato });
                              }}
                              comboboxProps={{ withinPortal: true }}
                            />
                          </RigaVariante>
                        ))
                      ))}
                    {porta && porta.ante === 2 && porta.tipo === "battente" && (
                      <RigaVariante key="porta-principale" nome="Anta principale" aiuto="Con la maniglia; l'altra è semifissa">
                        <SegmentedControl
                          size="xs"
                          disabled={disabilitato}
                          value={ante[1]?.semifissa ? "1" : "2"}
                          onChange={(v) => setAnte(ante.map((a, k) => ({ ...a, semifissa: k !== Number(v) - 1 })))}
                          data={[
                            { value: "1", label: "Sinistra" },
                            { value: "2", label: "Destra" },
                          ]}
                        />
                      </RigaVariante>
                    )}
                    {prodotto.codice_esterno ? (
                      <>
                        {sezione("Varianti")}
                        {righeTomellini()}
                      </>
                    ) : (
                      <>
                        {righe("apertura")}
                        {(finitura || opzioni.get("COLORE_INTERNO") || opzioniDelPasso("colori").length > 0) && sezione("Colori")}
                        {finitura && (
                          <RigaVariante
                            nome="Finitura"
                            obbligatoria={finitura.obbligatoria}
                            maggiorazione={finitura.valori.find((v) => v.codice === finituraBase)?.maggiorazione}
                          >
                            <Select
                              size="xs"
                              aria-label="Finitura"
                              data={finitura.valori
                                .filter((v) => !monocolore(v.codice))
                                .map((v) => ({ value: v.codice, label: v.nome.replace(" monocolore", "") }))}
                              value={finituraBase}
                              disabled={disabilitato}
                              allowDeselect={false}
                              onChange={(v) => v && setScelte({ ...scelte, FINITURA: [v] })}
                              comboboxProps={{ withinPortal: true }}
                            />
                          </RigaVariante>
                        )}
                        {opzioni.get("COLORE_INTERNO") && (
                          <RigaVariante nome="Stesso colore dentro e fuori" maggiorazione={!stessoColore ? bicoloreMaggiorazione : null}>
                            <Switch
                              size="sm"
                              aria-label="Stesso colore dentro e fuori"
                              label={stessoColore ? "Sì" : `No${bicoloreMaggiorazione ? ` (bicolore ${bicoloreMaggiorazione})` : ""}`}
                              disabled={disabilitato}
                              checked={stessoColore}
                              onChange={(e) => setStessoColore(e.currentTarget.checked)}
                            />
                          </RigaVariante>
                        )}
                        {opzioni.get("COLORE_INTERNO") && (
                          <RigaVariante
                            nome={stessoColore ? "Colore" : "Colore interno"}
                            obbligatoria={opzioni.get("COLORE_INTERNO")!.obbligatoria}
                            maggiorazione={maggiorazioneDi(opzioni.get("COLORE_INTERNO")!, scelte)}
                          >
                            <SceltaVariante
                              opzione={opzioni.get("COLORE_INTERNO")!}
                              scelte={scelte}
                              testi={testi}
                              setScelte={setScelte}
                              setTesti={setTesti}
                              disabilitato={disabilitato}
                            />
                          </RigaVariante>
                        )}
                        {!stessoColore && opzioni.get("COLORE_ESTERNO") && (
                          <RigaVariante
                            nome="Colore esterno"
                            obbligatoria={opzioni.get("COLORE_ESTERNO")!.obbligatoria}
                            maggiorazione={maggiorazioneDi(opzioni.get("COLORE_ESTERNO")!, scelte)}
                          >
                            <SceltaVariante
                              opzione={opzioni.get("COLORE_ESTERNO")!}
                              scelte={scelte}
                              testi={testi}
                              setScelte={setScelte}
                              setTesti={setTesti}
                              disabilitato={disabilitato}
                            />
                          </RigaVariante>
                        )}
                        {(scelteInviate.COLORE_INTERNO?.[0] === "ALTRO" || scelteInviate.COLORE_ESTERNO?.[0] === "ALTRO") && (
                          <RigaVariante nome="Codice RAL" rientrata>
                            <TextInput
                              size="xs"
                              aria-label="Codice RAL"
                              placeholder="es. RAL 3003"
                              disabled={disabilitato}
                              value={testi.COLORE_ALTRO ?? ""}
                              onChange={(e) => setTesti({ ...testi, COLORE_ALTRO: e.currentTarget.value })}
                            />
                          </RigaVariante>
                        )}
                        {righe("colori")}
                        {sezione("Vetri e accessori")}
                        {righe("vetri_accessori", (c) => !COMPLEMENTI.has(c))}
                        {/* Zanzariera, tapparella con cassonetto e scuro (Allegato G). */}
                        {!tuttoFisso && (prodotto.opzioni ?? []).some((o) => COMPLEMENTI.has(o.codice)) && (
                          <>
                            {sezione("Complementi")}
                            {righe("vetri_accessori", (c) => COMPLEMENTI.has(c))}
                          </>
                        )}
                      </>
                    )}
                  </Table.Tbody>
                </Table>
              </Table.ScrollContainer>
            </Card>
          )}
        </div>
        <div className={layout.colonna}>
          <Card padding="xs" withBorder>
            <Group justify="space-between" mb={4}>
              <Text fw={600} size="sm">
                Prezzo
              </Text>
              {calcolando && <Loader size="xs" />}
            </Group>
            {prezzo?.prezzo_totale ? (
              <>
                <Table fz="xs" verticalSpacing={3}>
                  {conStime && (
                    <Table.Thead>
                      <Table.Tr>
                        <Table.Th>Voce</Table.Th>
                        <Table.Th ta="right">Listino</Table.Th>
                        <Table.Th ta="right" title="Stima solo per confronto: al preventivo va il prezzo di listino">
                          Consigliato
                        </Table.Th>
                      </Table.Tr>
                    </Table.Thead>
                  )}
                  <Table.Tbody>
                    {prezzo.voci.map((v, i) => (
                      <Fragment key={i}>
                        <Table.Tr style={conStime && v.costo_materiale !== null ? { borderBottom: 0 } : undefined}>
                          <Table.Td>
                            {v.descrizione}
                            <Text span size="xs" c="dimmed">
                              {" · "}
                              {v.calcolo}
                            </Text>
                          </Table.Td>
                          <Table.Td ta="right" style={{ whiteSpace: "nowrap" }}>
                            {euro(v.importo)}
                          </Table.Td>
                          {conStime && (
                            <Table.Td ta="right" maw={190}>
                              {v.stima ? (
                                <>
                                  <Text span size="xs" c="blue.7" fw={600} style={{ whiteSpace: "nowrap" }}>
                                    {euro(v.importo_consigliato)}
                                  </Text>
                                  <FonteBreve consigliato={v} fonte={v.fonte} />
                                </>
                              ) : (
                                <Text span size="xs" c="dimmed" title="Nessuna stima: si usa il prezzo di listino">
                                  = listino
                                </Text>
                              )}
                            </Table.Td>
                          )}
                        </Table.Tr>
                        {conStime && v.costo_materiale !== null && (
                          <Table.Tr>
                            <Table.Td colSpan={3} pt={0}>
                              <RigaComposizione consigliato={v} />
                            </Table.Td>
                          </Table.Tr>
                        )}
                      </Fragment>
                    ))}
                    {conStime && prezzo.montaggio_medio && (
                      <Table.Tr>
                        <Table.Td>
                          Montaggio in cantiere
                          <Text span size="xs" c="dimmed">
                            {" · "}
                            {Number(prezzo.montaggio_medio.ore_lavoro).toLocaleString("it-IT")} h, media: il conto esatto è nel preventivo
                          </Text>
                        </Table.Td>
                        <Table.Td ta="right" c="dimmed">
                          compreso
                        </Table.Td>
                        <Table.Td ta="right">
                          <Text span size="xs" c="blue.7" fw={600} style={{ whiteSpace: "nowrap" }}>
                            {euro(prezzo.montaggio_medio.prezzo)}
                          </Text>
                        </Table.Td>
                      </Table.Tr>
                    )}
                  </Table.Tbody>
                  <Table.Tfoot>
                    <Table.Tr>
                      <Table.Td>
                        <Text size="sm" fw={700}>
                          Totale articolo (IVA esclusa)
                        </Text>
                        <Text size="xs" c="dimmed">
                          {euro(prezzo.prezzo_unitario)} a {prodotto?.unita_misura ?? "pz"} · {Number(prezzo.superficie_fatturata_mq).toLocaleString("it-IT")}{" "}
                          m² fatturati
                        </Text>
                      </Table.Td>
                      <Table.Td ta="right">
                        <Text size="lg" fw={700} style={{ whiteSpace: "nowrap" }}>
                          {euro(prezzo.prezzo_totale)}
                        </Text>
                      </Table.Td>
                      {conStime && (
                        <Table.Td ta="right">
                          <Text size="md" fw={700} c="blue.7" style={{ whiteSpace: "nowrap" }}>
                            {euro(String(totaleConMontaggio(prezzo.prezzo_totale_consigliato, prezzo.montaggio_medio)))}
                          </Text>
                          {differenza !== null && (
                            <Text size="xs" c={differenza > 0 ? "orange.7" : "teal.7"}>
                              {differenza > 0 ? "+" : ""}
                              {differenza.toLocaleString("it-IT", { maximumFractionDigits: 1 })}% sul listino
                            </Text>
                          )}
                        </Table.Td>
                      )}
                    </Table.Tr>
                  </Table.Tfoot>
                </Table>
                {prezzo.composizione && (
                  <RiepilogoComposizione composizione={prezzo.composizione} montaggio={prezzo.montaggio_medio}
                    totale={prezzo.prezzo_totale_consigliato} />
                )}
              </>
            ) : (
              <Text c="dimmed" size="sm">
                {prezzo?.avviso ?? "Il prezzo compare appena le scelte sono complete."}
              </Text>
            )}
          </Card>
          <Card padding="xs" withBorder>
            <Text fw={600} size="sm" mb={4}>
              Descrizione
            </Text>
            <Text size="xs" style={{ whiteSpace: "pre-line" }}>
              {calcolo?.descrizione || "—"}
            </Text>
          </Card>
          {calcolo && (
            <Card padding="xs" withBorder>
              <Text fw={600} size="sm" mb={4}>
                Controlli
              </Text>
              {calcolo.validazione.problemi.length === 0 ? (
                <Text size="sm" c="green">
                  Nessun problema trovato.
                </Text>
              ) : (
                <ElencoProblemi problemi={calcolo.validazione.problemi} />
              )}
            </Card>
          )}

          {salvata && (salvata.esito_tecnico === "fuori_standard" || salvata.nota_validazione || salvata.prezzo_consigliato) && (
            <Card padding="xs" withBorder>
              <Group justify="space-between">
                <Text fw={600} size="sm">
                  Esito del controllo salvato
                </Text>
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
        </div>
      </div>
    </Pagina>
  );
}
