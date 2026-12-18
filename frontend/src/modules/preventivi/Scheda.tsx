import { useEffect, useState } from "react";
import {
  Alert,
  Anchor,
  Badge,
  Button,
  Checkbox,
  Grid,
  Group,
  Menu,
  Modal,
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
import dayjs from "dayjs";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useParams } from "react-router-dom";
import { apriDocumento, apriFile } from "../../core/api";
import { useUtente } from "../../core/autenticazione";
import { adessoInItalia, formattaData, formattaDataOra } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { Accettazione } from "./Accettazione";
import {
  anteprimaPdf,
  archiviaPreventivo,
  leggiPreventivo,
  leggiVersione,
  mettiInArchivio,
  modificaPreventivo,
  modificaVersione,
  nuovaVariante,
  nuovaVersione,
  puoLavorare,
  ripristinaPreventivo,
  testiModello,
  type TipoTesto,
  type Versione,
} from "./api";
import { descriviIndirizzo, useCliente, useRicercaClienti } from "./clienti";
import { CANALI_INVIO, METODI_FIRMA, STATI_INVIO, STATI_PREVENTIVO, STATI_VERSIONE, numero, vuotoANull } from "./etichette";
import { Invio } from "./Invio";
import { Righe } from "./Righe";
import { Riepilogo } from "./Riepilogo";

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
      <Paper withBorder p="md">
        <Text size="sm">
          <b>Pagamento:</b> {versione.pagamento || "non indicato"}
        </Text>
      </Paper>
    );
  return (
    <Paper withBorder p="md">
      <Select
        label="Pagamento"
        allowDeselect={false}
        data={[...modalita.map((t) => ({ value: t.id, label: t.nome })), { value: "altro", label: "Altro (scrivi a mano)" }]}
        value={aMano ? "altro" : (scelta?.id ?? null)}
        placeholder="Scegli la modalità di pagamento"
        onChange={(id) => {
          const t = modalita.find((x) => x.id === id);
          setLibero(!t);
          setTesto(t ? t.testo : "");
          if (t) salva.mutate(t.testo);
        }}
      />
      {aMano && (
        <Group align="flex-end" mt={4} wrap="nowrap">
          <Textarea autosize minRows={1} aria-label="Pagamento" style={{ flex: 1 }} value={testo} onChange={(e) => setTesto(e.currentTarget.value)} />
          <Button disabled={testo === (versione.pagamento ?? "")} loading={salva.isPending} onClick={() => salva.mutate(testo)}>
            Salva
          </Button>
        </Group>
      )}
    </Paper>
  );
}

/** Validità standard: 30 giorni di calendario dalla data del preventivo (decisione 18/12/2026). In bozza la data del
 *  preventivo è oggi; all'invio diventa la data di emissione e il backend ricalcola la scadenza se non è stata cambiata. */
const GIORNI_VALIDITA = 30;
const validitaStandard = (v: Versione) =>
  (v.data_emissione ? dayjs(v.data_emissione) : adessoInItalia()).add(GIORNI_VALIDITA, "day").format("DD/MM/YYYY");

function Condizioni({ versione, modificabile }: { versione: Versione; modificabile: boolean }) {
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
    mutationFn: (d: { mostra_iva?: boolean; mostra_uw?: boolean; schema_iva_agevolata?: boolean; quota_manodopera?: number }) =>
      modificaVersione(versione.id, d),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["preventivi"] }),
    onError: avvisaErrore,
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
    <Paper withBorder p="md">
      <Title order={4} mb="xs">
        Testi e condizioni
      </Title>
      <Stack gap="sm">
        {modificabile && (
          <Group grow>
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
              description={`Se vuota: ${GIORNI_VALIDITA} giorni dalla data del preventivo`}
              placeholder={validitaStandard(versione)}
              valueFormat="DD/MM/YYYY"
              clearable
              value={d.valida_fino}
              onChange={(v) => {
                setD({ ...d, valida_fino: v });
                setModificato(true);
              }}
            />
          </Group>
        )}
        {!modificabile && (
          <Text size="sm">
            {versione.data_emissione ? `Emesso il ${formattaData(versione.data_emissione)} · ` : ""}
            <b>Valido fino al:</b> {versione.valida_fino ? formattaData(versione.valida_fino) : validitaStandard(versione)}
          </Text>
        )}
        <Checkbox
          label="Mostra IVA e totale IVA compresa nel PDF"
          description="Senza spunta il PDF mostra l'imponibile con la nota «IVA esclusa»."
          checked={versione.mostra_iva}
          disabled={!modificabile || mostraIva.isPending}
          onChange={(e) => mostraIva.mutate({ mostra_iva: e.currentTarget.checked })}
        />
        <Checkbox
          label="Mostra trasmittanza Uw nel PDF"
          description="Sotto ogni posizione che ha la Uw calcolata dal Configuratore."
          checked={versione.mostra_uw}
          disabled={!modificabile || mostraIva.isPending}
          onChange={(e) => mostraIva.mutate({ mostra_uw: e.currentTarget.checked })}
        />
        <Group align="flex-end">
          <Checkbox
            label="Schema IVA agevolata (beni significativi)"
            description="IVA calcolata sul totale: manodopera e parte del bene al 10%, il resto del bene al 22%."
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
                if (!Number.isNaN(v) && v !== numero(versione.quota_manodopera))
                  mostraIva.mutate({ quota_manodopera: v });
              }}
            />
          )}
        </Group>
        {campoTesto("testo_introduttivo", "introduzione", "Introduzione")}
        {campoTesto("condizioni", "condizioni", "Condizioni")}
        {modificabile && (
          <Group justify="flex-end">
            <Button disabled={!modificato} loading={salva.isPending} onClick={() => salva.mutate()}>
              Salva testi e condizioni
            </Button>
          </Group>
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
  const [referenteId, setReferenteId] = useState<string | null>(null);
  const { data: cliente } = useCliente(clienteId);
  const salva = useMutation({
    mutationFn: () => modificaPreventivo(preventivoId, { soggetto_id: clienteId!, indirizzo_id: indirizzoId, referente_id: referenteId }),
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
          setReferenteId(null);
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
        <Select
          label="Referente"
          clearable
          data={cliente.referenti.map((r) => ({ value: r.id, label: `${r.nome ?? ""} ${r.cognome ?? ""}`.trim() || "(senza nome)" }))}
          value={referenteId}
          onChange={setReferenteId}
        />
      )}
      <Text size="xs" c="dimmed">
        Righe, prezzi e testi restano come sono. Referente e indirizzo del cliente precedente vengono tolti.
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
function SchedeRighe({ versione, modificabile }: { versione: Versione; modificabile: boolean }) {
  const [scheda, setScheda] = useState<string | null>("riepilogo");
  return (
    <Tabs value={scheda} onChange={setScheda} keepMounted keepMountedMode="display-none">
      <Tabs.List mb="xs">
        <Tabs.Tab value="riepilogo">Riepilogo</Tabs.Tab>
        <Tabs.Tab value="righe">Righe dettagliate</Tabs.Tab>
      </Tabs.List>
      <Tabs.Panel value="riepilogo">
        <Riepilogo versione={versione} modificabile={modificabile} vaiAlleRighe={() => setScheda("righe")} />
      </Tabs.Panel>
      <Tabs.Panel value="righe">
        <Righe versione={versione} modificabile={modificabile} />
      </Tabs.Panel>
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
            {i.tipo === "promemoria_scadenza" && (
              <Badge size="sm" variant="outline">
                promemoria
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
  const naviga = useNavigate();
  const utente = useUtente();
  const qc = useQueryClient();
  const [versioneScelta, setVersioneScelta] = useState<string | null>(null);
  const [invio, setInvio] = useState(false);
  const [accettazione, setAccettazione] = useState(false);
  const [confermaArchivia, setConfermaArchivia] = useState(false);
  const [nuovoNumero, setNuovoNumero] = useState<string | null>(null);
  const [cambiaCliente, setCambiaCliente] = useState(false);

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

  if (error) return <Alert color="red">{error.message}</Alert>;
  if (!p) return <Text c="dimmed">Caricamento…</Text>;

  const v = vistaId === p.versione_corrente_id ? p.versione_corrente : altraVersione;
  const lavora = puoLavorare(utente.ruolo);
  const corrente = vistaId === p.versione_corrente_id;
  // Eliminato (stato archiviato) o in archivio: niente modifiche finché non si ripristina.
  const aperto = p.stato !== "archiviato" && !p.archiviato_il;
  const inBozza = corrente && v?.stato === "bozza" && aperto;
  const indirizzo = cliente?.indirizzi.find((i) => i.id === p.indirizzo_id);
  const referente = cliente?.referenti.find((r) => r.id === p.referente_id);
  const firmato = p.stato === "firmato";

  return (
    <>
      <Anchor component={Link} to="/preventivi" size="sm">
        ‹ Preventivi
      </Anchor>
      <Group justify="space-between" mt="xs" mb="md" align="flex-start">
        <div>
          <Group gap="xs">
            <Title order={2}>Preventivo {p.numero}</Title>
            <Badge variant="light" color={STATI_PREVENTIVO[p.stato].colore} size="lg">
              {STATI_PREVENTIVO[p.stato].etichetta}
            </Badge>
            {p.archiviato_il && (
              <Badge variant="outline" color="gray" size="lg">
                In archivio dal {formattaData(p.archiviato_il)}
              </Badge>
            )}
            {lavora && aperto && p.stato === "bozza" && (
              <Button size="compact-xs" variant="subtle" onClick={() => setNuovoNumero(p.numero)}>
                Cambia numero
              </Button>
            )}
          </Group>
          <Text mt={4}>
            {cliente ? (
              <Anchor component={Link} to={`/anagrafiche/${p.soggetto_id}`}>
                {cliente.denominazione || "(senza nome)"}
              </Anchor>
            ) : (
              "…"
            )}
            {referente && ` · ${`${referente.nome ?? ""} ${referente.cognome ?? ""}`.trim()}`}
            {lavora && aperto && p.stato === "bozza" && (
              <Button size="compact-xs" variant="subtle" ml="xs" onClick={() => setCambiaCliente(true)}>
                Cambia cliente
              </Button>
            )}
          </Text>
          {indirizzo && (
            <Text size="sm" c="dimmed">
              Lavoro: {descriviIndirizzo(indirizzo)}
            </Text>
          )}
          {p.oggetto && <Text size="sm">{p.oggetto}</Text>}
          {p.variante_di_id && (
            <Text size="sm">
              Variante del{" "}
              <Anchor component={Link} to={`/preventivi/${p.variante_di_id}`}>
                preventivo originale
              </Anchor>
            </Text>
          )}
          {p.varianti.length > 0 && (
            <Text size="sm">
              Varianti:{" "}
              {p.varianti.map((x, i) => (
                <span key={x}>
                  {i > 0 && ", "}
                  <Anchor component={Link} to={`/preventivi/${x}`}>
                    variante {i + 1}
                  </Anchor>
                </span>
              ))}
            </Text>
          )}
        </div>
        <Group gap="xs">
          {v && (
            <Button variant="default" onClick={() => apriFile(anteprimaPdf(v.id)).catch(avvisaErrore)}>
              {v.documento_id ? "PDF" : "Anteprima PDF"}
            </Button>
          )}
          {lavora && inBozza && cliente && <Button onClick={() => setInvio(true)}>Invia</Button>}
          {lavora && corrente && v && v.stato !== "bozza" && !firmato && aperto && (
            <Button variant="default" onClick={() => setAccettazione(true)}>
              Registra accettazione
            </Button>
          )}
          {lavora && aperto && (firmato || (v && v.stato !== "bozza")) && (
            <Menu position="bottom-end">
              <Menu.Target>
                <Button variant="default">Altro ▾</Button>
              </Menu.Target>
              <Menu.Dropdown>
                {!firmato && v && v.stato !== "bozza" && (
                  <Menu.Item onClick={() => azione.mutate("versione")}>Modifica (crea nuova versione)</Menu.Item>
                )}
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
      </Group>

      {p.versioni.length > 1 && (
        <Group gap="xs" mb="md">
          <Text size="sm" c="dimmed">
            Versioni:
          </Text>
          {p.versioni.map((x) => (
            <Button
              key={x.id}
              size="compact-sm"
              variant={x.id === vistaId ? "filled" : "default"}
              onClick={() => setVersioneScelta(x.id === p.versione_corrente_id ? null : x.id)}
            >
              rev.{x.numero} · {STATI_VERSIONE[x.stato].etichetta}
            </Button>
          ))}
        </Group>
      )}

      {!v ? (
        <Text c="dimmed">Caricamento della versione…</Text>
      ) : (
        // Righe a tutta larghezza (decisione 18/12/2026): niente riquadro Totali a destra, i totali sono nel Riepilogo.
        <Stack>
          {!corrente && (
            <Alert color="gray">
              Stai guardando la versione {v.numero} ({STATI_VERSIONE[v.stato].etichetta.toLowerCase()}), che non è quella in vigore.
            </Alert>
          )}
          <Pagamento versione={v} modificabile={lavora && inBozza} />
          <SchedeRighe versione={v} modificabile={lavora && inBozza} />
          <Grid>
            <Grid.Col span={{ base: 12, lg: 8 }}>
              <Condizioni versione={v} modificabile={lavora && inBozza} />
            </Grid.Col>
            <Grid.Col span={{ base: 12, lg: 4 }}>
              <Stack>
                <InviiEFirme v={v} />
                {p.note_interne && (
                  <Paper withBorder p="md">
                    <Title order={4} mb="xs">
                      Note interne
                    </Title>
                    <Text size="sm" style={{ whiteSpace: "pre-wrap" }}>
                      {p.note_interne}
                    </Text>
                  </Paper>
                )}
              </Stack>
            </Grid.Col>
          </Grid>
        </Stack>
      )}

      {v && cliente && invio && <Invio versione={v} cliente={cliente} aperto={invio} onChiudi={() => setInvio(false)} />}
      <Modal opened={cambiaCliente} onClose={() => setCambiaCliente(false)} title="Cambia cliente">
        {cambiaCliente && <CambiaCliente preventivoId={p.id} attuale={p.soggetto_id} chiudi={() => setCambiaCliente(false)} />}
      </Modal>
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
          Il preventivo sparisce dall'elenco e non si potrà più inviare; un'eventuale richiesta di firma aperta viene annullata. Resta nel database e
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
