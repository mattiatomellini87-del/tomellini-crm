import { useEffect, useMemo, useState } from "react";
import { createPortal } from "react-dom";
import { Box, Button, Checkbox, Group, Menu, Modal, Stack, Table, Text, TextInput } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { immagineSvg } from "../../core/disegni";
import { Foglio, SchedaElenco, useTelefono } from "../../core/Telefono";
import { useUtente } from "../../core/autenticazione";
import { formattaEuro } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import {
  apriNelConfiguratore,
  configuraNuovo,
  controlloPdf,
  duplicaConfigurazione,
  leggiDisegno,
  puoConfigurare,
  salvaRighe,
  vedeCosti,
  vociConfigurazione,
  type Configurazione,
  type DatiRiga,
  type Riga,
  type Versione,
} from "./api";
import { AvvisiPrezzi, SceltaPosizione, TastoPrezzi } from "./BasePrezzi";
import { DaAllegati, ImmagineAllegato } from "./DaAllegati";
import { ModificaInBlocco, type PosizioneScelta } from "./ModificaInBlocco";
import { numero } from "./etichette";
import { OreCantiere } from "./OreCantiere";
import { SceltaConfigurazione, conProdotto, datiDi } from "./Righe";
import classi from "./preventivo.module.css";

/** Una posizione del Riepilogo: un prodotto con le sue voci, una riga con importo, oppure un titolo o un testo. */
interface Posizione {
  righe: Riga[];
  numero: number | null; // solo prodotti e righe con importo
}

const CON_IMPORTO = new Set(["prodotto_configurato", "libera", "sconto", "voce_prodotto"]);

function posizioniDi(righe: Riga[]): Posizione[] {
  const posizioni: Posizione[] = [];
  let n = 0;
  for (const r of righe) {
    const ultima = posizioni[posizioni.length - 1];
    if (r.tipo === "voce_prodotto" && ultima && ultima.righe[0].configurazione_id === r.configurazione_id) {
      ultima.righe.push(r);
      continue;
    }
    posizioni.push({ righe: [r], numero: CON_IMPORTO.has(r.tipo) ? ++n : null });
  }
  return posizioni;
}

const somma = (righe: Riga[]) => righe.reduce((s, r) => s + (numero(r.imponibile) ?? 0), 0);
const euro = (v: number) => formattaEuro(v);
const mqDi = (p: Posizione): number | null => {
  const r = p.righe[0];
  const c = r.configurazione_snapshot;
  if (r.tipo === "prodotto_configurato" && c) return ((c.larghezza_mm * c.altezza_mm) / 1e6) * (numero(r.quantita) ?? 1);
  if ((r.unita_misura ?? "").toLowerCase().replace(/[^a-z]/g, "") === "mq") return numero(r.quantita);
  return null;
};
const nomeDi = (r: Riga) => {
  const testo = (r.tipo === "prodotto_configurato" ? r.descrizione_essenziale || r.descrizione : r.descrizione) ?? "";
  return testo.split(/\n| · /)[0] || r.configurazione_snapshot?.prodotto_nome || "";
};
const mq = (v: number) => v.toLocaleString("it-IT", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

function Disegno({ configurazioneId, disegnoAllegato }: { configurazioneId: string; disegnoAllegato?: string | null }) {
  const { data } = useQuery({
    queryKey: ["preventivi", "disegno", configurazioneId],
    queryFn: () => leggiDisegno(configurazioneId),
    staleTime: Infinity,
  });
  if (!data) return null;
  // Prodotti senza disegno (persiane, porte, tende…): il disegno dell'allegato, se c'è (§4.8).
  if (!data.interno) return disegnoAllegato ? <ImmagineAllegato documentoId={disegnoAllegato} /> : null;
  return (
    <img src={immagineSvg(data.interno)} alt="Disegno della finestra" style={{ width: "100%", height: "100%", objectFit: "contain", display: "block" }} />
  );
}

/** Locale della posizione: si salva uscendo dal campo. */
function CampoLocale({ valore, salva, largo }: { valore: string; salva: (v: string) => void; largo?: boolean }) {
  const [testo, setTesto] = useState(valore);
  useEffect(() => setTesto(valore), [valore]);
  return (
    <TextInput
      size="xs"
      className={largo ? undefined : classi.cella}
      label={largo ? "Locale" : undefined}
      w={largo ? "100%" : 170}
      value={testo}
      placeholder="—"
      onChange={(e) => setTesto(e.currentTarget.value)}
      onBlur={() => testo.trim() !== valore && salva(testo.trim())}
      onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
    />
  );
}

/** Riepilogo delle posizioni (spec 04 §4.2-quinquies, 16/12/2026): elenco, disegno e descrizione della riga scelta, totali. */
export function Riepilogo({
  versione,
  modificabile,
  vaiAlleRighe,
  barra,
}: {
  versione: Versione;
  modificabile: boolean;
  vaiAlleRighe: () => void;
  barra: HTMLElement | null;
}) {
  const qc = useQueryClient();
  const naviga = useNavigate();
  const ruolo = useUtente().ruolo;
  const configura = puoConfigurare(ruolo);
  const posizioni = useMemo(() => posizioniDi(versione.righe), [versione.righe]);
  const telefono = useTelefono();
  const [foglio, setFoglio] = useState(false);
  const [scelta, setScelta] = useState(0);
  const [sceltaCfg, setSceltaCfg] = useState(false);
  const [daEliminare, setDaEliminare] = useState(false);
  const [daAllegati, setDaAllegati] = useState(false);
  // Posizioni spuntate per la modifica in blocco (§4.2-septies): solo i prodotti del Configuratore.
  const [spuntate, setSpuntate] = useState<string[]>([]);
  const [inBlocco, setInBlocco] = useState(false);
  const conCaselle = modificabile && configura;
  const conPrezzi = vedeCosti(ruolo) && versione.righe.some((r) => r.tipo === "prodotto_configurato");
  const conDetrazione = modificabile && versione.layout === "casa" && !!versione.detrazione_percentuale;
  const { data: controllo } = useQuery({
    queryKey: ["preventivi", "controllo-pdf", versione.id],
    queryFn: () => controlloPdf(versione.id),
    enabled: conDetrazione,
  });
  const colonne = 7 + (conCaselle ? 1 : 0) + (conPrezzi ? 1 : 0) + (conDetrazione ? 1 : 0); // senza l'importo
  const prodotti: PosizioneScelta[] = posizioni.flatMap(({ righe: [r] }) =>
    r.tipo === "prodotto_configurato" && r.configurazione_id && r.configurazione_snapshot
      ? [{ configurazione_id: r.configurazione_id, prodotto_id: r.configurazione_snapshot.prodotto_id }]
      : [],
  );
  const scelte = prodotti.filter((p) => spuntate.includes(p.configurazione_id));
  const corrente = posizioni[Math.min(scelta, posizioni.length - 1)];

  const salva = useMutation({
    mutationFn: (righe: DatiRiga[]) => salvaRighe(versione.id, righe),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["preventivi"] }),
    onError: avvisaErrore,
  });
  const dati = (lista: Posizione[]) => lista.flatMap((p) => p.righe.map(datiDi));

  const cambia = (i: number, d: Partial<DatiRiga>) => {
    const lista = dati(posizioni);
    const primo = posizioni.slice(0, i).reduce((s, p) => s + p.righe.length, 0);
    lista[primo] = { ...lista[primo], ...d };
    salva.mutate(lista);
  };
  const cambiaLocale = (i: number, locale: string) => cambia(i, { locale: locale || null });
  const casellaDetrazione = (i: number, etichetta?: string) => {
    const r = posizioni[i].righe[0];
    return (
      <Checkbox
        size={etichetta ? "sm" : "xs"}
        label={etichetta}
        aria-label={`Posizione ${posizioni[i].numero} in detrazione`}
        checked={controllo?.detraibili.includes(r.id) ?? false}
        disabled={!controllo || salva.isPending}
        onChange={(e) => cambia(i, { detraibile: e.currentTarget.checked })}
      />
    );
  };
  const sposta = (verso: -1 | 1) => {
    const j = scelta + verso;
    if (j < 0 || j >= posizioni.length) return;
    const lista = [...posizioni];
    [lista[scelta], lista[j]] = [lista[j], lista[scelta]];
    salva.mutate(dati(lista), { onSuccess: () => setScelta(j) });
  };
  const elimina = () => {
    salva.mutate(dati(posizioni.filter((_, i) => i !== scelta)), {
      onSuccess: () => {
        setDaEliminare(false);
        setScelta((s) => Math.max(0, s - 1));
        avvisaOk("Posizione eliminata");
      },
    });
  };
  const duplica = useMutation({
    mutationFn: async () => {
      const p = corrente;
      let copie: DatiRiga[];
      if (p.righe[0].tipo === "prodotto_configurato" && p.righe[0].configurazione_id) {
        const c = await duplicaConfigurazione(p.righe[0].configurazione_id);
        const voci = await vociConfigurazione(c.id);
        const primo = datiDi(p.righe[0]);
        copie = voci.map((v) => ({
          ...v,
          regime_iva: primo.regime_iva ?? v.regime_iva,
          base_prezzo: primo.base_prezzo,
          sconto_percentuale: primo.sconto_percentuale,
          locale: v.tipo === "prodotto_configurato" ? (primo.locale ?? null) : null,
          detraibile: v.tipo === "prodotto_configurato" ? (primo.detraibile ?? null) : null,
          disegno_documento_id: v.tipo === "prodotto_configurato" ? (primo.disegno_documento_id ?? null) : null,
          compresa_chiave: primo.compresa_chiave ?? null,
        }));
      } else copie = p.righe.map(datiDi);
      const prima = posizioni.slice(0, scelta + 1);
      const dopo = posizioni.slice(scelta + 1);
      await salvaRighe(versione.id, [...dati(prima), ...copie, ...dati(dopo)]);
    },
    onSuccess: () => {
      setScelta((s) => s + 1);
      avvisaOk("Posizione duplicata");
      qc.invalidateQueries({ queryKey: ["preventivi"] });
    },
    onError: avvisaErrore,
  });
  const modifica = () => {
    const r = corrente?.righe[0];
    if (r?.tipo === "prodotto_configurato" && r.configurazione_id && configura)
      naviga(apriNelConfiguratore(r.configurazione_id, versione.preventivo_id, versione.id));
    else vaiAlleRighe();
  };
  const aggiungiConfigurazione = (c: Configurazione) =>
    // Una copia solo per questo preventivo: modificarla non tocca gli altri (§4.2-undecies).
    duplicaConfigurazione(c.id)
      .then((copia) => conProdotto(versione.righe.map(datiDi), copia))
      .then((nuove) => salva.mutateAsync(nuove))
      .then(() => {
        setScelta(posizioni.length);
        avvisaOk("Prodotto nel preventivo");
      })
      .catch(avvisaErrore);
  const aggiungiLibera = () =>
    salva.mutate(
      [
        ...versione.righe.map(datiDi),
        {
          tipo: "libera", codice: null, descrizione: "Nuova voce", unita_misura: "pz", quantita: 1, prezzo_listino: null,
          prezzo_unitario: 0, sconto_percentuale: null, regime_iva: "ordinaria_22", bene_significativo: false,
          valore_bene_significativo: null, configurazione_id: null,
        },
      ],
      { onSuccess: vaiAlleRighe },
    );

  const conImporto = posizioni.filter((p) => p.numero !== null);
  const totQta = conImporto.reduce((s, p) => s + (numero(p.righe[0].quantita) ?? 0), 0);
  const totMq = conImporto.reduce((s, p) => s + (mqDi(p) ?? 0), 0);
  const totAcc = conImporto.reduce((s, p) => s + somma(p.righe.slice(1)), 0);
  const totPos = conImporto.reduce((s, p) => s + somma(p.righe), 0);
  const occupato = salva.isPending || duplica.isPending;
  const primo = corrente?.righe[0];
  const descrizione = corrente
    ? [primo?.descrizione?.replace(/ · /g, "\n"), ...corrente.righe.slice(1).map((r) => r.descrizione)].filter(Boolean).join("\n")
    : "";

  const finestre = (
    <>
      {inBlocco && (
        <ModificaInBlocco
          versioneId={versione.id}
          posizioni={scelte}
          chiudi={() => setInBlocco(false)}
          fatto={() => (setInBlocco(false), setSpuntate([]))}
        />
      )}
      {daAllegati && <DaAllegati versioneId={versione.id} chiudi={() => setDaAllegati(false)} />}
      <SceltaConfigurazione aperta={sceltaCfg} chiudi={() => setSceltaCfg(false)} scegli={aggiungiConfigurazione} />
      <Modal opened={daEliminare} onClose={() => setDaEliminare(false)} title="Elimina riga">
        <Text size="sm" mb="md">
          Vuoi togliere la posizione {corrente?.numero ?? ""} «{corrente ? nomeDi(corrente.righe[0]) : ""}» dal preventivo? Per i prodotti la
          configurazione resta salvata nel Configuratore.
        </Text>
        <Group justify="flex-end">
          <Button variant="default" onClick={() => setDaEliminare(false)}>
            Annulla
          </Button>
          <Button color="red" loading={salva.isPending} onClick={elimina}>
            Elimina
          </Button>
        </Group>
      </Modal>
    </>
  );

  if (telefono)
    return (
      <div className={classi.telefono}>
        <Box mb={8}>
          <TastoPrezzi versione={versione} modificabile={modificabile} />
        </Box>
        {posizioni.map((p, i) => {
          const r = p.righe[0];
          if (p.numero === null)
            return (
              <Text key={r.id} fz={14} fw={r.tipo === "sezione" ? 700 : 500} my={8} onClick={() => (setScelta(i), setFoglio(true))}>
                {r.descrizione}
              </Text>
            );
          return (
            <SchedaElenco
              key={r.id}
              titolo={`${p.numero}. ${nomeDi(r)}`}
              destra={euro(somma(p.righe))}
              sotto={[r.locale, `${numero(r.quantita)?.toLocaleString("it-IT") ?? ""} ${r.unita_misura ?? "pz"}`, mqDi(p) === null ? null : `${mq(mqDi(p)!)} mq`].filter(Boolean).join(" · ")}
              onClick={() => (setScelta(i), setFoglio(true))}
            />
          );
        })}
        {!posizioni.length && <Text c="dimmed">Nessuna posizione.</Text>}
        <AvvisiPrezzi versione={versione} modificabile={modificabile} />
        {vedeCosti(ruolo) && <OreCantiere versione={versione} modificabile={modificabile} />}
        <div className={classi.totaleTelefono}>
          <div>
            <Text fz={11} c="dimmed">
              Imponibile {euro(numero(versione.totale_imponibile) ?? 0)} · IVA {euro(numero(versione.totale_iva) ?? 0)}
            </Text>
            <Text fz={18} fw={700}>
              {euro(numero(versione.totale) ?? 0)}
            </Text>
          </div>
          {modificabile && (
            <Menu position="top-end">
              <Menu.Target>
                <Button loading={occupato}>+ Aggiungi</Button>
              </Menu.Target>
              <Menu.Dropdown>
                <Menu.Item fz={15} onClick={() => setSceltaCfg(true)}>Configurazione salvata</Menu.Item>
                {configura && <Menu.Item fz={15} onClick={() => naviga(configuraNuovo(versione.preventivo_id, versione.id))}>Configura un prodotto nuovo</Menu.Item>}
                {configura && <Menu.Item fz={15} onClick={() => setDaAllegati(true)}>Da allegati</Menu.Item>}
                <Menu.Item fz={15} onClick={aggiungiLibera}>Riga libera</Menu.Item>
              </Menu.Dropdown>
            </Menu>
          )}
        </div>
        <Foglio aperto={foglio} chiudi={() => setFoglio(false)} titolo={<b>{corrente ? `${corrente.numero ? `${corrente.numero}. ` : ""}${nomeDi(corrente.righe[0])}` : ""}</b>}>
          {primo?.tipo === "prodotto_configurato" && primo.configurazione_id && (
            <Box h={200}>
              <Disegno configurazioneId={primo.configurazione_id} disegnoAllegato={primo.disegno_documento_id} />
            </Box>
          )}
          {primo && corrente.numero !== null && (
            <div className={classi.importo}>
              <Text fz={14}>
                {[primo.locale, `${numero(primo.quantita)?.toLocaleString("it-IT") ?? ""} ${primo.unita_misura ?? "pz"}`].filter(Boolean).join(" · ")}
              </Text>
              <Text fz={16} fw={700}>
                {euro(somma(corrente.righe))}
              </Text>
            </div>
          )}
          {primo?.tipo === "prodotto_configurato" && primo.configurazione_id && (
            <SceltaPosizione versione={versione} configurazioneId={primo.configurazione_id} modificabile={modificabile} />
          )}
          {primo && descrizione !== nomeDi(primo) && (
            <Text fz={13} style={{ whiteSpace: "pre-wrap", maxHeight: 160, overflow: "auto" }}>
              {descrizione}
            </Text>
          )}
          {modificabile && corrente && corrente.numero !== null && (
            <CampoLocale largo valore={primo?.locale ?? ""} salva={(v) => cambiaLocale(Math.min(scelta, posizioni.length - 1), v)} />
          )}
          {conDetrazione && corrente && corrente.numero !== null && casellaDetrazione(Math.min(scelta, posizioni.length - 1), "In detrazione")}
          {modificabile && (
            <>
              <Button disabled={occupato} onClick={modifica}>Modifica</Button>
              <Button variant="default" disabled={occupato} onClick={() => duplica.mutate()}>Duplica</Button>
              <Group gap={8} className={classi.affiancati}>
                <Button variant="default" disabled={scelta === 0 || occupato} onClick={() => sposta(-1)}>↑ Sposta su</Button>
                <Button variant="default" disabled={scelta >= posizioni.length - 1 || occupato} onClick={() => sposta(1)}>↓ Sposta giù</Button>
              </Group>
              <Button color="red" variant="light" disabled={occupato} onClick={() => setDaEliminare(true)}>Elimina riga</Button>
            </>
          )}
        </Foglio>
        {finestre}
      </div>
    );

  return (
    <div className={classi.riepilogo}>
      <div className={`${classi.scorre} ${classi.riquadro}`}>
        <Table highlightOnHover stickyHeader verticalSpacing={1} miw={720}>
          <Table.Thead>
            <Table.Tr>
              {conCaselle && (
                <Table.Th w={32}>
                  <Checkbox
                    size="xs"
                    aria-label="Seleziona tutte"
                    title="Seleziona tutte"
                    disabled={!prodotti.length}
                    checked={prodotti.length > 0 && scelte.length === prodotti.length}
                    indeterminate={scelte.length > 0 && scelte.length < prodotti.length}
                    onChange={(e) => setSpuntate(e.currentTarget.checked ? prodotti.map((p) => p.configurazione_id) : [])}
                  />
                </Table.Th>
              )}
              <Table.Th>Pos.</Table.Th>
              <Table.Th>Voce</Table.Th>
              <Table.Th>Locale</Table.Th>
              {conDetrazione && <Table.Th title="Posizioni contate nella detrazione">Detr.</Table.Th>}
              {conPrezzi && <Table.Th>Prezzo</Table.Th>}
              <Table.Th ta="right">Qtà</Table.Th>
              <Table.Th ta="right">Mq</Table.Th>
              <Table.Th ta="right">Sconto</Table.Th>
              <Table.Th ta="right">Accessori</Table.Th>
              <Table.Th ta="right">Importo</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {!posizioni.length && (
              <Table.Tr>
                <Table.Td colSpan={colonne + 1} c="dimmed">
                  Nessuna posizione. Aggiungi un prodotto dal Configuratore o una riga.
                </Table.Td>
              </Table.Tr>
            )}
            {posizioni.map((p, i) => {
              const r = p.righe[0];
              const m = mqDi(p);
              const sconto = numero(r.sconto_percentuale);
              return (
                <Table.Tr
                  key={r.id}
                  bg={i === scelta ? "var(--mantine-color-blue-light)" : undefined}
                  style={{ cursor: "pointer" }}
                  onClick={() => setScelta(i)}
                  onDoubleClick={() => modificabile && (setScelta(i), modifica())}
                >
                  {conCaselle && (
                    <Table.Td onClick={(e) => e.stopPropagation()} onDoubleClick={(e) => e.stopPropagation()}>
                      {r.tipo === "prodotto_configurato" && r.configurazione_id && (
                        <Checkbox
                          size="xs"
                          aria-label={`Seleziona la posizione ${p.numero}`}
                          checked={spuntate.includes(r.configurazione_id)}
                          onChange={(e) => {
                            const id = r.configurazione_id!;
                            const spunta = e.currentTarget.checked;
                            setSpuntate((s) => (spunta ? [...s, id] : s.filter((x) => x !== id)));
                          }}
                        />
                      )}
                    </Table.Td>
                  )}
                  <Table.Td>{p.numero ?? ""}</Table.Td>
                  {p.numero === null ? (
                    <Table.Td colSpan={colonne - (conCaselle ? 1 : 0)} fw={r.tipo === "sezione" ? 700 : undefined} c={r.tipo === "testo" ? "dimmed" : undefined}>
                      {r.descrizione}
                    </Table.Td>
                  ) : (
                    <>
                      <Table.Td>{nomeDi(r)}</Table.Td>
                      <Table.Td>
                        {modificabile ? <CampoLocale valore={r.locale ?? ""} salva={(v) => cambiaLocale(i, v)} /> : r.locale}
                      </Table.Td>
                      {conDetrazione && (
                        <Table.Td onClick={(e) => e.stopPropagation()} onDoubleClick={(e) => e.stopPropagation()}>
                          {casellaDetrazione(i)}
                        </Table.Td>
                      )}
                      {conPrezzi && (
                        <Table.Td onClick={(e) => e.stopPropagation()} onDoubleClick={(e) => e.stopPropagation()}>
                          {r.tipo === "prodotto_configurato" && r.configurazione_id && (
                            <SceltaPosizione versione={versione} configurazioneId={r.configurazione_id} modificabile={modificabile} />
                          )}
                        </Table.Td>
                      )}
                      <Table.Td ta="right">{numero(r.quantita)?.toLocaleString("it-IT") ?? ""}</Table.Td>
                      <Table.Td ta="right">{m === null ? "" : mq(m)}</Table.Td>
                      <Table.Td ta="right">{sconto ? `${sconto.toLocaleString("it-IT")}%` : ""}</Table.Td>
                      <Table.Td ta="right">{p.righe.length > 1 ? euro(somma(p.righe.slice(1))) : ""}</Table.Td>
                      <Table.Td ta="right" fw={600}>
                        {euro(somma(p.righe))}
                      </Table.Td>
                    </>
                  )}
                </Table.Tr>
              );
            })}
          </Table.Tbody>
          {conImporto.length > 0 && (
            <Table.Tfoot>
              <Table.Tr fw={700}>
                <Table.Td colSpan={colonne - 4} />
                <Table.Td ta="right">{totQta.toLocaleString("it-IT")}</Table.Td>
                <Table.Td ta="right">{mq(totMq)}</Table.Td>
                <Table.Td />
                <Table.Td ta="right">{euro(totAcc)}</Table.Td>
                <Table.Td ta="right">{euro(totPos)}</Table.Td>
              </Table.Tr>
            </Table.Tfoot>
          )}
        </Table>
      </div>

      <div className={classi.lato}>
        <Box className={classi.riquadro} h={300} p={4}>
          {primo?.tipo === "prodotto_configurato" && primo.configurazione_id ? (
            <Disegno configurazioneId={primo.configurazione_id} disegnoAllegato={primo.disegno_documento_id} />
          ) : null}
        </Box>
        <Box className={classi.riquadro} style={{ flex: 1, whiteSpace: "pre-wrap", overflow: "auto" }} p="xs">
          <Text size="xs">{descrizione}</Text>
        </Box>
        <AvvisiPrezzi versione={versione} modificabile={modificabile} />
        {vedeCosti(ruolo) && <OreCantiere versione={versione} modificabile={modificabile} />}
        <Stack gap={2} className={classi.riquadro} p="xs">
          <Group justify="space-between">
            <Text size="sm">Totale posizioni</Text>
            <Text size="sm">{euro(totPos)}</Text>
          </Group>
          {numero(versione.sconto_percentuale) ? (
            <Group justify="space-between">
              <Text size="sm">Sconto {numero(versione.sconto_percentuale)!.toLocaleString("it-IT")}%</Text>
              <Text size="sm">− {euro(totPos - (numero(versione.totale_imponibile) ?? 0))}</Text>
            </Group>
          ) : null}
          <Group justify="space-between">
            <Text size="sm">Imponibile</Text>
            <Text size="sm">{euro(numero(versione.totale_imponibile) ?? 0)}</Text>
          </Group>
          <Group justify="space-between">
            <Text size="sm">IVA</Text>
            <Text size="sm">{euro(numero(versione.totale_iva) ?? 0)}</Text>
          </Group>
          <Group justify="space-between" style={{ borderTop: "1px solid var(--mantine-color-default-border)" }} pt={4}>
            <Text fw={700}>Totale preventivo</Text>
            <Text fw={700}>{euro(numero(versione.totale) ?? 0)}</Text>
          </Group>
        </Stack>
      </div>

      {modificabile &&
        barra &&
        createPortal(
          <Group gap={4}>
            <Menu position="bottom-start">
              <Menu.Target>
                <Button loading={occupato}>+ Aggiungi riga</Button>
              </Menu.Target>
              <Menu.Dropdown>
                <Menu.Item onClick={() => setSceltaCfg(true)}>Prodotto: scegli tra le configurazioni salvate</Menu.Item>
                {configura && (
                  <Menu.Item onClick={() => naviga(configuraNuovo(versione.preventivo_id, versione.id))}>Prodotto: configura un prodotto nuovo</Menu.Item>
                )}
                <Menu.Item onClick={aggiungiLibera}>Riga libera</Menu.Item>
              </Menu.Dropdown>
            </Menu>
            {configura && (
              <Button variant="light" disabled={occupato} onClick={() => setDaAllegati(true)}>
                Da allegati
              </Button>
            )}
            <Button variant="default" disabled={!corrente || occupato} onClick={modifica}>
              Modifica
            </Button>
            {configura && (
              <Button variant="default" disabled={!scelte.length || occupato} onClick={() => setInBlocco(true)}>
                Modifica selezionate{scelte.length ? ` (${scelte.length})` : ""}
              </Button>
            )}
            <Button variant="default" disabled={!corrente || occupato} onClick={() => duplica.mutate()}>
              Duplica
            </Button>
            <Button variant="default" disabled={!corrente || scelta === 0 || occupato} onClick={() => sposta(-1)}>
              ↑ Sposta su
            </Button>
            <Button variant="default" disabled={!corrente || scelta >= posizioni.length - 1 || occupato} onClick={() => sposta(1)}>
              ↓ Sposta giù
            </Button>
            <Button color="red" variant="light" disabled={!corrente || occupato} onClick={() => setDaEliminare(true)}>
              Elimina riga
            </Button>
          </Group>,
          barra,
        )}

      {finestre}
    </div>
  );
}
