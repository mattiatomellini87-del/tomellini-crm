import { type ReactNode, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import {
  ActionIcon,
  Anchor,
  Badge,
  Button,
  Checkbox,
  Group,
  Menu,
  Modal,
  NumberInput,
  SegmentedControl,
  Select,
  Stack,
  Table,
  Text,
  TextInput,
  Textarea,
} from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate, useSearchParams } from "react-router-dom";
import { immagineSvg } from "../../core/disegni";
import { useUtente } from "../../core/autenticazione";
import { formattaEuro } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import {
  apriNelConfiguratore,
  configuraNuovo,
  duplicaConfigurazione,
  elencoConfigurazioni,
  leggiConfigurazione,
  modificaMisure,
  type NuoveMisure,
  leggiDisegno,
  prezzoAMano,
  puoConfigurare,
  vedeCosti,
  vociConfigurazione,
  salvaRighe,
  type Configurazione,
  type DatiRiga,
  type RegimeIva,
  type Versione,
} from "./api";
import { MiniaturaAllegato } from "./DaAllegati";
import { ModificaInBlocco } from "./ModificaInBlocco";
import { REGIMI_IVA, numero, opzioni } from "./etichette";
import classi from "./preventivo.module.css";

const nuovaRiga = (tipo: DatiRiga["tipo"]): DatiRiga => ({
  tipo,
  codice: null,
  descrizione: "",
  unita_misura: tipo === "libera" ? "pz" : null,
  quantita: tipo === "libera" ? 1 : null,
  prezzo_listino: null,
  prezzo_unitario: tipo === "libera" ? 0 : null,
  sconto_percentuale: null,
  regime_iva: tipo === "libera" ? "ordinaria_22" : null,
  bene_significativo: false,
  valore_bene_significativo: null,
  configurazione_id: null,
});

export const delProdotto = (r: DatiRiga, ids: (string | null | undefined)[]) =>
  (r.tipo === "prodotto_configurato" || r.tipo === "voce_prodotto") && !!r.configurazione_id && ids.includes(r.configurazione_id);

/** Inserisce o aggiorna le righe di un prodotto del Configuratore (spec 04 §4.2-quater), senza titolo di
 *  sezione (Mattia, 14/12/2026): serramento e una voce per ogni accessorio scelto, con prezzi scorporati e stime di costo dal backend.
 *  Stessa configurazione o sua nuova versione: le sue righe si rifanno al nuovo listino (IVA e sconto restano). */
export async function conProdotto(righe: DatiRiga[], c: Configurazione): Promise<DatiRiga[]> {
  const nuove = await vociConfigurazione(c.id);
  const ids = [c.id, c.precedente_id];
  const i = righe.findIndex((r) => delProdotto(r, ids));
  if (i < 0) {
    // Articolo con importo compreso (spec 03 R.5): proposta = ultima riga prodotto non compresa, modificabile.
    const principale = c.importo_compreso
      ? [...righe].reverse().find((r) => (r.tipo === "prodotto_configurato" || r.tipo === "libera") && !r.compresa_chiave && r.chiave)
      : undefined;
    return [...righe, ...nuove.map((n) => ({ ...n, compresa_chiave: principale?.chiave ?? null }))];
  }
  const prima = righe[i];
  const tenute = nuove.map((n) => ({
    ...n,
    regime_iva: prima.regime_iva ?? n.regime_iva,
    sconto_percentuale: prima.sconto_percentuale,
    locale: n.tipo === "prodotto_configurato" ? (prima.locale ?? null) : null,
    detraibile: n.tipo === "prodotto_configurato" ? (prima.detraibile ?? null) : null,
    disegno_documento_id: n.tipo === "prodotto_configurato" ? (prima.disegno_documento_id ?? null) : null,
    nascondi_pdf: prima.nascondi_pdf ?? n.nascondi_pdf,
    base_prezzo: prima.base_prezzo,
    compresa_chiave: prima.compresa_chiave ?? null,
  }));
  const resto = righe.filter((r) => !delProdotto(r, ids));
  const dove = righe.slice(0, i).filter((r) => !delProdotto(r, ids)).length;
  return [...resto.slice(0, dove), ...tenute, ...resto.slice(dove)];
}

/** Costo materiale e ore di una riga, per unità (solo Amministratore e Ufficio, spec 04 §4.2-quater). */
function CostiRiga({ r }: { r: DatiRiga }) {
  const m = numero(r.costo_materiale ?? null);
  const o = numero(r.ore_officina ?? null);
  if (m === null && o === null) return null;
  const ore = (x: number | null) => (x ?? 0).toLocaleString("it-IT");
  return (
    <Group gap="xs" wrap="wrap">
      {r.costi_stimati && (
        <Badge size="xs" variant="light" color="gray" title="Costo e ore sono la stima automatica: correggili con i dati veri">
          stima
        </Badge>
      )}
      <Text size="xs" c="dimmed">
        Costo materiale {formattaEuro(m ?? 0)} · Ore officina {ore(o)}
      </Text>
    </Group>
  );
}

/** Anteprima della finestra della riga prodotto; cliccandola si apre in grande con vista interna ed esterna. */
function AnteprimaFinestra({ configurazioneId, titolo, disegnoAllegato }: { configurazioneId: string; titolo: string; disegnoAllegato?: string | null }) {
  const [aperta, setAperta] = useState(false);
  const [lato, setLato] = useState<"interno" | "esterno">("interno");
  const { data } = useQuery({
    queryKey: ["preventivi", "disegno", configurazioneId],
    queryFn: () => leggiDisegno(configurazioneId),
    staleTime: Infinity,
  });
  if (!data) return <div style={{ width: 72, height: 72 }} />;
  // Prodotti senza disegno (persiane, porte, tende…): il disegno dell'allegato, se c'è (§4.8).
  if (!data.interno) return disegnoAllegato ? <MiniaturaAllegato documentoId={disegnoAllegato} titolo={titolo} /> : null;
  return (
    <>
      <img
        src={immagineSvg(data.interno)}
        alt={`Anteprima ${titolo}`}
        title="Apri il disegno"
        style={{ width: 72, height: 72, objectFit: "contain", cursor: "zoom-in", flexShrink: 0 }}
        onClick={() => setAperta(true)}
      />
      <Modal opened={aperta} onClose={() => setAperta(false)} title={titolo} size="lg">
        <SegmentedControl
          mb="sm"
          value={lato}
          onChange={(v) => setLato(v as "interno" | "esterno")}
          data={[
            { value: "interno", label: "Vista interna" },
            { value: "esterno", label: "Vista esterna" },
          ]}
        />
        <img src={immagineSvg(lato === "interno" ? data.interno : data.esterno)} alt={titolo} style={{ width: "100%", maxHeight: "70vh", objectFit: "contain" }} />
      </Modal>
    </>
  );
}

const misure = (c: Configurazione | undefined) => (c ? `${c.larghezza_mm} × ${c.altezza_mm} mm` : "");

/** Configurazioni salvate nel Configuratore, da aggiungere come righe. */
export function SceltaConfigurazione({ aperta, chiudi, scegli }: { aperta: boolean; chiudi: () => void; scegli: (c: Configurazione) => void }) {
  const [testo, setTesto] = useState("");
  const { data = [], isLoading } = useQuery({
    queryKey: ["preventivi", "configurazioni", testo],
    queryFn: () => elencoConfigurazioni(testo),
    enabled: aperta,
  });
  const usabili = data.filter((c) => c.stato === "bozza" || c.stato === "in_uso");
  return (
    <Modal opened={aperta} onClose={chiudi} title="Scegli una configurazione salvata" size="xl">
      <TextInput placeholder="Cerca per codice o descrizione" value={testo} onChange={(e) => setTesto(e.currentTarget.value)} mb="sm" />
      {isLoading ? (
        <Text c="dimmed">Caricamento…</Text>
      ) : !usabili.length ? (
        <Text c="dimmed">Nessuna configurazione trovata.</Text>
      ) : (
        <Table highlightOnHover>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Codice</Table.Th>
              <Table.Th>Prodotto</Table.Th>
              <Table.Th>Misure</Table.Th>
              <Table.Th ta="right">Listino</Table.Th>
              <Table.Th />
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {usabili.map((c) => (
              <Table.Tr key={c.id}>
                <Table.Td>
                  {c.codice} v{c.versione}
                  {c.esito_tecnico === "fuori_standard" && (
                    <Badge ml="xs" size="xs" color="orange">
                      fuori standard
                    </Badge>
                  )}
                </Table.Td>
                <Table.Td>
                  <Text size="sm" lineClamp={2}>
                    {c.descrizione || c.prodotto_nome}
                  </Text>
                </Table.Td>
                <Table.Td>{misure(c)}</Table.Td>
                <Table.Td ta="right">{c.prezzo_unitario_listino !== null ? formattaEuro(Number(c.prezzo_unitario_listino)) : "—"}</Table.Td>
                <Table.Td>
                  <Button size="xs" disabled={c.prezzo_unitario_listino === null} onClick={() => (scegli(c), chiudi())}>
                    Aggiungi
                  </Button>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      )}
    </Modal>
  );
}

/** "Modifica misure" di una riga prodotto: il Configuratore ricalcola prezzo, disegno e controlli. */
function FinestraMisure({
  configurazione,
  chiudi,
  conferma,
  inCorso,
}: {
  configurazione: Configurazione | null;
  chiudi: () => void;
  conferma: (m: NuoveMisure) => void;
  inCorso: boolean;
}) {
  const [m, setM] = useState<NuoveMisure>({ larghezza_mm: 0, altezza_mm: 0, altezza_sopraluce_mm: null });
  useEffect(() => {
    if (configurazione)
      setM({
        larghezza_mm: configurazione.larghezza_mm,
        altezza_mm: configurazione.altezza_mm,
        altezza_sopraluce_mm: configurazione.altezza_sopraluce_mm ?? null,
      });
  }, [configurazione]);
  const valide = m.larghezza_mm > 0 && m.altezza_mm > 0;
  return (
    <Modal opened={!!configurazione} onClose={chiudi} title={`Modifica misure ${configurazione?.codice ?? ""}`}>
      <Stack>
        <Group grow>
          <NumberInput label="Larghezza (mm)" min={1} thousandSeparator="." decimalSeparator="," allowDecimal={false} value={m.larghezza_mm} onChange={(v) => setM({ ...m, larghezza_mm: Number(v) || 0 })} />
          <NumberInput label="Altezza (mm)" min={1} thousandSeparator="." decimalSeparator="," allowDecimal={false} value={m.altezza_mm} onChange={(v) => setM({ ...m, altezza_mm: Number(v) || 0 })} />
        </Group>
        {configurazione?.altezza_sopraluce_mm ? (
          <NumberInput
            label="Altezza sopraluce/sottoluce (mm)"
            min={1}
            thousandSeparator="."
            decimalSeparator=","
            allowDecimal={false}
            value={m.altezza_sopraluce_mm ?? ""}
            onChange={(v) => setM({ ...m, altezza_sopraluce_mm: Number(v) || null })}
          />
        ) : null}
        <Text size="xs" c="dimmed">
          Prezzo di listino, disegno e controlli si ricalcolano; lo sconto resta. Se il prodotto era già in un preventivo inviato si crea una
          nuova versione e la vecchia non cambia.
        </Text>
        <Group justify="flex-end">
          <Button variant="default" onClick={chiudi}>
            Annulla
          </Button>
          <Button disabled={!valide} loading={inCorso} onClick={() => conferma(m)}>
            Applica
          </Button>
        </Group>
      </Stack>
    </Modal>
  );
}

/** Riga prodotto in modifica: la descrizione si scrive liberamente; sotto, il testo completo del Configuratore. */
function TestoCompleto({ testo, usa, children }: { testo: string; usa: () => void; children: ReactNode }) {
  const [aperto, setAperto] = useState(false);
  return (
    <Stack gap={2}>
      {children}
      <Group gap="xs">
        <Anchor size="xs" component="button" type="button" onClick={() => setAperto((a) => !a)}>
          {aperto ? "Nascondi testo completo" : "Testo completo del Configuratore"}
        </Anchor>
        {aperto && (
          <Anchor size="xs" component="button" type="button" onClick={usa}>
            Usa questo testo
          </Anchor>
        )}
      </Group>
      {aperto && (
        <Text size="xs" c="dimmed" style={{ whiteSpace: "pre-wrap" }}>
          {testo}
        </Text>
      )}
    </Stack>
  );
}

/** Prodotto del Configuratore: testo essenziale, la descrizione completa si apre a richiesta. */
function TestoEssenziale({ breve, children }: { breve: string; children: ReactNode }) {
  const [aperto, setAperto] = useState(false);
  return (
    <Stack gap={2}>
      <Text size="sm" style={{ whiteSpace: "pre-wrap" }}>
        {breve}
      </Text>
      <Anchor size="xs" component="button" type="button" onClick={() => setAperto((a) => !a)} style={{ alignSelf: "flex-start" }}>
        {aperto ? "Nascondi dettagli" : "Mostra dettagli"}
      </Anchor>
      {aperto && children}
    </Stack>
  );
}

// Solo i campi che il backend accetta in scrittura.
// Righe salvate prima del 09/12/2026 con la descrizione completa del Configuratore: si parte dal testo breve.
export const datiDi = (r: DatiRiga & { descrizione_essenziale?: string | null; configurazione_snapshot?: Configurazione | null }): DatiRiga => ({
  tipo: r.tipo,
  codice: r.codice,
  descrizione:
    r.descrizione_essenziale && r.configurazione_snapshot && r.descrizione === r.configurazione_snapshot.descrizione
      ? r.descrizione_essenziale
      : r.descrizione,
  unita_misura: r.unita_misura,
  quantita: numero(r.quantita),
  prezzo_listino: numero(r.prezzo_listino),
  prezzo_unitario: numero(r.prezzo_unitario),
  sconto_percentuale: numero(r.sconto_percentuale),
  regime_iva: r.regime_iva,
  bene_significativo: r.bene_significativo,
  valore_bene_significativo: numero(r.valore_bene_significativo),
  configurazione_id: r.configurazione_id ?? null,
  voce: r.voce ?? null,
  costo_materiale: numero(r.costo_materiale ?? null),
  ore_officina: numero(r.ore_officina ?? null),
  ore_montaggio: numero(r.ore_montaggio ?? null),
  costi_stimati: r.costi_stimati ?? false,
  locale: r.locale ?? null,
  detraibile: r.detraibile ?? null,
  nascondi_pdf: r.nascondi_pdf ?? false,
  disegno_documento_id: r.disegno_documento_id ?? null,
  base_prezzo: r.base_prezzo ?? null,
  prezzo_consigliato: numero(r.prezzo_consigliato ?? null),
  chiave: "id" in r && typeof r.id === "string" ? r.id : r.chiave,
  compresa_chiave: "compresa_in_id" in r ? (r.compresa_in_id as string | null) : (r.compresa_chiave ?? null),
});

const metriDi = (r: DatiRiga, perPezzo: number) =>
  ((numero(r.quantita) ?? 1) * perPezzo).toLocaleString("it-IT", { minimumFractionDigits: 2, maximumFractionDigits: 3 });

/** Il prezzo della riga è a pezzo: qui sotto quello al metro, come nella stampa per il cliente. */
function PrezzoAlMetro({ r, metri }: { r: DatiRiga; metri: number }) {
  const prezzo = numero(r.prezzo_unitario);
  if (!prezzo) return null;
  return (
    <Text size="xs" c="dimmed" ta="right" style={{ whiteSpace: "nowrap" }}>
      {formattaEuro(prezzo / metri)}/{r.unita_misura}
    </Text>
  );
}

const num = (v: string | number) => (v === "" ? null : Number(v));
// Campi nelle celle della tabella compatta: poco margine interno (18/12/2026).
const CELLA = { paddingInline: 4 };

/** Righe della versione (spec 04 §4.2, 4.2-bis, 4.2-ter). Modificabili solo in bozza; i totali li calcola il backend. */
export function Righe({ versione, modificabile, barra }: { versione: Versione; modificabile: boolean; barra: HTMLElement | null }) {
  const qc = useQueryClient();
  const naviga = useNavigate();
  const utente = useUtente();
  const configura = puoConfigurare(utente.ruolo);
  const costi = vedeCosti(utente.ruolo);
  const [parametri, setParametri] = useSearchParams();
  const [righe, setRighe] = useState<DatiRiga[]>(() => versione.righe.map(datiDi));
  const [modificate, setModificate] = useState(false);
  const [scelta, setScelta] = useState(false);
  // Dati del Configuratore per mostrare misure e listino delle righe prodotto.
  const [configurazioni, setConfigurazioni] = useState<Record<string, Configurazione>>({});

  useEffect(() => {
    setRighe(versione.righe.map(datiDi));
    setModificate(false);
    const dallaVersione: Record<string, Configurazione> = {};
    for (const r of versione.righe) if (r.configurazione_id && r.configurazione_snapshot) dallaVersione[r.configurazione_id] = r.configurazione_snapshot;
    setConfigurazioni((c) => ({ ...c, ...dallaVersione }));
  }, [versione]);

  // Ritorno dal percorso guidato del Configuratore: ?configurazione=<id>&versione=<id> (spec 03, Allegato C.2).
  const cfgRitorno = parametri.get("configurazione");
  const versioneRitorno = parametri.get("versione");
  const gestito = useRef<string | null>(null);
  useEffect(() => {
    if (!cfgRitorno || gestito.current === cfgRitorno) return;
    if (versioneRitorno && versioneRitorno !== versione.id) return;
    gestito.current = cfgRitorno;
    const pulisci = () => {
      const p = new URLSearchParams(parametri);
      p.delete("configurazione");
      p.delete("versione");
      setParametri(p, { replace: true });
    };
    if (!modificabile) {
      avvisaErrore(new Error("La versione non è più in bozza: il prodotto non è stato aggiunto"));
      pulisci();
      return;
    }
    leggiConfigurazione(cfgRitorno)
      .then(async (c) => {
        setConfigurazioni((x) => ({ ...x, [c.id]: c }));
        await salvaRighe(versione.id, await conProdotto(versione.righe.map(datiDi), c));
        avvisaOk(`Prodotto ${c.codice} nel preventivo`);
        qc.invalidateQueries({ queryKey: ["preventivi"] });
      })
      .catch(avvisaErrore)
      .finally(pulisci);
  }, [cfgRitorno, versioneRitorno, versione, modificabile, parametri, setParametri, qc]);

  // Ogni riga ha una chiave, per poter indicare la riga in cui è compreso l'importo (17/12/2026).
  useEffect(() => {
    if (righe.some((r) => !r.chiave)) setRighe((rs) => rs.map((r) => (r.chiave ? r : { ...r, chiave: crypto.randomUUID() })));
  }, [righe]);

  const salva = useMutation({
    mutationFn: (da?: DatiRiga[]) => salvaRighe(versione.id, da ?? righe),
    onSuccess: () => {
      avvisaOk("Righe salvate, totali ricalcolati");
      qc.invalidateQueries({ queryKey: ["preventivi"] });
    },
    onError: avvisaErrore,
  });

  const cambia = (i: number, d: Partial<DatiRiga>) => {
    setRighe(righe.map((r, j) => (j === i ? { ...r, ...d } : r)));
    setModificate(true);
  };
  const sposta = (i: number, verso: -1 | 1) => {
    const nuove = [...righe];
    [nuove[i], nuove[i + verso]] = [nuove[i + verso], nuove[i]];
    setRighe(nuove);
    setModificate(true);
  };
  // Togliere una riga salva subito: prezzo e totali non devono restare quelli della riga tolta.
  // Togliere il serramento toglie anche le sue voci.
  const togli = (i: number) => {
    const r = righe[i];
    const nuove = righe.filter((x, j) => j !== i && !(r.tipo === "prodotto_configurato" && delProdotto(x, [r.configurazione_id])));
    setRighe(nuove);
    setModificate(true);
    salva.mutate(nuove);
  };
  // Elimina riga con conferma; per i prodotti la configurazione resta salvata nel Configuratore.
  const [daEliminare, setDaEliminare] = useState<number | null>(null);
  // "Modifica misure": indice della riga prodotto aperta nella finestra.
  const [misureDi, setMisureDi] = useState<number | null>(null);
  const cambiaMisure = useMutation({
    mutationFn: async ({ i, m }: { i: number; m: NuoveMisure }) => {
      const c = await modificaMisure(righe[i].configurazione_id!, m);
      return { c, nuove: await conProdotto(righe, c) };
    },
    onSuccess: ({ c, nuove }) => {
      setConfigurazioni((x) => ({ ...x, [c.id]: c }));
      setMisureDi(null);
      setRighe(nuove);
      setModificate(true);
      salva.mutate(nuove);
    },
    onError: avvisaErrore,
  });
  const inserisciDopo = (i: number, r: DatiRiga) => {
    setRighe((attuali) => [...attuali.slice(0, i + 1), r, ...attuali.slice(i + 1)]);
    setModificate(true);
  };
  // Un prodotto configurato si copia con una configurazione propria (nuovo codice) e tutte le sue voci.
  const duplicaProdotto = useMutation({
    mutationFn: async (i: number) => {
      const c = await duplicaConfigurazione(righe[i].configurazione_id!);
      return { i, c, voci: await vociConfigurazione(c.id) };
    },
    onSuccess: ({ i, c, voci }) => {
      setConfigurazioni((x) => ({ ...x, [c.id]: c }));
      const ids = [righe[i].configurazione_id];
      let fine = i;
      while (fine + 1 < righe.length && delProdotto(righe[fine + 1], ids)) fine += 1;
      const copie = voci.map((v) => ({
        ...v,
        regime_iva: righe[i].regime_iva ?? v.regime_iva,
        base_prezzo: righe[i].base_prezzo,
        locale: v.tipo === "prodotto_configurato" ? (righe[i].locale ?? null) : null,
        detraibile: v.tipo === "prodotto_configurato" ? (righe[i].detraibile ?? null) : null,
        disegno_documento_id: v.tipo === "prodotto_configurato" ? (righe[i].disegno_documento_id ?? null) : null,
        compresa_chiave: righe[i].compresa_chiave ?? null,
      }));
      setRighe((attuali) => [...attuali.slice(0, fine + 1), ...copie, ...attuali.slice(fine + 1)]);
      setModificate(true);
      avvisaOk(`Prodotto duplicato come ${c.codice}: salva le righe`);
    },
    onError: avvisaErrore,
  });
  // Righe prodotto salvate prima delle voci separate (10/12/2026): aprendo la bozza si dividono da sole in
  // serramento più voci, con le stime, e si salvano (Mattia, 12/12/2026). Una volta sola per versione.
  const divise = useRef<string | null>(null);
  useEffect(() => {
    if (!modificabile || versione.da_allineare || divise.current === versione.id) return;
    const vecchie = versione.righe.filter((r) => r.tipo === "prodotto_configurato" && r.configurazione_id && !r.voce);
    divise.current = versione.id;
    if (!vecchie.length) return;
    (async () => {
      let nuove = versione.righe.map(datiDi);
      for (const r of vecchie) nuove = await conProdotto(nuove, await leggiConfigurazione(r.configurazione_id!));
      setRighe(nuove);
      setModificate(true);
      salva.mutate(nuove);
    })().catch(avvisaErrore);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [versione.id, modificabile, versione.da_allineare]);
  // "Modifica" (14/12/2026): apre la configurazione nel Configuratore; al ritorno prodotto e voci si rifanno
  // con i nuovi prezzi (IVA e sconto restano). Le modifiche non salvate si salvano prima di uscire.
  const modificaProdotto = (cfgId: string) => {
    const vai = () => naviga(apriNelConfiguratore(cfgId, versione.preventivo_id, versione.id));
    if (modificate) salva.mutateAsync(righe).then(vai, () => undefined);
    else vai();
  };
  // Modifica in blocco (§4.2-septies): posizioni spuntate; le modifiche non salvate si salvano prima di aprire la finestra.
  const [spuntate, setSpuntate] = useState<string[]>([]);
  const [inBlocco, setInBlocco] = useState(false);
  const prodotti = [...new Set(righe.flatMap((r) => (r.tipo === "prodotto_configurato" && r.configurazione_id ? [r.configurazione_id] : [])))];
  const scelteInBlocco = prodotti.filter((id) => spuntate.includes(id) && configurazioni[id]);
  const apriInBlocco = () => {
    if (modificate) salva.mutateAsync(righe).then(() => setInBlocco(true), () => undefined);
    else setInBlocco(true);
  };
  const duplica = (i: number) =>
    righe[i].tipo === "prodotto_configurato" && righe[i].configurazione_id ? duplicaProdotto.mutate(i) : inserisciDopo(i, { ...righe[i] });
  const aggiungiConfigurazione = (c: Configurazione) => {
    // Una copia solo per questo preventivo: modificarla non tocca gli altri (§4.2-undecies).
    duplicaConfigurazione(c.id)
      .then((copia) => {
        setConfigurazioni((x) => ({ ...x, [copia.id]: copia }));
        return conProdotto(righe, copia);
      })
      .then((nuove) => {
        setRighe(nuove);
        setModificate(true);
      })
      .catch(avvisaErrore);
  };
  const datiProdotto = (r: DatiRiga) => {
    const c = r.configurazione_id ? configurazioni[r.configurazione_id] : undefined;
    return [r.codice, c && `v${c.versione}`, misure(c)].filter(Boolean).join(" · ");
  };

  // Blocchi da mostrare (18/12/2026): prodotto con le voci che lo seguono, voci libere consecutive, titoli, testi.
  type Blocco = { tipo: "prodotto" | "voci" | "sezione" | "testo"; righe: number[] };
  const blocchi: Blocco[] = [];
  righe.forEach((r, i) => {
    const ultimo = blocchi[blocchi.length - 1];
    const capo = ultimo ? righe[ultimo.righe[0]] : undefined;
    if (r.tipo === "sezione" || r.tipo === "testo") blocchi.push({ tipo: r.tipo, righe: [i] });
    else if (r.tipo === "prodotto_configurato") blocchi.push({ tipo: "prodotto", righe: [i] });
    else if (r.tipo === "voce_prodotto" && ultimo?.tipo === "prodotto" && capo?.configurazione_id === r.configurazione_id) ultimo.righe.push(i);
    else if (ultimo?.tipo === "voci") ultimo.righe.push(i);
    else blocchi.push({ tipo: "voci", righe: [i] });
  });
  const azioniRiga = (
    i: number,
    { su, giu, sposta: muovi }: { su: boolean; giu: boolean; sposta: (verso: -1 | 1) => void } = {
      su: i > 0,
      giu: i < righe.length - 1,
      sposta: (verso) => sposta(i, verso),
    },
  ) => (
    <Group gap={0} wrap="nowrap" justify="flex-end">
      <ActionIcon size="sm" variant="subtle" color="gray" aria-label="Su" title="Su" disabled={!su} onClick={() => muovi(-1)}>
        ▲
      </ActionIcon>
      <ActionIcon size="sm" variant="subtle" color="gray" aria-label="Giù" title="Giù" disabled={!giu} onClick={() => muovi(1)}>
        ▼
      </ActionIcon>
      <ActionIcon
        size="sm"
        variant="subtle"
        aria-label="Duplica"
        title="Duplica"
        loading={duplicaProdotto.isPending && duplicaProdotto.variables === i}
        onClick={() => duplica(i)}
      >
        ⧉
      </ActionIcon>
      <ActionIcon size="sm" variant="subtle" color="red" aria-label="Elimina" title="Elimina" disabled={salva.isPending} onClick={() => setDaEliminare(i)}>
        ✕
      </ActionIcon>
    </Group>
  );
  // Posizioni chiuse (solo il totale) e testi aperti, per configurazione: gli id delle righe cambiano a ogni salvataggio.
  const [chiuse, setChiuse] = useState<Set<string>>(new Set());
  const [testiAperti, setTestiAperti] = useState<Set<string>>(new Set());
  const qualcunaChiusa = prodotti.some((id) => chiuse.has(id));
  const cambiaInsieme = (s: Set<string>, k: string) => {
    const n = new Set(s);
    if (!n.delete(k)) n.add(k);
    return n;
  };
  /** Sposta un'intera posizione (prodotto con le sue voci) prima o dopo il blocco vicino. */
  const spostaBlocco = (indici: number[], verso: -1 | 1) => {
    const n = blocchi.findIndex((b) => b.righe[0] === indici[0]);
    if (n + verso < 0 || n + verso >= blocchi.length) return;
    const ordine = [...blocchi];
    [ordine[n], ordine[n + verso]] = [ordine[n + verso], ordine[n]];
    setRighe(ordine.flatMap((b) => b.righe.map((i) => righe[i])));
    setModificate(true);
  };
  const importoNumero = (r: DatiRiga) => {
    const q = numero(r.quantita);
    const p = numero(r.prezzo_unitario);
    if (q === null || p === null) return null;
    return Math.round(q * p * (1 - (numero(r.sconto_percentuale) ?? 0) / 100) * 100) / 100;
  };
  const importoRiga = (r: DatiRiga) => {
    const v = importoNumero(r);
    return v === null ? "" : formattaEuro(v);
  };
  /** Articoli a mq o ml: metri fatturati per un pezzo, finché l'ufficio non scrive a mano unità o quantità. */
  const fatturataDi = (r: DatiRiga): number | null => {
    const letta = versione.righe.find((x) => x.id === r.chiave);
    const q = numero(r.quantita);
    if (!letta?.fatturata_per_pezzo || letta.unita_misura !== r.unita_misura || (q !== null && !Number.isInteger(q))) return null;
    return numero(letta.fatturata_per_pezzo);
  };
  const rigaTabella = (i: number) => {
    const r = righe[i];
    const metri = fatturataDi(r);
    const campoQuantita = (
      <NumberInput
        size="xs"
        aria-label={metri ? "Pezzi" : "Quantità"}
        hideControls
        min={0}
        decimalSeparator=","
        styles={{ input: { ...CELLA, textAlign: "right" } }}
        value={r.quantita ?? ""}
        onChange={(v) => cambia(i, { quantita: num(v) })}
      />
    );
    const prodotto = r.tipo === "prodotto_configurato";
    return (
      <Table.Tr key={i} bg={prodotto ? "blue.0" : undefined}>
        <Table.Td>
          <TextInput size="xs" styles={{ input: CELLA }} aria-label="Codice" value={r.codice ?? ""} onChange={(e) => cambia(i, { codice: e.currentTarget.value || null })} />
        </Table.Td>
        <Table.Td>
          {prodotto ? (
            <Text size="xs" fw={600} truncate title={r.descrizione ?? ""}>
              {(r.descrizione ?? "").split("\n")[0] || "Prodotto"}
              {numero(r.prezzo_listino) !== null && (
                <Text span size="xs" c="dimmed" fw={400}>
                  {" "}
                  · listino {formattaEuro(numero(r.prezzo_listino)!)}
                </Text>
              )}
            </Text>
          ) : (
            <Textarea
              size="xs"
              styles={{ input: CELLA }}
              aria-label="Descrizione"
              autosize
              minRows={1}
              maxRows={4}
              value={r.descrizione ?? ""}
              onChange={(e) => cambia(i, { descrizione: e.currentTarget.value })}
            />
          )}
        </Table.Td>
        <Table.Td ta="right">{metri ? campoQuantita : null}</Table.Td>
        <Table.Td ta="right">{metri ? metriDi(r, metri) : campoQuantita}</Table.Td>
        <Table.Td>
          <TextInput size="xs" styles={{ input: CELLA }} aria-label="U.m." value={r.unita_misura ?? ""} onChange={(e) => cambia(i, { unita_misura: e.currentTarget.value || null })} />
        </Table.Td>
        <Table.Td>
          <NumberInput
            size="xs"
            aria-label="Prezzo unitario"
            hideControls
            min={0}
            decimalScale={2}
            fixedDecimalScale
            decimalSeparator=","
            thousandSeparator="."
            suffix=" €"
            styles={{ input: { ...CELLA, textAlign: "right" } }}
            title={numero(r.prezzo_listino) !== null ? `Listino ${formattaEuro(numero(r.prezzo_listino)!)}` : undefined}
            value={r.prezzo_unitario ?? ""}
            onChange={(v) => cambia(i, { prezzo_unitario: num(v) })}
          />
          {metri && <PrezzoAlMetro r={r} metri={metri} />}
          {r.base_prezzo === "consigliato" && !!numero(r.prezzo_listino) && (prezzoAMano(r) || numero(r.prezzo_consigliato ?? null) === null) && (
            <Text size="xs" c="orange.8" ta="right">
              {prezzoAMano(r) ? "a mano" : "a listino"}
            </Text>
          )}
        </Table.Td>
        <Table.Td>
          <NumberInput
            size="xs"
            aria-label="Sconto %"
            hideControls
            min={0}
            max={100}
            decimalSeparator=","
            styles={{ input: { ...CELLA, textAlign: "right" } }}
            value={r.sconto_percentuale ?? ""}
            onChange={(v) => cambia(i, { sconto_percentuale: num(v) })}
          />
        </Table.Td>
        <Table.Td>
          <Select
            size="xs"
            aria-label="IVA"
            styles={{ input: CELLA }}
            rightSectionWidth={14}
            withCheckIcon={false}
            allowDeselect={false}
            data={opzioni(REGIMI_IVA).map((o) => ({ ...o, label: o.label.split(" ")[0] }))}
            value={r.regime_iva}
            onChange={(v) =>
              cambia(i, {
                regime_iva: v as RegimeIva,
                bene_significativo: v === "mista_10_22",
                valore_bene_significativo: v === "mista_10_22" ? r.valore_bene_significativo : null,
              })
            }
          />
          {r.regime_iva === "mista_10_22" && (
            <NumberInput
              size="xs"
              mt={2}
              styles={{ input: CELLA }}
              aria-label="Valore del bene significativo"
              placeholder="Valore bene"
              title="Valore del bene significativo"
              hideControls
              min={0}
              decimalScale={2}
              decimalSeparator=","
              thousandSeparator="."
              suffix=" €"
              value={r.valore_bene_significativo ?? ""}
              onChange={(v) => cambia(i, { valore_bene_significativo: num(v), bene_significativo: true })}
            />
          )}
        </Table.Td>
        <Table.Td ta="right" fw={prodotto ? 600 : undefined}>
          {importoRiga(r)}
        </Table.Td>
        <Table.Td ta="center">
          <Checkbox
            size="xs"
            aria-label="Nascondi nel PDF"
            title="Nascondi nel PDF"
            style={{ display: "inline-block" }}
            checked={!!r.nascondi_pdf}
            onChange={(e) => cambia(i, { nascondi_pdf: e.currentTarget.checked })}
          />
        </Table.Td>
        <Table.Td>
          <Select
            size="xs"
            aria-label="Importo compreso in"
            styles={{ input: CELLA }}
            rightSectionWidth={18}
            placeholder="—"
            clearable
            data={righe
              .map((x, j) => ({ x, j }))
              .filter(({ x, j }) => j !== i && x.chiave && !x.compresa_chiave && x.tipo !== "sezione" && x.tipo !== "testo")
              .map(({ x, j }) => ({ value: x.chiave!, label: `${j + 1}. ${(x.descrizione ?? "").split("\n")[0].slice(0, 40)}` }))}
            value={r.compresa_chiave ?? null}
            onChange={(v) => cambia(i, { compresa_chiave: v })}
          />
        </Table.Td>
        {costi && (
          <>
            <Table.Td>
              <NumberInput
                size="xs"
                aria-label="Costo materiale"
                hideControls
                min={0}
                decimalScale={2}
                decimalSeparator=","
                thousandSeparator="."
                suffix=" €"
                styles={{ input: { ...CELLA, textAlign: "right", fontStyle: r.costi_stimati ? "italic" : undefined } }}
                title={r.costi_stimati ? "Stima automatica: correggila con i dati veri" : undefined}
                value={r.costo_materiale ?? ""}
                onChange={(v) => cambia(i, { costo_materiale: num(v), costi_stimati: false })}
              />
            </Table.Td>
            <Table.Td>
              <NumberInput
                size="xs"
                aria-label="Ore officina"
                hideControls
                min={0}
                decimalScale={2}
                decimalSeparator=","
                styles={{ input: { ...CELLA, textAlign: "right", fontStyle: r.costi_stimati ? "italic" : undefined } }}
                title={r.costi_stimati ? "Stima automatica: correggila con i dati veri" : undefined}
                value={r.ore_officina ?? ""}
                onChange={(v) => cambia(i, { ore_officina: num(v), costi_stimati: false })}
              />
            </Table.Td>
          </>
        )}
        <Table.Td>{azioniRiga(i)}</Table.Td>
      </Table.Tr>
    );
  };

  /** Posizione chiusa: una riga di sola lettura con il totale; le frecce spostano tutta la posizione. */
  const rigaChiusa = (indici: number[]) => {
    const r = righe[indici[0]];
    const totale = indici.reduce((t, j) => t + (importoNumero(righe[j]) ?? 0), 0);
    const n = blocchi.findIndex((b) => b.righe[0] === indici[0]);
    const metriChiusa = fatturataDi(r);
    return (
      <Table.Tr bg="blue.0">
        <Table.Td style={{ whiteSpace: "nowrap", overflow: "hidden" }} title={r.codice ?? ""}>
          {r.codice}
        </Table.Td>
        <Table.Td fw={600}>{(r.descrizione ?? "").split("\n")[0] || "Prodotto"}</Table.Td>
        <Table.Td ta="right">{metriChiusa ? numero(r.quantita)?.toLocaleString("it-IT") : ""}</Table.Td>
        <Table.Td ta="right">{metriChiusa ? metriDi(r, metriChiusa) : numero(r.quantita)?.toLocaleString("it-IT")}</Table.Td>
        <Table.Td>{r.unita_misura}</Table.Td>
        <Table.Td colSpan={3} />
        <Table.Td ta="right" fw={600}>
          {formattaEuro(totale)}
        </Table.Td>
        <Table.Td colSpan={costi ? 4 : 2} />
        <Table.Td>{azioniRiga(indici[0], { su: n > 0, giu: n < blocchi.length - 1, sposta: (verso) => spostaBlocco(indici, verso) })}</Table.Td>
      </Table.Tr>
    );
  };

  if (!modificabile) {
    return (
      <div className={`${classi.scorre} ${classi.riquadro}`}>
        <Table stickyHeader>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Descrizione</Table.Th>
              <Table.Th ta="right">Q.tà</Table.Th>
              <Table.Th ta="right">Prezzo</Table.Th>
              <Table.Th ta="right">Sconto</Table.Th>
              <Table.Th>IVA</Table.Th>
              <Table.Th ta="right">Imponibile</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {versione.righe.map((r) =>
              r.tipo === "sezione" ? (
                <Table.Tr key={r.id}>
                  <Table.Td colSpan={6} fw={700}>
                    {r.descrizione}
                  </Table.Td>
                </Table.Tr>
              ) : r.tipo === "testo" ? (
                <Table.Tr key={r.id}>
                  <Table.Td colSpan={6} c="dimmed" style={{ whiteSpace: "pre-wrap" }}>
                    {r.descrizione}
                  </Table.Td>
                </Table.Tr>
              ) : (
                <Table.Tr key={r.id}>
                  <Table.Td style={{ whiteSpace: "pre-wrap", paddingLeft: r.tipo === "voce_prodotto" ? 32 : undefined }}>
                    <Group gap="sm" align="flex-start" wrap="nowrap">
                      {r.tipo === "prodotto_configurato" && r.configurazione_id && (
                        <AnteprimaFinestra configurazioneId={r.configurazione_id} titolo={r.codice ?? "Finestra"} disegnoAllegato={r.disegno_documento_id} />
                      )}
                      <div>
                        {r.tipo === "prodotto_configurato" && (
                          <Text size="xs" c="dimmed">
                            {datiProdotto(r)}
                          </Text>
                        )}
                        {r.descrizione_essenziale ? <TestoEssenziale breve={r.descrizione_essenziale}>{r.descrizione}</TestoEssenziale> : r.descrizione}
                        {costi && <CostiRiga r={r} />}
                      </div>
                    </Group>
                  </Table.Td>
                  <Table.Td ta="right">
                    {numero(r.quantita)?.toLocaleString("it-IT")} {r.fatturata_per_pezzo ? "pz" : r.unita_misura}
                    {r.fatturata_per_pezzo && (
                      <Text size="xs" c="dimmed">
                        {metriDi(r, numero(r.fatturata_per_pezzo)!)} {r.unita_misura}
                      </Text>
                    )}
                  </Table.Td>
                  <Table.Td ta="right">
                    {r.prezzo_unitario !== null ? formattaEuro(numero(r.prezzo_unitario)!) : ""}
                    {r.fatturata_per_pezzo && <PrezzoAlMetro r={r} metri={numero(r.fatturata_per_pezzo)!} />}
                  </Table.Td>
                  <Table.Td ta="right">{numero(r.sconto_percentuale) ? `${numero(r.sconto_percentuale)!.toLocaleString("it-IT")}%` : ""}</Table.Td>
                  <Table.Td>{r.regime_iva ? REGIMI_IVA[r.regime_iva].split(" ")[0] : ""}</Table.Td>
                  <Table.Td ta="right">{r.imponibile !== null ? formattaEuro(numero(r.imponibile)!) : ""}</Table.Td>
                </Table.Tr>
              ),
            )}
          </Table.Tbody>
        </Table>
      </div>
    );
  }

  const larghezze = (
    <colgroup>
      <col style={{ width: 96 }} />
      <col />
      <col style={{ width: 36 }} />
      <col style={{ width: 52 }} />
      <col style={{ width: 40 }} />
      <col style={{ width: 92 }} />
      <col style={{ width: 48 }} />
      <col style={{ width: 68 }} />
      <col style={{ width: 84 }} />
      <col style={{ width: 50 }} />
      <col style={{ width: 110 }} />
      {costi && (
        <>
          <col style={{ width: 80 }} />
          <col style={{ width: 62 }} />
        </>
      )}
      <col style={{ width: 92 }} />
    </colgroup>
  );
  const intestazione = (
    <div style={{ position: "sticky", top: 0, zIndex: 2, background: "var(--mantine-color-gray-1)", paddingLeft: 221, paddingRight: 4 }}>
      {configura && prodotti.length > 0 && (
        <Checkbox
          style={{ position: "absolute", left: 6, top: 4 }}
          label="Seleziona tutte"
          checked={scelteInBlocco.length === prodotti.length}
          indeterminate={scelteInBlocco.length > 0 && scelteInBlocco.length < prodotti.length}
          onChange={(e) => setSpuntate(e.currentTarget.checked ? prodotti : [])}
        />
      )}
      <Table horizontalSpacing={4} verticalSpacing={2} fz="xs" style={{ tableLayout: "fixed" }}>
        {larghezze}
        <Table.Thead>
          <Table.Tr style={{ whiteSpace: "nowrap" }}>
            <Table.Th w={96}>Codice</Table.Th>
            <Table.Th>Descrizione</Table.Th>
            <Table.Th w={36} ta="right" title="Pezzi, per gli articoli a mq o a ml">
              Pz
            </Table.Th>
            <Table.Th w={52} ta="right">
              Qtà
            </Table.Th>
            <Table.Th w={40}>U.m.</Table.Th>
            <Table.Th w={92} ta="right">
              Prezzo
            </Table.Th>
            <Table.Th w={48} ta="right">
              Sc. %
            </Table.Th>
            <Table.Th w={68}>IVA</Table.Th>
            <Table.Th w={84} ta="right">
              Importo
            </Table.Th>
            <Table.Th w={50} ta="center" title="Nascondi nel PDF">
              No PDF
            </Table.Th>
            <Table.Th w={110}>Compreso in</Table.Th>
            {costi && (
              <>
                <Table.Th w={80} ta="right" title="Costo materiale per unità">
                  Materiale
                </Table.Th>
                <Table.Th w={62} ta="right" title="Ore officina per unità">
                  Ore off.
                </Table.Th>
              </>
            )}
            <Table.Th w={92} />
          </Table.Tr>
        </Table.Thead>
      </Table>
    </div>
  );

  return (
    <div className={`${classi.scorre} ${classi.riquadro}`} style={{ gap: 0 }}>
      {barra &&
        createPortal(
          <Group gap={4}>
            <Button variant="default" disabled={!prodotti.length} onClick={() => setChiuse(new Set(qualcunaChiusa ? [] : prodotti))}>
              {qualcunaChiusa ? "Apri tutte" : "Chiudi tutte"}
            </Button>
            {configura && (
              <Button variant="default" disabled={!scelteInBlocco.length} loading={salva.isPending} onClick={apriInBlocco}>
                Modifica selezionate{scelteInBlocco.length ? ` (${scelteInBlocco.length})` : ""}
              </Button>
            )}
            <Button variant="light" onClick={() => (setRighe([...righe, nuovaRiga("libera")]), setModificate(true))}>
              + Voce
            </Button>
            <Button variant="light" onClick={() => (setRighe([...righe, nuovaRiga("sezione")]), setModificate(true))}>
              + Titolo
            </Button>
            <Button variant="light" onClick={() => (setRighe([...righe, nuovaRiga("testo")]), setModificate(true))}>
              + Testo
            </Button>
            <Menu position="bottom-end">
              <Menu.Target>
                <Button>+ Prodotto dal Configuratore</Button>
              </Menu.Target>
              <Menu.Dropdown>
                <Menu.Item onClick={() => setScelta(true)}>Scegli tra le configurazioni salvate</Menu.Item>
                {configura && (
                  <Menu.Item
                    disabled={modificate}
                    title={modificate ? "Salva prima le righe" : undefined}
                    onClick={() => naviga(configuraNuovo(versione.preventivo_id, versione.id))}
                  >
                    Configura un prodotto nuovo{modificate ? " (salva prima le righe)" : ""}
                  </Menu.Item>
                )}
              </Menu.Dropdown>
            </Menu>
            <Button disabled={!modificate} loading={salva.isPending} onClick={() => salva.mutate()}>
              Salva righe
            </Button>
          </Group>,
          barra,
        )}
      <div style={{ minWidth: costi ? 1440 : 1220 }}>
        {intestazione}

        {/* Righe compatte come nel gestionale di Mattia (18/12/2026): per ogni prodotto disegno piccolo a sinistra e
          tabella fitta delle voci, testo completo sotto; voci libere in tabella, titoli e testi su una riga. */}
        <Stack gap={3} p={3}>
          {!righe.length && (
            <Text size="sm" c="dimmed">
              Nessuna riga. Aggiungi un prodotto dal Configuratore, una voce, un titolo o un testo.
            </Text>
          )}
          {blocchi.map((b) => {
            const i0 = b.righe[0];
            const r0 = righe[i0];
            if (b.tipo === "sezione" || b.tipo === "testo")
              return (
                <Group key={i0} gap={4} wrap="nowrap" align="flex-start" bg={b.tipo === "sezione" ? "gray.1" : undefined} p={2}>
                  <Text size="xs" c="dimmed" w={40} pt={4}>
                    {b.tipo === "sezione" ? "Titolo" : "Testo"}
                  </Text>
                  {b.tipo === "sezione" ? (
                    <TextInput
                      size="xs"
                      aria-label="Titolo"
                      style={{ flex: 1 }}
                      styles={{ input: { fontWeight: 700 } }}
                      value={r0.descrizione ?? ""}
                      onChange={(e) => cambia(i0, { descrizione: e.currentTarget.value })}
                    />
                  ) : (
                    <Textarea
                      size="xs"
                      aria-label="Testo"
                      autosize
                      minRows={1}
                      style={{ flex: 1 }}
                      value={r0.descrizione ?? ""}
                      onChange={(e) => cambia(i0, { descrizione: e.currentTarget.value })}
                    />
                  )}
                  {azioniRiga(i0)}
                </Group>
              );
            const chiave = r0.configurazione_id ?? r0.chiave ?? "";
            const chiusa = b.tipo === "prodotto" && chiuse.has(chiave);
            const tabella = (
              <div className={classi.cella}>
                <Table withTableBorder verticalSpacing={0} horizontalSpacing={4} fz="xs" style={{ tableLayout: "fixed" }}>
                  {larghezze}
                  <Table.Tbody>{chiusa ? rigaChiusa(b.righe) : b.righe.map((i) => rigaTabella(i))}</Table.Tbody>
                </Table>
              </div>
            );
            if (b.tipo === "voci")
              return (
                <div key={i0} style={{ paddingLeft: 218 }}>
                  {tabella}
                </div>
              );
            // Prodotto del Configuratore con le sue voci.
            const completo = r0.configurazione_id ? configurazioni[r0.configurazione_id]?.descrizione : undefined;
            const testo = (
              <Textarea
                size="xs"
                aria-label="Descrizione del prodotto"
                autosize
                minRows={2}
                styles={{ input: { background: "var(--mantine-color-gray-0)" } }}
                value={r0.descrizione ?? ""}
                onChange={(e) => cambia(i0, { descrizione: e.currentTarget.value })}
              />
            );
            return (
              <div key={i0} style={{ borderBottom: "1px solid var(--mantine-color-gray-4)", paddingBottom: 3 }}>
                <Group align="flex-start" gap={6} wrap="nowrap">
                  <Group gap={6} w={212} wrap="nowrap" align="flex-start" style={{ flexShrink: 0 }}>
                    {configura && r0.configurazione_id && (
                      <Checkbox
                        size="xs"
                        aria-label={`Seleziona ${r0.codice ?? "la posizione"}`}
                        checked={spuntate.includes(r0.configurazione_id)}
                        onChange={(e) => {
                          const id = r0.configurazione_id!;
                          const spunta = e.currentTarget.checked;
                          setSpuntate((s) => (spunta ? [...s, id] : s.filter((x) => x !== id)));
                        }}
                      />
                    )}
                    <ActionIcon
                      size="xs"
                      variant="subtle"
                      color="gray"
                      aria-label={chiusa ? "Apri la posizione" : "Chiudi la posizione"}
                      onClick={() => setChiuse(cambiaInsieme(chiuse, chiave))}
                    >
                      {chiusa ? "▸" : "▾"}
                    </ActionIcon>
                    {!chiusa && r0.configurazione_id && (
                      <div style={{ width: 66, flexShrink: 0 }}>
                        <AnteprimaFinestra configurazioneId={r0.configurazione_id} titolo={r0.codice ?? "Finestra"} disegnoAllegato={r0.disegno_documento_id} />
                      </div>
                    )}
                    <Stack gap={0} align="flex-start">
                      <Text size="xs" fw={600}>
                        {[r0.locale, misure(configurazioni[r0.configurazione_id ?? ""])].filter(Boolean).join(" · ")}
                      </Text>
                      {!chiusa && (
                        <>
                          {configurazioni[r0.configurazione_id ?? ""]?.esito_tecnico === "fuori_standard" && (
                            <Badge size="xs" color="orange">
                              fuori standard
                            </Badge>
                          )}
                          {configura && r0.configurazione_id && (
                            <Anchor
                              size="xs"
                              component="button"
                              type="button"
                              disabled={salva.isPending}
                              onClick={() => modificaProdotto(r0.configurazione_id!)}
                            >
                              Modifica
                            </Anchor>
                          )}
                          <Group gap={8}>
                            {r0.configurazione_id && (
                              <Anchor size="xs" component="button" type="button" onClick={() => setMisureDi(i0)}>
                                Misure
                              </Anchor>
                            )}
                            <Anchor size="xs" component="button" type="button" onClick={() => setTestiAperti(cambiaInsieme(testiAperti, chiave))}>
                              Testo
                            </Anchor>
                          </Group>
                        </>
                      )}
                    </Stack>
                  </Group>
                  <Stack gap={2} style={{ flex: 1, minWidth: 0 }}>
                    {tabella}
                    {!chiusa &&
                      testiAperti.has(chiave) &&
                      (completo ? (
                        <TestoCompleto testo={completo} usa={() => cambia(i0, { descrizione: completo })}>
                          {testo}
                        </TestoCompleto>
                      ) : (
                        testo
                      ))}
                  </Stack>
                </Group>
              </div>
            );
          })}
        </Stack>
      </div>

      {inBlocco && (
        <ModificaInBlocco
          versioneId={versione.id}
          posizioni={scelteInBlocco.map((id) => ({ configurazione_id: id, prodotto_id: configurazioni[id].prodotto_id }))}
          chiudi={() => setInBlocco(false)}
          fatto={() => (setInBlocco(false), setSpuntate([]))}
        />
      )}
      <FinestraMisure
        configurazione={misureDi !== null && righe[misureDi]?.configurazione_id ? (configurazioni[righe[misureDi].configurazione_id!] ?? null) : null}
        chiudi={() => setMisureDi(null)}
        conferma={(m) => misureDi !== null && cambiaMisure.mutate({ i: misureDi, m })}
        inCorso={cambiaMisure.isPending || salva.isPending}
      />
      <Modal opened={daEliminare !== null} onClose={() => setDaEliminare(null)} title="Eliminare la riga?">
        <Text size="sm" mb="md">
          {daEliminare !== null && righe[daEliminare]?.tipo === "prodotto_configurato"
            ? "Il prodotto esce dal preventivo con tutte le sue voci e i totali si ricalcolano. La configurazione resta salvata nel Configuratore."
            : "La riga esce dal preventivo e i totali si ricalcolano."}
        </Text>
        <Group justify="flex-end">
          <Button variant="default" onClick={() => setDaEliminare(null)}>
            Annulla
          </Button>
          <Button
            color="red"
            onClick={() => {
              if (daEliminare !== null) togli(daEliminare);
              setDaEliminare(null);
            }}
          >
            Elimina
          </Button>
        </Group>
      </Modal>
      <SceltaConfigurazione aperta={scelta} chiudi={() => setScelta(false)} scegli={aggiungiConfigurazione} />
    </div>
  );
}
