import { type ReactNode, useEffect, useRef, useState } from "react";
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
  Paper,
  SegmentedControl,
  Select,
  Stack,
  Table,
  Text,
  TextInput,
  Textarea,
  Title,
} from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate, useSearchParams } from "react-router-dom";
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
import { REGIMI_IVA, TIPI_RIGA, numero, opzioni } from "./etichette";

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
    disegno_documento_id: n.tipo === "prodotto_configurato" ? (prima.disegno_documento_id ?? null) : null,
    nascondi_pdf: prima.nascondi_pdf ?? n.nascondi_pdf,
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
  const c = numero(r.ore_montaggio ?? null);
  if (m === null && o === null && c === null) return null;
  const ore = (x: number | null) => (x ?? 0).toLocaleString("it-IT");
  return (
    <Group gap="xs" wrap="wrap">
      {r.costi_stimati && (
        <Badge size="xs" variant="light" color="gray" title="Costo e ore sono la stima automatica: correggili con i dati veri">
          stima
        </Badge>
      )}
      <Text size="xs" c="dimmed">
        Costo materiale {formattaEuro(m ?? 0)} · Ore officina {ore(o)} · Ore cantiere {ore(c)}
      </Text>
    </Group>
  );
}

// Il disegno arriva come testo SVG dal backend: si mostra come immagine (nessuno script viene eseguito).
export const immagine = (svg: string) => `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;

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
        src={immagine(data.interno)}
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
        <img src={immagine(lato === "interno" ? data.interno : data.esterno)} alt={titolo} style={{ width: "100%", maxHeight: "70vh", objectFit: "contain" }} />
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
  nascondi_pdf: r.nascondi_pdf ?? false,
  disegno_documento_id: r.disegno_documento_id ?? null,
  chiave: "id" in r && typeof r.id === "string" ? r.id : r.chiave,
  compresa_chiave: "compresa_in_id" in r ? (r.compresa_in_id as string | null) : (r.compresa_chiave ?? null),
});

const num = (v: string | number) => (v === "" ? null : Number(v));

/** Righe della versione (spec 04 §4.2, 4.2-bis, 4.2-ter). Modificabili solo in bozza; i totali li calcola il backend. */
export function Righe({ versione, modificabile }: { versione: Versione; modificabile: boolean }) {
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
        locale: v.tipo === "prodotto_configurato" ? (righe[i].locale ?? null) : null,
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
    if (!modificabile || divise.current === versione.id) return;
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
  }, [versione.id, modificabile]);
  // "Modifica" (14/12/2026): apre la configurazione nel Configuratore; al ritorno prodotto e voci si rifanno
  // con i nuovi prezzi (IVA e sconto restano). Le modifiche non salvate si salvano prima di uscire.
  const modificaProdotto = (cfgId: string) => {
    const vai = () => naviga(apriNelConfiguratore(cfgId, versione.preventivo_id, versione.id));
    if (modificate) salva.mutateAsync(righe).then(vai, () => undefined);
    else vai();
  };
  const duplica = (i: number) =>
    righe[i].tipo === "prodotto_configurato" && righe[i].configurazione_id ? duplicaProdotto.mutate(i) : inserisciDopo(i, { ...righe[i] });
  const aggiungiConfigurazione = (c: Configurazione) => {
    setConfigurazioni((x) => ({ ...x, [c.id]: c }));
    conProdotto(righe, c)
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

  if (!modificabile) {
    return (
      <Paper withBorder p="md">
        <Title order={4} mb="xs">
          Righe
        </Title>
        <Table>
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
                    {numero(r.quantita)?.toLocaleString("it-IT")} {r.unita_misura}
                  </Table.Td>
                  <Table.Td ta="right">{r.prezzo_unitario !== null ? formattaEuro(numero(r.prezzo_unitario)!) : ""}</Table.Td>
                  <Table.Td ta="right">{numero(r.sconto_percentuale) ? `${numero(r.sconto_percentuale)!.toLocaleString("it-IT")}%` : ""}</Table.Td>
                  <Table.Td>{r.regime_iva ? REGIMI_IVA[r.regime_iva].split(" ")[0] : ""}</Table.Td>
                  <Table.Td ta="right">{r.imponibile !== null ? formattaEuro(numero(r.imponibile)!) : ""}</Table.Td>
                </Table.Tr>
              ),
            )}
          </Table.Tbody>
        </Table>
      </Paper>
    );
  }

  return (
    <Paper withBorder p="md">
      <Group justify="space-between" mb="xs">
        <Title order={4}>Righe</Title>
        <Group gap="xs">
          <Button size="xs" variant="light" onClick={() => (setRighe([...righe, nuovaRiga("libera")]), setModificate(true))}>
            + Voce
          </Button>
          <Button size="xs" variant="light" onClick={() => (setRighe([...righe, nuovaRiga("sezione")]), setModificate(true))}>
            + Titolo
          </Button>
          <Button size="xs" variant="light" onClick={() => (setRighe([...righe, nuovaRiga("testo")]), setModificate(true))}>
            + Testo
          </Button>
          <Menu position="bottom-end">
            <Menu.Target>
              <Button size="xs">+ Prodotto dal Configuratore</Button>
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
        </Group>
      </Group>

      <Stack gap="xs">
        {!righe.length && (
          <Text size="sm" c="dimmed">
            Nessuna riga. Aggiungi un prodotto dal Configuratore, una voce, un titolo o un testo.
          </Text>
        )}
        {righe.map((r, i) => (
          <Paper key={i} withBorder p="xs" ml={r.tipo === "voce_prodotto" ? "xl" : undefined} bg={r.tipo === "sezione" ? "gray.0" : undefined}>
            <Group align="flex-start" gap="xs" wrap="nowrap">
              <Stack gap={0}>
                <ActionIcon size="sm" variant="subtle" color="gray" aria-label="Su" disabled={i === 0} onClick={() => sposta(i, -1)}>
                  ▲
                </ActionIcon>
                <ActionIcon size="sm" variant="subtle" color="gray" aria-label="Giù" disabled={i === righe.length - 1} onClick={() => sposta(i, 1)}>
                  ▼
                </ActionIcon>
              </Stack>
              {r.tipo === "prodotto_configurato" && r.configurazione_id && (
                <AnteprimaFinestra configurazioneId={r.configurazione_id} titolo={r.codice ?? "Finestra"} disegnoAllegato={r.disegno_documento_id} />
              )}
              <Stack gap={4} style={{ flex: 1 }}>
                {r.tipo === "prodotto_configurato" ? (
                  <Group gap="xs">
                    <Text size="xs" c="dimmed">
                      Prodotto configurato · {datiProdotto(r)}
                      {numero(r.prezzo_listino) !== null && ` · listino ${formattaEuro(numero(r.prezzo_listino)!)}`}
                    </Text>
                    {r.configurazione_id && configurazioni[r.configurazione_id]?.esito_tecnico === "fuori_standard" && (
                      <Badge size="xs" color="orange" title="Prima dell'invio serve la validazione dell'Amministratore">
                        fuori standard
                      </Badge>
                    )}
                  </Group>
                ) : r.tipo === "voce_prodotto" ? (
                  <Text size="xs" c="dimmed">
                    Voce di {r.codice}
                    {numero(r.prezzo_listino) !== null && ` · listino ${formattaEuro(numero(r.prezzo_listino)!)}`}
                  </Text>
                ) : (
                  <Text size="xs" c="dimmed">
                    {TIPI_RIGA[r.tipo as keyof typeof TIPI_RIGA] ?? r.tipo}
                  </Text>
                )}
                {r.tipo === "sezione" ? (
                  <TextInput aria-label="Titolo" value={r.descrizione ?? ""} onChange={(e) => cambia(i, { descrizione: e.currentTarget.value })} />
                ) : (
                  (() => {
                    const testo = (
                      <Textarea
                        aria-label="Descrizione"
                        autosize
                        minRows={1}
                        value={r.descrizione ?? ""}
                        onChange={(e) => cambia(i, { descrizione: e.currentTarget.value })}
                      />
                    );
                    const completo = r.configurazione_id ? configurazioni[r.configurazione_id]?.descrizione : undefined;
                    return r.tipo === "prodotto_configurato" && completo ? (
                      <TestoCompleto testo={completo} usa={() => cambia(i, { descrizione: completo })}>
                        {testo}
                      </TestoCompleto>
                    ) : (
                      testo
                    );
                  })()
                )}
                {(r.tipo === "libera" || r.tipo === "prodotto_configurato" || r.tipo === "voce_prodotto") && (
                  <Group gap="xs" align="flex-end">
                    <TextInput
                      label="Codice"
                      w={140}
                      value={r.codice ?? ""}
                      onChange={(e) => cambia(i, { codice: e.currentTarget.value || null })}
                    />
                    <NumberInput
                      label="Quantità"
                      w={90}
                      min={0}
                      decimalSeparator=","
                      value={r.quantita ?? ""}
                      onChange={(v) => cambia(i, { quantita: num(v) })}
                    />
                    <TextInput
                      label="U.m."
                      w={60}
                      value={r.unita_misura ?? ""}
                      onChange={(e) => cambia(i, { unita_misura: e.currentTarget.value || null })}
                    />
                    <NumberInput
                      label="Prezzo unitario"
                      w={130}
                      min={0}
                      decimalScale={2}
                      decimalSeparator=","
                      thousandSeparator="."
                      prefix="€ "
                      value={r.prezzo_unitario ?? ""}
                      onChange={(v) => cambia(i, { prezzo_unitario: num(v) })}
                    />
                    <NumberInput
                      label="Sconto %"
                      w={90}
                      min={0}
                      max={100}
                      decimalSeparator=","
                      value={r.sconto_percentuale ?? ""}
                      onChange={(v) => cambia(i, { sconto_percentuale: num(v) })}
                    />
                    <Select
                      label="IVA"
                      w={240}
                      allowDeselect={false}
                      data={opzioni(REGIMI_IVA)}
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
                        label="Valore del bene"
                        w={140}
                        min={0}
                        decimalScale={2}
                        decimalSeparator=","
                        thousandSeparator="."
                        prefix="€ "
                        value={r.valore_bene_significativo ?? ""}
                        onChange={(v) => cambia(i, { valore_bene_significativo: num(v), bene_significativo: true })}
                      />
                    )}
                    {r.regime_iva === "mista_10_22" && <Checkbox label="Bene significativo" checked readOnly />}
                  </Group>
                )}
                {r.tipo !== "sezione" && r.tipo !== "testo" && (
                  <Group gap="md" align="flex-end">
                    <Checkbox
                      label="Nascondi nel PDF"
                      checked={!!r.nascondi_pdf}
                      onChange={(e) => cambia(i, { nascondi_pdf: e.currentTarget.checked })}
                    />
                    <Select
                      size="xs"
                      w={280}
                      placeholder="Importo compreso in…"
                      clearable
                      data={righe
                        .map((x, j) => ({ x, j }))
                        .filter(({ x, j }) => j !== i && x.chiave && !x.compresa_chiave && x.tipo !== "sezione" && x.tipo !== "testo")
                        .map(({ x, j }) => ({ value: x.chiave!, label: `Compreso in: ${j + 1}. ${(x.descrizione ?? "").split("\n")[0].slice(0, 40)}` }))}
                      value={r.compresa_chiave ?? null}
                      onChange={(v) => cambia(i, { compresa_chiave: v })}
                    />
                  </Group>
                )}
                {costi && (r.tipo === "libera" || r.tipo === "prodotto_configurato" || r.tipo === "voce_prodotto") && (
                  <Stack gap={4}>
                    <Group gap="xs" align="flex-end">
                      <NumberInput
                        label="Costo materiale"
                        w={130}
                        min={0}
                        decimalScale={2}
                        decimalSeparator=","
                        thousandSeparator="."
                        prefix="€ "
                        value={r.costo_materiale ?? ""}
                        onChange={(v) => cambia(i, { costo_materiale: num(v), costi_stimati: false })}
                      />
                      <NumberInput
                        label="Ore officina"
                        w={100}
                        min={0}
                        decimalScale={2}
                        decimalSeparator=","
                        value={r.ore_officina ?? ""}
                        onChange={(v) => cambia(i, { ore_officina: num(v), costi_stimati: false })}
                      />
                      <NumberInput
                        label="Ore cantiere"
                        w={110}
                        min={0}
                        decimalScale={2}
                        decimalSeparator=","
                        value={r.ore_montaggio ?? ""}
                        onChange={(v) => cambia(i, { ore_montaggio: num(v), costi_stimati: false })}
                      />
                    </Group>
                    {r.costi_stimati && (
                      <Badge size="xs" variant="light" color="gray" title="Costo e ore sono la stima automatica: correggili con i dati veri">
                        stima
                      </Badge>
                    )}
                  </Stack>
                )}
              </Stack>
              <Stack gap={4} align="center">
                <Button size="compact-xs" variant="light" color="red" disabled={salva.isPending} onClick={() => setDaEliminare(i)}>
                  Elimina
                </Button>
                {configura && r.tipo === "prodotto_configurato" && r.configurazione_id && (
                  <Button size="compact-xs" variant="light" loading={salva.isPending} onClick={() => modificaProdotto(r.configurazione_id!)}>
                    Modifica
                  </Button>
                )}
                {r.tipo === "prodotto_configurato" && r.configurazione_id && (
                  <Button size="compact-xs" variant="subtle" onClick={() => setMisureDi(i)}>
                    Modifica misure
                  </Button>
                )}
                <Button
                  size="compact-xs"
                  variant="subtle"
                  loading={duplicaProdotto.isPending && duplicaProdotto.variables === i}
                  onClick={() => duplica(i)}
                >
                  Duplica
                </Button>
              </Stack>
            </Group>
          </Paper>
        ))}
      </Stack>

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

      <Group justify="space-between" mt="sm">
        <Text size="xs" c="dimmed">
          Sconto massimo 20% rispetto al prezzo di listino; oltre serve l'Amministratore.
        </Text>
        <Button disabled={!modificate} loading={salva.isPending} onClick={() => salva.mutate()}>
          Salva righe
        </Button>
      </Group>
    </Paper>
  );
}
