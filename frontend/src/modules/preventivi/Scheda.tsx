import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Pagina } from "../../core/Pagina";
import {
  Alert,
  Anchor,
  Badge,
  Button,
  Checkbox,
  Group,
  Menu,
  Modal,
  MultiSelect,
  NumberInput,
  Paper,
  Select,
  Stack,
  Tabs,
  Text,
  TextInput,
  Textarea,
  Title,
} from "@mantine/core";
import { DateInput } from "@mantine/dates";
import { notifications } from "@mantine/notifications";
import dayjs from "dayjs";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { apriDocumento, apriFile, scaricaDocumento } from "../../core/api";
import { useTelefono } from "../../core/Telefono";
import { useUtente } from "../../core/autenticazione";
import { adessoInItalia, formattaData, formattaDataOra, formattaEuro } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { Accettazione } from "./Accettazione";
import { TrasformaInCommessa } from "./TrasformaInCommessa";
import {
  allineaVersione,
  anteprimaPdf,
  archiviaPreventivo,
  controlloPdf,
  daControllare,
  leggiPreventivo,
  haTrasporto,
  leggiVersione,
  mettiInArchivio,
  modificaPreventivo,
  modificaVersione,
  nuovaVariante,
  nuovaVersione,
  puoLavorare,
  ripristinaPreventivo,
  stampaInterna,
  testiModello,
  togliTrasporto,
  vedeCosti,
  vedeFoto,
  type TipoTesto,
  type Layout,
  type Versione,
} from "./api";
import { descriviIndirizzo, nomeReferente, useCliente, useRicercaClienti } from "./clienti";
import { CANALI_INVIO, METODI_FIRMA, MOTIVI_RIFIUTO, STATI_INVIO, STATI_PREVENTIVO, STATI_VERSIONE, TIPI_INVIO, numero, vuotoANull } from "./etichette";
import { TastoPrezzi } from "./BasePrezzi";
import { Foto } from "./Foto";
import { Invio } from "./Invio";
import { MessaggiPreventivo } from "./MessaggiPreventivo";
import { Referenti } from "./Referenti";
import { Rifiuto } from "./Rifiuto";
import { Righe } from "./Righe";
import { Riepilogo } from "./Riepilogo";
import classi from "./preventivo.module.css";

/** Da leggere con calma: resta finché non si chiude. */
const avvisaAttenzione = (messaggio: string) =>
  notifications.show({ color: "orange", title: "Da controllare", message: messaggio, autoClose: false });

/** Testi, sconto sul totale e validità della versione in bozza (spec 04 §4.2, 4.2-bis, 4.3). */
/** Pagamento in cima alla scheda (decisioni 07/12 e 09/12/2026): menu a tendina con le modalità salvate in
 *  "Testi modello", "Altro" per scriverla a mano. La scelta dal menu si salva subito. */
function Pagamento({ versione, modificabile }: { versione: Versione; modificabile: boolean }) {
  const qc = useQueryClient();
  const [testo, setTesto] = useState(versione.pagamento ?? "");
  const [libero, setLibero] = useState(false);
  useEffect(() => {
    setTesto(versione.pagamento ?? "");
    setLibero(false);
  }, [versione]);
  const { data: testi = [] } = useQuery({ queryKey: ["preventivi", "testi"], queryFn: () => testiModello(), enabled: modificabile });
  const salva = useMutation({
    mutationFn: (pagamento: string) => modificaVersione(versione.id, { pagamento: vuotoANull(pagamento) }),
    onSuccess: () => {
      avvisaOk("Pagamento salvato");
      qc.invalidateQueries({ queryKey: ["preventivi"] });
    },
    onError: avvisaErrore,
  });
  const modalita = testi.filter((t) => t.tipo === "pagamento" && t.stato !== "archiviato");
  const scelta = modalita.find((t) => t.testo === testo);
  const aMano = libero || (!!testo && !scelta);

  if (!modificabile)
    return (
      <Text size="xs">
        <b>Pagamento:</b> {versione.pagamento || "non indicato"}
      </Text>
    );
  return (
    <Group gap={4} wrap="nowrap">
      <Text size="xs" fw={600}>
        Pagamento
      </Text>
      <Select
        aria-label="Pagamento"
        w={280}
        allowDeselect={false}
        data={[...modalita.map((t) => ({ value: t.id, label: t.nome })), { value: "altro", label: "Altro (scrivi a mano)" }]}
        value={aMano ? "altro" : (scelta?.id ?? null)}
        placeholder="Scegli"
        onChange={(id) => {
          const t = modalita.find((x) => x.id === id);
          setLibero(!t);
          setTesto(t ? t.testo : "");
          if (t) salva.mutate(t.testo);
        }}
      />
      {aMano && (
        <>
          <TextInput aria-label="Testo del pagamento" w={260} value={testo} onChange={(e) => setTesto(e.currentTarget.value)} />
          <Button disabled={testo === (versione.pagamento ?? "")} loading={salva.isPending} onClick={() => salva.mutate(testo)}>
            Salva
          </Button>
        </>
      )}
    </Group>
  );
}

/** Validità standard: 30 giorni di calendario dalla data del preventivo (decisione 18/12/2026). In bozza la data del
 *  preventivo è oggi; all'invio diventa la data di emissione e il backend ricalcola la scadenza se non è stata cambiata. */
const GIORNI_VALIDITA = 30;
const validitaStandard = (v: Versione) =>
  (v.data_emissione ? dayjs(v.data_emissione) : adessoInItalia()).add(GIORNI_VALIDITA, "day").format("DD/MM/YYYY");

function Condizioni({ versione, modificabile, barra }: { versione: Versione; modificabile: boolean; barra: HTMLElement | null }) {
  const qc = useQueryClient();
  const [d, setD] = useState({
    testo_introduttivo: versione.testo_introduttivo ?? "",
    condizioni: versione.condizioni ?? "",
    sconto_percentuale: numero(versione.sconto_percentuale) ?? ("" as number | string),
    valida_fino: versione.valida_fino,
  });
  const [modificato, setModificato] = useState(false);
  useEffect(() => {
    setD({
      testo_introduttivo: versione.testo_introduttivo ?? "",
      condizioni: versione.condizioni ?? "",
      sconto_percentuale: numero(versione.sconto_percentuale) ?? "",
      valida_fino: versione.valida_fino,
    });
    setModificato(false);
  }, [versione]);
  const { data: testi = [] } = useQuery({ queryKey: ["preventivi", "testi"], queryFn: () => testiModello(), enabled: modificabile });

  const salva = useMutation({
    mutationFn: () =>
      modificaVersione(versione.id, {
        testo_introduttivo: vuotoANull(d.testo_introduttivo),
        condizioni: vuotoANull(d.condizioni),
        sconto_percentuale: d.sconto_percentuale === "" ? null : d.sconto_percentuale,
        valida_fino: d.valida_fino,
      }),
    onSuccess: () => {
      avvisaOk("Versione aggiornata");
      qc.invalidateQueries({ queryKey: ["preventivi"] });
    },
    onError: avvisaErrore,
  });

  const mostraIva = useMutation({
    mutationFn: (d: { mostra_iva?: boolean; mostra_uw?: boolean; layout?: Layout; detrazione_percentuale?: number | null; schema_iva_agevolata?: boolean; quota_manodopera?: number }) =>
      modificaVersione(versione.id, d),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["preventivi"] }),
    onError: avvisaErrore,
  });

  const { data: controllo } = useQuery({
    queryKey: ["preventivi", "controllo-pdf", versione.id],
    queryFn: () => controlloPdf(versione.id),
    enabled: modificabile && versione.layout !== "azienda",
  });

  const campoTesto = (chiave: "testo_introduttivo" | "condizioni", tipo: TipoTesto, etichetta: string) => {
    const modelli = testi.filter((t) => t.tipo === tipo && t.stato !== "archiviato");
    if (!modificabile)
      return d[chiave] ? (
        <div>
          <Text size="sm" fw={600}>
            {etichetta}
          </Text>
          <Text size="sm" style={{ whiteSpace: "pre-wrap" }}>
            {d[chiave]}
          </Text>
        </div>
      ) : null;
    return (
      <div>
        <Group justify="space-between" align="flex-end" mb={4}>
          <Text size="sm" fw={500}>
            {etichetta}
          </Text>
          {modelli.length > 0 && (
            <Select
              size="xs"
              w={220}
              placeholder="Usa un testo modello"
              data={modelli.map((t) => ({ value: t.id, label: t.nome + (t.predefinito ? " (predefinito)" : "") }))}
              value={null}
              onChange={(id) => {
                const t = modelli.find((x) => x.id === id);
                if (t) {
                  setD({ ...d, [chiave]: t.testo });
                  setModificato(true);
                }
              }}
            />
          )}
        </Group>
        <Textarea
          autosize
          minRows={2}
          value={d[chiave]}
          onChange={(e) => {
            setD({ ...d, [chiave]: e.currentTarget.value });
            setModificato(true);
          }}
        />
      </div>
    );
  };

  return (
    <Paper withBorder p="xs">
      <Stack gap="xs">
        <Group gap="lg" align="flex-end">
          {modificabile && (
            <>
              <NumberInput
                label="Sconto sul totale %"
                min={0}
                max={100}
                decimalSeparator=","
                value={d.sconto_percentuale}
                onChange={(v) => {
                  setD({ ...d, sconto_percentuale: v });
                  setModificato(true);
                }}
              />
              <DateInput
                label="Valida fino al"
                placeholder={validitaStandard(versione)}
                valueFormat="DD/MM/YYYY"
                clearable
                value={d.valida_fino}
                onChange={(v) => {
                  setD({ ...d, valida_fino: v });
                  setModificato(true);
                }}
              />
            </>
          )}
          {!modificabile && (
            <Text size="sm">
              {versione.data_emissione ? `Emesso il ${formattaData(versione.data_emissione)} · ` : ""}
              <b>Valido fino al:</b> {versione.valida_fino ? formattaData(versione.valida_fino) : validitaStandard(versione)}
            </Text>
          )}
          <Select
            label="Layout"
            w={210}
            allowDeselect={false}
            data={[
              { value: "privato", label: "Privato" },
              { value: "casa", label: "Privato - da convincere" },
              { value: "azienda", label: "Azienda" },
            ]}
            value={versione.layout}
            disabled={!modificabile || mostraIva.isPending}
            onChange={(l) => l && mostraIva.mutate({ layout: l as Layout })}
          />
          {versione.layout === "casa" && (
            <Select
              label="Detrazione"
              w={210}
              allowDeselect={false}
              data={[
                { value: "0", label: "Non mostrare" },
                { value: "50", label: "50% abitazione principale" },
                { value: "36", label: "36% altri casi" },
              ]}
              value={String(numero(versione.detrazione_percentuale) ?? 0)}
              disabled={!modificabile || mostraIva.isPending}
              onChange={(v) => mostraIva.mutate({ detrazione_percentuale: Number(v) || null })}
            />
          )}
          {versione.layout !== "casa" && (
            <Checkbox
              label="Mostra IVA e totale IVA compresa nel PDF"
              checked={versione.mostra_iva}
              disabled={!modificabile || mostraIva.isPending}
              onChange={(e) => mostraIva.mutate({ mostra_iva: e.currentTarget.checked })}
            />
          )}
          <Checkbox
            label="Mostra trasmittanza Uw nel PDF"
            checked={versione.mostra_uw}
            disabled={!modificabile || mostraIva.isPending}
            onChange={(e) => mostraIva.mutate({ mostra_uw: e.currentTarget.checked })}
          />
          <Group align="flex-end">
            <Checkbox
              label="Schema IVA agevolata (beni significativi)"
              checked={versione.schema_iva_agevolata}
              disabled={!modificabile || mostraIva.isPending}
              onChange={(e) => mostraIva.mutate({ schema_iva_agevolata: e.currentTarget.checked })}
            />
            {versione.schema_iva_agevolata && (
              <NumberInput
                key={versione.quota_manodopera}
                label="Quota manodopera %"
                w={160}
                min={0}
                max={100}
                decimalSeparator=","
                disabled={!modificabile}
                defaultValue={numero(versione.quota_manodopera) ?? 20}
                onBlur={(e) => {
                  const v = Number(e.currentTarget.value.replace(",", "."));
                  if (!Number.isNaN(v) && v !== numero(versione.quota_manodopera)) mostraIva.mutate({ quota_manodopera: v });
                }}
              />
            )}
          </Group>
        </Group>
        {!!controllo?.avvisi.length && (
          <Alert color="yellow" variant="light" p="xs">
            {controllo.avvisi.map((a) => (
              <Text key={a} size="xs">
                {a}
              </Text>
            ))}
          </Alert>
        )}
        <Group grow align="flex-start" className={classi.testi}>
          {campoTesto("testo_introduttivo", "introduzione", "Introduzione")}
          {campoTesto("condizioni", "condizioni", "Condizioni")}
        </Group>
        {modificabile &&
          barra &&
          createPortal(
            <Button disabled={!modificato} loading={salva.isPending} onClick={() => salva.mutate()}>
              Salva testi e sconto
            </Button>,
            barra,
          )}
      </Stack>
    </Paper>
  );
}

/** Cambio del cliente, solo in bozza (decisione 18/12/2026): stessa ricerca di "Nuovo preventivo"; referente e
 *  indirizzo del lavoro si scelgono tra quelli del nuovo cliente (vuoti se non si scelgono). */
function CambiaCliente({ preventivoId, attuale, chiudi }: { preventivoId: string; attuale: string; chiudi: () => void }) {
  const qc = useQueryClient();
  const ricerca = useRicercaClienti();
  const [clienteId, setClienteId] = useState<string | null>(null);
  const [indirizzoId, setIndirizzoId] = useState<string | null>(null);
  const [referentiId, setReferentiId] = useState<string[]>([]);
  const { data: cliente } = useCliente(clienteId);
  const salva = useMutation({
    mutationFn: () => modificaPreventivo(preventivoId, { soggetto_id: clienteId!, indirizzo_id: indirizzoId, referenti_id: referentiId }),
    onSuccess: () => {
      avvisaOk("Cliente cambiato");
      qc.invalidateQueries({ queryKey: ["preventivi"] });
      chiudi();
    },
    onError: avvisaErrore,
  });
  return (
    <Stack>
      <Select
        label="Nuovo cliente"
        required
        placeholder="Scrivi almeno 2 lettere"
        searchable
        searchValue={ricerca.testo}
        onSearchChange={ricerca.setTesto}
        filter={({ options }) => options}
        data={ricerca.risultati.filter((c) => c.id !== attuale).map((c) => ({ value: c.id, label: c.denominazione || "(senza nome)" }))}
        value={clienteId}
        onChange={(v) => {
          setClienteId(v);
          setIndirizzoId(null);
          setReferentiId([]);
        }}
        nothingFoundMessage={ricerca.cercaAttiva ? "Nessun cliente trovato" : undefined}
      />
      {cliente && (
        <Select
          label="Indirizzo del lavoro"
          clearable
          placeholder={cliente.indirizzi.length ? "Scegli" : "Il cliente non ha indirizzi"}
          data={cliente.indirizzi.map((i) => ({ value: i.id, label: descriviIndirizzo(i) || i.tipo }))}
          value={indirizzoId}
          onChange={setIndirizzoId}
        />
      )}
      {cliente && cliente.referenti.length > 0 && (
        <MultiSelect
          label="Referenti"
          clearable
          data={cliente.referenti.map((r) => ({ value: r.id, label: nomeReferente(r) }))}
          value={referentiId}
          onChange={setReferentiId}
        />
      )}
      <Text size="xs" c="dimmed">
        Righe, prezzi e testi restano come sono. Referenti e indirizzo del cliente precedente vengono tolti.
      </Text>
      <Group justify="flex-end">
        <Button variant="default" onClick={chiudi}>
          Annulla
        </Button>
        <Button disabled={!clienteId} loading={salva.isPending} onClick={() => salva.mutate()}>
          Cambia cliente
        </Button>
      </Group>
    </Stack>
  );
}

/** Righe in due schede: Riepilogo delle posizioni (di partenza, 16/12/2026) e Righe dettagliate (prezzi, voci,
 *  costi). Le due restano montate: il ritorno dal Configuratore lo gestiscono le Righe dettagliate.
 *  "display-none" e non "activity" (Mantine 9): una scheda nascosta con Activity non esegue i suoi effetti
 *  e il prodotto tornato dal Configuratore non entrava nel preventivo (17/12/2026). */
function Schede({ versione, modificabile, note }: { versione: Versione; modificabile: boolean; note: string | null }) {
  const [scheda, setScheda] = useState<string | null>("riepilogo");
  const foto = vedeFoto(useUtente().ruolo);
  const telefono = useTelefono();
  // I pulsanti della scheda aperta stanno nella stessa riga delle schede.
  const [barra, setBarra] = useState<HTMLDivElement | null>(null);
  return (
    <Tabs value={scheda} onChange={setScheda} keepMounted keepMountedMode="display-none" className={classi.schede}>
      <Group justify="space-between" gap={6} style={{ borderBottom: "1px solid var(--mantine-color-default-border)" }}>
        <Tabs.List style={{ "--tab-border-color": "transparent" } as React.CSSProperties}>
          <Tabs.Tab value="riepilogo">Riepilogo</Tabs.Tab>
          <Tabs.Tab value="righe">Righe dettagliate</Tabs.Tab>
          <Tabs.Tab value="testi">Testi, sconto e PDF</Tabs.Tab>
          {foto && <Tabs.Tab value="foto">Foto</Tabs.Tab>}
        </Tabs.List>
        {(!telefono || scheda === "testi") && <Pagamento versione={versione} modificabile={modificabile} />}
        {!telefono && scheda === "riepilogo" && <TastoPrezzi versione={versione} modificabile={modificabile} />}
        <div ref={setBarra} style={{ marginLeft: "auto" }} />
      </Group>
      <Tabs.Panel value="riepilogo" className={classi.pannello}>
        <Riepilogo versione={versione} modificabile={modificabile} vaiAlleRighe={() => setScheda("righe")} barra={scheda === "riepilogo" ? barra : null} />
      </Tabs.Panel>
      <Tabs.Panel value="righe" className={classi.pannello}>
        <Righe versione={versione} modificabile={modificabile} barra={scheda === "righe" ? barra : null} />
      </Tabs.Panel>
      <Tabs.Panel value="testi" className={classi.pannello}>
        <div className={classi.scorre}>
          <MessaggiPreventivo preventivoId={versione.preventivo_id} />
          <Condizioni versione={versione} modificabile={modificabile} barra={scheda === "testi" ? barra : null} />
          <InviiEFirme v={versione} />
          {note && (
            <Paper withBorder p="xs">
              <b>Note interne</b>
              <Text size="xs" style={{ whiteSpace: "pre-wrap" }}>
                {note}
              </Text>
            </Paper>
          )}
        </div>
      </Tabs.Panel>
      {foto && (
        <Tabs.Panel value="foto" className={classi.pannello}>
          <div className={classi.scorre}>{scheda === "foto" && <Foto preventivoId={versione.preventivo_id} barra={barra} />}</div>
        </Tabs.Panel>
      )}
    </Tabs>
  );
}

function InviiEFirme({ v }: { v: Versione }) {
  if (!v.invii.length && !v.firme.length) return null;
  return (
    <Paper withBorder p="md">
      <Title order={4} mb="xs">
        Invii e firme
      </Title>
      <Stack gap={4}>
        {v.invii.map((i) => (
          <Group key={i.id} gap="xs">
            <Text size="sm">{formattaDataOra(i.data_ora)}</Text>
            <Badge size="sm" variant="light">
              {CANALI_INVIO[i.canale]}
            </Badge>
            {i.tipo !== "preventivo" && (
              <Badge size="sm" variant="outline">
                {TIPI_INVIO[i.tipo]}
              </Badge>
            )}
            <Text size="sm" c="dimmed">
              {i.destinatario}
            </Text>
            <Badge size="sm" variant="dot" color={i.stato === "errore" ? "red" : "gray"}>
              {STATI_INVIO[i.stato]}
            </Badge>
            {i.errore && (
              <Text size="xs" c="red">
                {i.errore}
              </Text>
            )}
          </Group>
        ))}
        {v.firme.map((f) => (
          <Group key={f.id} gap="xs">
            <Text size="sm">{f.esito_il ? formattaDataOra(f.esito_il) : f.richiesta_il ? formattaDataOra(f.richiesta_il) : ""}</Text>
            <Badge size="sm" variant="light" color={f.stato === "firmata" ? "green" : f.stato === "rifiutata" ? "red" : "gray"}>
              Firma {f.stato}
            </Badge>
            <Text size="sm" c="dimmed">
              {METODI_FIRMA[f.metodo]} · {[f.firmatario_nome, f.firmatario_cognome].filter(Boolean).join(" ")}
            </Text>
            {f.motivo_rifiuto && <Text size="xs">Motivo: {f.motivo_rifiuto}</Text>}
            {f.documento_id && (
              <Anchor size="sm" onClick={() => apriDocumento(f.documento_id!).catch(avvisaErrore)}>
                documento firmato
              </Anchor>
            )}
          </Group>
        ))}
      </Stack>
    </Paper>
  );
}

/** Scheda del preventivo (spec 04 §4). */
export function Scheda() {
  const { id = "" } = useParams();
  const telefono = useTelefono();
  const naviga = useNavigate();
  const utente = useUtente();
  const qc = useQueryClient();
  const [versioneScelta, setVersioneScelta] = useState<string | null>(null);
  const [invio, setInvio] = useState(false);
  const [accettazione, setAccettazione] = useState(false);
  const [trasforma, setTrasforma] = useState(false);
  const [rifiuto, setRifiuto] = useState(false);
  const [confermaArchivia, setConfermaArchivia] = useState(false);
  const [nuovoNumero, setNuovoNumero] = useState<string | null>(null);
  const [cambiaCliente, setCambiaCliente] = useState(false);
  const [referenti, setReferenti] = useState(false);

  const { data: p, error } = useQuery({ queryKey: ["preventivi", "preventivo", id], queryFn: () => leggiPreventivo(id) });
  const { data: cliente } = useCliente(p?.soggetto_id);
  const vistaId = versioneScelta ?? p?.versione_corrente_id ?? null;
  const { data: altraVersione } = useQuery({
    queryKey: ["preventivi", "versione", vistaId],
    queryFn: () => leggiVersione(vistaId!),
    enabled: !!vistaId && vistaId !== p?.versione_corrente_id,
  });

  const aggiorna = () => qc.invalidateQueries({ queryKey: ["preventivi"] });
  const azione = useMutation({
    mutationFn: (quale: "versione" | "variante" | "archivia" | "in_archivio" | "ripristina") =>
      quale === "versione"
        ? nuovaVersione(id)
        : quale === "variante"
          ? nuovaVariante(id)
          : quale === "in_archivio"
            ? mettiInArchivio(id)
            : quale === "ripristina"
              ? ripristinaPreventivo(id)
              : archiviaPreventivo(id),
    onSuccess: (r, quale) => {
      setVersioneScelta(null);
      setConfermaArchivia(false);
      aggiorna();
      if (quale === "variante") {
        avvisaOk(`Variante ${r.numero} creata`);
        naviga(`/preventivi/${r.id}`);
      } else if (quale === "archivia") {
        avvisaOk("Preventivo eliminato");
        naviga("/preventivi");
      } else if (quale === "in_archivio") avvisaOk("Preventivo messo in archivio");
      else if (quale === "ripristina") avvisaOk("Preventivo ripristinato dall'archivio");
      else avvisaOk("Nuova versione in bozza");
    },
    onError: avvisaErrore,
  });
  const cambiaNumero = useMutation({
    mutationFn: (n: string) => modificaPreventivo(id, { numero: n }),
    onSuccess: (r) => {
      setNuovoNumero(null);
      aggiorna();
      avvisaOk(`Numero cambiato in ${r.numero}`);
    },
    onError: avvisaErrore,
  });

  const bozza = p?.versione_corrente;
  const siModifica =
    !!p && bozza?.stato === "bozza" && p.stato !== "archiviato" && !p.archiviato_il && puoLavorare(utente.ruolo);

  // All'apertura le posizioni si allineano al Configuratore (§4.2-undecies). Al ritorno con "Aggiungi al preventivo"
  // prima si salva quel prodotto (Righe.tsx).
  const [parametri] = useSearchParams();
  const daAllineare = siModifica && !!bozza?.da_allineare && !parametri.get("configurazione");
  const [allineata, setAllineata] = useState<string | null>(null);
  const inAllineamento = useRef<string | null>(null);
  useEffect(() => {
    if (!daAllineare || !bozza || inAllineamento.current === bozza.id) return;
    inAllineamento.current = bozza.id;
    allineaVersione(bozza.id)
      .then(({ versione: dopo, aggiornate, copiate, avvisi }) => {
        const posizioni = (n: number[]) => (n.length === 1 ? `Posizione ${n[0]}` : `Posizioni ${n.join(", ")}`);
        if (aggiornate.length)
          avvisaOk(
            `${posizioni(aggiornate)}: aggiornate le modifiche fatte nel Configuratore. Imponibile ` +
              (numero(dopo.totale_imponibile) === numero(bozza.totale_imponibile)
                ? "invariato"
                : `da ${formattaEuro(numero(bozza.totale_imponibile) ?? 0)} a ${formattaEuro(numero(dopo.totale_imponibile) ?? 0)}`),
          );
        if (copiate.length) avvisaOk(`${posizioni(copiate)}: ora con una configurazione solo di questo preventivo`);
        if (haTrasporto(bozza) && !haTrasporto(dopo)) avvisaOk("Voce trasporto tolta dal preventivo");
        avvisi.forEach(avvisaAttenzione);
        return qc.invalidateQueries({ queryKey: ["preventivi"] });
      })
      .catch(avvisaErrore)
      .finally(() => setAllineata(bozza.id));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [daAllineare, bozza?.id]);

  // Bozze di prima del 29/12/2026: la voce Trasporto si toglie all'apertura, una volta sola per versione, dopo
  // l'allineamento: salvare le righe prima farebbe perdere le posizioni cambiate.
  const daTogliere = siModifica && haTrasporto(bozza!) && (!bozza!.da_allineare || allineata === bozza!.id);
  const tolto = useRef<string | null>(null);
  useEffect(() => {
    if (!daTogliere || !bozza || tolto.current === bozza.id) return;
    tolto.current = bozza.id;
    togliTrasporto(bozza.id)
      .then((dopo) => {
        const meno = (numero(bozza.totale_imponibile) ?? 0) - (numero(dopo.totale_imponibile) ?? 0);
        avvisaOk(`Voce trasporto tolta dal preventivo: imponibile sceso di ${formattaEuro(meno)}`);
        qc.invalidateQueries({ queryKey: ["preventivi"] });
      })
      .catch(avvisaErrore);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [daTogliere, bozza?.id]);

  if (error) return <Alert color="red">{error.message}</Alert>;
  if (!p) return <Text c="dimmed">Caricamento…</Text>;

  const v = vistaId === p.versione_corrente_id ? p.versione_corrente : altraVersione;
  const lavora = puoLavorare(utente.ruolo);
  const corrente = vistaId === p.versione_corrente_id;
  // Eliminato (stato archiviato) o in archivio: niente modifiche finché non si ripristina.
  const aperto = p.stato !== "archiviato" && !p.archiviato_il;
  const inBozza = corrente && v?.stato === "bozza" && aperto;
  const reinviabile = lavora && corrente && v?.stato === "inviata" && aperto && cliente;
  const indirizzo = cliente?.indirizzi.find((i) => i.id === p.indirizzo_id);
  const copia = v?.cliente_snapshot;
  // Dopo l'invio valgono i referenti stampati nel PDF (nelle versioni vecchie c'è solo il nome).
  const stampati = copia?.referenti ?? (copia?.referente ? [{ nome: copia.referente, ruolo: null, telefono: null, email: null }] : []);
  const nomiReferenti = copia
    ? stampati.map((r) => r.nome)
    : p.referenti_id.flatMap((i) => cliente?.referenti.filter((r) => r.id === i).map(nomeReferente) ?? []);
  const firmato = p.stato === "firmato";

  const dati = (
    <>
      <Text size="sm" fw={600}>
        {cliente ? (
          <Anchor component={Link} to={`/anagrafiche/${p.soggetto_id}`}>
            {cliente.denominazione || "(senza nome)"}
          </Anchor>
        ) : (
          "…"
        )}
        {nomiReferenti.length > 0 && ` · ${nomiReferenti.join(", ")}`}
      </Text>
      <Text size="xs" c="dimmed">
        {[indirizzo && descriviIndirizzo(indirizzo), p.oggetto].filter(Boolean).join(" · ")}
      </Text>
    </>
  );

  return (
    <>
      <Pagina
        principale={
          lavora && inBozza && cliente ? (
            <Button color="green" onClick={() => setInvio(true)}>Invia</Button>
          ) : reinviabile ? (
            <Button variant="default" onClick={() => setInvio(true)}>Invia di nuovo</Button>
          ) : firmato ? (
            <Button variant="light" component={Link} to={`/commesse?preventivo=${p.id}`}>Commessa</Button>
          ) : null
        }
        titolo={
          <>
            <Title order={2}>{telefono ? "" : "Preventivo "}{p.numero}</Title>
            <Badge variant="light" color={STATI_PREVENTIVO[p.stato].colore}>
              {STATI_PREVENTIVO[p.stato].etichetta}
            </Badge>
            {p.stato === "rifiutato" && p.rifiuto_motivo && (
              <Text size="xs" c="dimmed">
                {[MOTIVI_RIFIUTO[p.rifiuto_motivo], p.rifiuto_nota].filter(Boolean).join(": ")}
              </Text>
            )}
            {p.archiviato_il && (
              <Badge variant="outline" color="gray">
                In archivio dal {formattaData(p.archiviato_il)}
              </Badge>
            )}
            {!telefono && dati}
            {p.variante_di_id && (
              <Anchor size="xs" component={Link} to={`/preventivi/${p.variante_di_id}`}>
                variante dell'originale
              </Anchor>
            )}
            {p.varianti.map((x, i) => (
              <Anchor key={x} size="xs" component={Link} to={`/preventivi/${x}`}>
                variante {i + 1}
              </Anchor>
            ))}
            {p.versioni.length > 1 &&
              p.versioni.map((x) => (
                <Button
                  key={x.id}
                  size="compact-xs"
                  variant={x.id === vistaId ? "filled" : "default"}
                  onClick={() => setVersioneScelta(x.id === p.versione_corrente_id ? null : x.id)}
                >
                  rev.{x.numero} · {STATI_VERSIONE[x.stato].etichetta}
                </Button>
              ))}
          </>
        }
        azioni={
          <>
            {lavora && aperto && p.stato === "bozza" && (
              <>
                <Button variant="default" onClick={() => setNuovoNumero(p.numero)}>
                  Cambia numero
                </Button>
                <Button variant="default" onClick={() => setCambiaCliente(true)}>
                  Cambia cliente
                </Button>
              </>
            )}
            <Group gap="xs">
              {v && ((lavora && inBozza) || stampati.length > 0) && (
                <Button variant="default" onClick={() => setReferenti(true)}>
                  Referenti
                </Button>
              )}
              {v && (
                <Button variant="default" onClick={() => apriFile(anteprimaPdf(v.id)).catch(avvisaErrore)}>
                  {v.documento_id ? "PDF" : "Anteprima PDF"}
                </Button>
              )}
              {v?.documento_id && v.documento_nome && (
                <Button variant="default" onClick={() => scaricaDocumento(v.documento_id!, v.documento_nome!).catch(avvisaErrore)}>
                  Scarica PDF
                </Button>
              )}
              {v && vedeCosti(utente.ruolo) && (
                <Button variant="default" onClick={() => apriFile(stampaInterna(v.id)).catch(avvisaErrore)}>
                  Stampa interna
                </Button>
              )}
              {lavora && inBozza && cliente && <Button visibleFrom="sm" color="green" onClick={() => setInvio(true)}>Invia</Button>}
              {reinviabile && <Button visibleFrom="sm" variant="default" onClick={() => setInvio(true)}>Invia di nuovo</Button>}
              {lavora && corrente && v && v.stato !== "bozza" && !firmato && aperto && (
                <Button variant="default" onClick={() => setAccettazione(true)}>
                  Registra accettazione
                </Button>
              )}
              {vedeCosti(utente.ruolo) && corrente && v && !firmato && aperto && (
                <Button color="green" onClick={() => setTrasforma(true)}>
                  Trasforma in commessa
                </Button>
              )}
              {firmato && (
                <Button visibleFrom="sm" variant="light" component={Link} to={`/commesse?preventivo=${p.id}`}>
                  Apri la commessa
                </Button>
              )}
              {lavora && aperto && (firmato || (v && v.stato !== "bozza")) && (
                <Menu position="bottom-end">
                  <Menu.Target>
                    <Button variant="default">Altro ▾</Button>
                  </Menu.Target>
                  <Menu.Dropdown>
                    {!firmato && v && v.stato !== "bozza" && <Menu.Item onClick={() => azione.mutate("versione")}>Modifica (crea nuova versione)</Menu.Item>}
                    {corrente && (p.stato === "inviato" || p.stato === "scaduto") && <Menu.Item onClick={() => setRifiuto(true)}>Segna come rifiutato</Menu.Item>}
                    {firmato && <Menu.Item onClick={() => azione.mutate("variante")}>Nuova variante</Menu.Item>}
                  </Menu.Dropdown>
                </Menu>
              )}
              {lavora && aperto && (
                <Button variant="default" loading={azione.isPending && azione.variables === "in_archivio"} onClick={() => azione.mutate("in_archivio")}>
                  Archivia
                </Button>
              )}
              {lavora && p.archiviato_il && p.stato !== "archiviato" && (
                <Button variant="default" loading={azione.isPending && azione.variables === "ripristina"} onClick={() => azione.mutate("ripristina")}>
                  Ripristina
                </Button>
              )}
              {lavora && aperto && !firmato && (
                <Button variant="light" color="red" onClick={() => setConfermaArchivia(true)}>
                  Elimina
                </Button>
              )}
            </Group>
          </>
        }
      >
        {!v ? (
          <Text c="dimmed">Caricamento della versione…</Text>
        ) : (
          <>
            {!corrente && (
              <Alert color="gray" p={4}>
                Stai guardando la versione {v.numero} ({STATI_VERSIONE[v.stato].etichetta.toLowerCase()}), che non è quella in vigore.
              </Alert>
            )}
            {telefono && <div>{dati}</div>}
            {daControllare(p) && inBozza && (
              <Alert color="orange" p="xs" title="Da controllare">
                <Text size="xs" style={{ whiteSpace: "pre-wrap", maxHeight: 160, overflow: "auto" }}>
                  {p.note_interne}
                </Text>
              </Alert>
            )}
            <Schede versione={v} modificabile={lavora && inBozza} note={p.note_interne} />
          </>
        )}
      </Pagina>
      {v && cliente && invio && <Invio versione={v} cliente={cliente} aperto={invio} onChiudi={() => setInvio(false)} />}
      <Modal opened={cambiaCliente} onClose={() => setCambiaCliente(false)} title="Cambia cliente">
        {cambiaCliente && <CambiaCliente preventivoId={p.id} attuale={p.soggetto_id} chiudi={() => setCambiaCliente(false)} />}
      </Modal>
      {referenti && <Referenti preventivo={p} stampati={stampati} modificabile={lavora && !!inBozza} chiudi={() => setReferenti(false)} />}
      {v && trasforma && <TrasformaInCommessa versione={v} preventivoId={p.id} aperto={trasforma} onChiudi={() => setTrasforma(false)} />}
      {rifiuto && <Rifiuto preventivoId={p.id} onChiudi={() => setRifiuto(false)} />}
      {v && accettazione && <Accettazione versione={v} soggettoId={p.soggetto_id} aperto={accettazione} onChiudi={() => setAccettazione(false)} />}

      <Modal opened={nuovoNumero !== null} onClose={() => setNuovoNumero(null)} title="Cambia numero del preventivo">
        <TextInput
          label="Numero"
          description="Deve essere diverso da quello degli altri preventivi"
          maxLength={40}
          data-autofocus
          value={nuovoNumero ?? ""}
          onChange={(e) => setNuovoNumero(e.currentTarget.value)}
        />
        <Group justify="flex-end" mt="md">
          <Button variant="default" onClick={() => setNuovoNumero(null)}>
            Annulla
          </Button>
          <Button disabled={!nuovoNumero?.trim()} loading={cambiaNumero.isPending} onClick={() => cambiaNumero.mutate(nuovoNumero!.trim())}>
            Salva
          </Button>
        </Group>
      </Modal>

      <Modal opened={confermaArchivia} onClose={() => setConfermaArchivia(false)} title="Eliminare il preventivo?">
        <Text size="sm" mb="md">
          Il preventivo sparisce dall'elenco e non si potrà più inviare. Resta nel database e
          si ritrova nell'elenco col filtro "Eliminato".
        </Text>
        <Group justify="flex-end">
          <Button variant="default" onClick={() => setConfermaArchivia(false)}>
            Annulla
          </Button>
          <Button color="red" loading={azione.isPending} onClick={() => azione.mutate("archivia")}>
            Elimina
          </Button>
        </Group>
      </Modal>
    </>
  );
}
