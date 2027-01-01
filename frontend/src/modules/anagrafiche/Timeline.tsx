import { type ComponentPropsWithRef, Fragment, type ReactNode, type Ref, useRef, useState } from "react";
import {
  Anchor,
  Badge,
  Button,
  type ButtonProps,
  CloseButton,
  FileButton,
  FileInput,
  Group,
  Modal,
  MultiSelect,
  NumberInput,
  Paper,
  Popover,
  SegmentedControl,
  Select,
  Stack,
  Text,
  TextInput,
  Textarea,
  Title,
} from "@mantine/core";
import { DatePickerInput, DateTimePicker } from "@mantine/dates";
import { useInViewport } from "@mantine/hooks";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { apriDocumento } from "../../core/api";
import { useUtente } from "../../core/autenticazione";
import { adessoInItalia, daOraItaliana, formattaData, formattaOra, formattaTelefono, giornoItaliano } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import {
  allegaAlContatto,
  elencoUtenti,
  fissaAppuntamento,
  registraContatto,
  timeline,
  type Allegato,
  type Canale,
  type Contatto,
  type Direzione,
  type SoggettoDettaglio,
} from "./api";
import { CANALI, ESITO_APPUNTAMENTO, ESITO_PERSA, OGNI, RUOLI, TIPI, dimensioneLeggibile, vuotoANull } from "./etichette";
import { Miniatura } from "./Cantiere";
import { NomeFile } from "./Documenti";
import { Scrivi } from "./Scrivi";
import { Risposta, usaFinestre } from "./Risposta";
import classi from "./anagrafiche.module.css";

const FORMATO = "YYYY-MM-DD HH:mm:ss";

interface Bozza {
  canale: Canale;
  direzione: Direzione;
  data_ora: string | null;
  referente_id: string | null;
  numero: string;
  oggetto: string;
  testo: string;
  durata_min: number | string;
  esito: string | null;
  file: File | null;
  // appuntamento, se esito = appuntamento fissato
  app_titolo: string;
  app_inizio: string | null;
  app_fine: string | null;
  app_luogo: string;
  app_partecipanti: string[];
}

function bozzaNuova(canale: Canale, nomeSoggetto: string): Bozza {
  const ora = adessoInItalia();
  const domani = ora.add(1, "day").hour(9).minute(0).second(0);
  return {
    canale,
    direzione: "uscita",
    data_ora: ora.format(FORMATO),
    referente_id: null,
    numero: "",
    oggetto: "",
    testo: "",
    durata_min: "",
    esito: null,
    file: null,
    app_titolo: `Appuntamento con ${nomeSoggetto}`,
    app_inizio: domani.format(FORMATO),
    app_fine: domani.add(1, "hour").format(FORMATO),
    app_luogo: "",
    app_partecipanti: [],
  };
}

function VoceAllegato({ a }: { a: Allegato }) {
  return (
    <Group gap="xs">
      <NomeFile id={a.documento_id} nome={a.nome_originale} />
      <Text size="xs" c="dimmed">
        {dimensioneLeggibile(a.dimensione)}
      </Text>
      {a.pdf_id && (
        <Anchor size="xs" onClick={() => apriDocumento(a.pdf_id!).catch(avvisaErrore)}>
          apri PDF
        </Anchor>
      )}
      {a.stato_conversione === "in_corso" && <Badge size="xs" variant="light">conversione in corso</Badge>}
      {a.stato_conversione === "non_riuscita" && (
        <Badge size="xs" variant="light" color="red">
          conversione non riuscita
        </Badge>
      )}
    </Group>
  );
}

const FOTO = new Set(["jpg", "jpeg", "png", "webp", "gif"]);

/** Pulsante dei filtri: evidenziato quando ce n'è almeno uno, perché la conversazione non è intera. */
function FiltriPulsante({ attivi, ...props }: { attivi: number } & ButtonProps & ComponentPropsWithRef<"button">) {
  return (
    <Button variant={attivi ? "light" : "default"} {...props}>
      {attivi ? `Filtri (${attivi})` : "Filtri"}
    </Button>
  );
}

/** Una foto si scarica solo quando entra nello schermo: una chat può averne molte. */
function Foto({ a }: { a: Allegato }) {
  const { ref, inViewport } = useInViewport();
  const [vista, setVista] = useState(false);
  if (inViewport && !vista) setVista(true);
  return (
    <div ref={ref} className={classi.foto}>
      {vista && <Miniatura foto={{ id: a.documento_id, nome_originale: a.nome_originale }} />}
    </div>
  );
}

/** Le prime righe di un testo lungo (le email arrivano intere). */
const inizio = (testo: string) => testo.split("\n").slice(0, 8).join("\n").slice(0, 600);

/** Un contatto della conversazione: il cliente a sinistra, noi a destra, le note al centro. */
export function Fumetto({ c, chi }: { c: Contatto; chi: string }) {
  const [tutto, setTutto] = useState(false);
  const breve = inizio(c.testo ?? "");
  const lungo = breve.length < (c.testo?.length ?? 0);
  const persa = c.esito === ESITO_PERSA;
  const lato = c.canale === "nota" || c.canale === "cantiere" ? classi.nota : c.direzione === "uscita" ? classi.uscita : classi.entrata;
  return (
    <div className={`${classi.fumetto} ${lato}`}>
      {c.canale === "telefono" && (
        <Text size="sm" fw={600} c={persa ? "red" : undefined}>
          {[
            persa ? "Chiamata persa" : "Telefonata",
            c.durata_sec ? `${Math.floor(c.durata_sec / 60)}:${String(c.durata_sec % 60).padStart(2, "0")} min` : null,
            persa ? null : c.esito,
          ]
            .filter(Boolean)
            .join(" · ")}
        </Text>
      )}
      {c.oggetto && (
        <Text size="sm" fw={600}>
          {c.oggetto}
        </Text>
      )}
      {c.testo && (
        <Text size="sm" className={classi.testo}>
          {lungo && !tutto ? `${breve}…` : c.testo}
        </Text>
      )}
      {lungo && (
        <Anchor size="xs" component="button" type="button" onClick={() => setTutto(!tutto)}>
          {tutto ? "Mostra meno" : "Mostra tutto"}
        </Anchor>
      )}
      {c.allegati.map((a) => (FOTO.has(a.estensione.toLowerCase()) ? <Foto key={a.documento_id} a={a} /> : <VoceAllegato key={a.documento_id} a={a} />))}
      {c.collegamento && (
        <Anchor size="xs" component={Link} to={c.collegamento}>
          Apri il cantiere ›
        </Anchor>
      )}
      {c.appuntamento_id && (
        <Badge variant="light" size="xs">
          appuntamento in calendario
        </Badge>
      )}
      <Text size="xs" c="dimmed">
        <Text span size="xs" c={CANALI[c.canale].colore} title={CANALI[c.canale].etichetta}>
          {CANALI[c.canale].icona}
        </Text>{" "}
        {[chi, formattaOra(c.data_ora)].filter(Boolean).join(" · ")}
      </Text>
    </div>
  );
}

const nomeGiorno = (d: string) => {
  const oggi = adessoInItalia();
  const g = giornoItaliano(d);
  if (g === oggi.format("YYYY-MM-DD")) return "Oggi";
  if (g === oggi.subtract(1, "day").format("YYYY-MM-DD")) return "Ieri";
  return formattaData(d);
};

/** Messaggi divisi per giorno. `contatti` arriva dal più recente: con `recentiInBasso` la colonna è rovesciata dal CSS,
 *  così si apre già in fondo e non si sposta quando si caricano i messaggi più vecchi. */
export function Messaggi({
  contatti,
  chi,
  recentiInBasso = true,
  children,
  riferimento,
}: {
  contatti: Contatto[];
  chi: (c: Contatto) => string;
  recentiInBasso?: boolean;
  children?: ReactNode;
  riferimento?: Ref<HTMLDivElement>;
}) {
  return (
    <div ref={riferimento} className={`${classi.messaggi} ${recentiInBasso ? classi.rovesciata : ""}`}>
      {contatti.map((c, i) => {
        const giorno = giornoItaliano(c.data_ora);
        const vicino = contatti[recentiInBasso ? i + 1 : i - 1];
        const etichetta = (!vicino || giornoItaliano(vicino.data_ora) !== giorno) && <div className={classi.giorno}>{nomeGiorno(c.data_ora)}</div>;
        return (
          <Fragment key={c.id}>
            {!recentiInBasso && etichetta}
            <Fumetto c={c} chi={chi(c)} />
            {recentiInBasso && etichetta}
          </Fragment>
        );
      })}
      {children}
    </div>
  );
}

// Le note non ancora salvate restano finché il gestionale è aperto, anche se si passa a un'altra conversazione.
const noteInSospeso = new Map<string, string>();

const PER_VOLTA = 100;
const MASSIMO = 1000; // limite dell'API

/** Conversazione con il soggetto (spec 01 §4 e §5): il più recente in basso, con filtri, note e telefonate. */
export function Timeline({ s, modificabile, onScheda }: { s: SoggettoDettaglio; modificabile: boolean; onScheda: () => void }) {
  const utente = useUtente();
  const qc = useQueryClient();
  const [recentiInBasso, setRecentiInBasso] = useState(true);
  const [limite, setLimite] = useState(PER_VOLTA);
  const [canale, setCanale] = useState<string | null>(null);
  const [direzione, setDirezione] = useState<string | null>(null);
  const [operatore, setOperatore] = useState<string | null>(null);
  const [periodo, setPeriodo] = useState<[string | null, string | null]>([null, null]);
  const [bozza, setBozza] = useState<Bozza | null>(null);
  const chiaveNota = `${utente.id}/${s.id}`;
  const [nota, setNotaStato] = useState(noteInSospeso.get(chiaveNota) ?? "");
  const [fileNota, setFileNota] = useState<File | null>(null);
  // Si apre su WhatsApp quando si può rispondere, ma mai sopra una nota già iniziata.
  const [voceScelta, setVoce] = useState<"whatsapp" | "nota" | "scrivi" | null>(nota ? "nota" : null);
  const { data: finestre = [] } = usaFinestre(modificabile ? s.id : null, null);
  const voce = voceScelta === "scrivi" ? "scrivi" : !finestre.length ? "nota" : (voceScelta ?? (finestre[0].aperta ? "whatsapp" : "nota"));
  const setNota = (t: string) => {
    setVoce("nota");
    if (t) noteInSospeso.set(chiaveNota, t);
    else noteInSospeso.delete(chiaveNota);
    setNotaStato(t);
  };
  const colonna = useRef<HTMLDivElement>(null);

  const filtri = {
    canale: canale as Canale | null,
    direzione: direzione as Direzione | null,
    operatore_id: operatore,
    dal: periodo[0] ? daOraItaliana(`${periodo[0]} 00:00:00`) : null,
    al: periodo[1] ? daOraItaliana(`${periodo[1]} 23:59:59`) : null,
    piu_recenti_prima: true,
    limite,
  };
  const { data: contatti = [], isLoading, isFetching, error } = useQuery({
    queryKey: ["anagrafiche", "timeline", s.id, filtri],
    queryFn: () => timeline(s.id, filtri),
    placeholderData: keepPreviousData,
    refetchInterval: OGNI,
  });
  const { data: utenti = [] } = useQuery({ queryKey: ["core", "utenti"], queryFn: elencoUtenti });
  const nomeUtente = (id: string | null) => {
    const u = utenti.find((x) => x.id === id);
    return u ? `${u.nome} ${u.cognome}`.trim() || u.email : "";
  };
  const nomeReferente = (id: string | null) => {
    const r = s.referenti.find((x) => x.id === id);
    return r ? `${r.nome ?? ""} ${r.cognome ?? ""}`.trim() : "";
  };

  const salva = useMutation({
    mutationFn: async (b: Bozza) => {
      const telefonata = b.canale === "telefono";
      const durata = typeof b.durata_min === "number" ? Math.round(b.durata_min * 60) : null;
      let c = await registraContatto({
        canale: b.canale,
        direzione: telefonata ? b.direzione : null,
        data_ora: daOraItaliana(b.data_ora!),
        soggetto_id: s.id,
        referente_id: b.referente_id,
        mittente: telefonata ? vuotoANull(b.numero) : null,
        oggetto: vuotoANull(b.oggetto),
        testo: vuotoANull(b.testo),
        durata_sec: telefonata ? durata : null,
        esito: telefonata ? b.esito : null,
      });
      if (telefonata && b.esito === ESITO_APPUNTAMENTO && b.app_inizio && b.app_fine) {
        c = await fissaAppuntamento(c.id, {
          titolo: b.app_titolo.trim() || `Appuntamento con ${s.denominazione}`,
          inizio: daOraItaliana(b.app_inizio),
          fine: daOraItaliana(b.app_fine),
          luogo: vuotoANull(b.app_luogo),
          partecipanti: b.app_partecipanti,
        });
      }
      if (b.file) c = await allegaAlContatto(c.id, b.file);
      return c;
    },
    onSuccess: (c, b) => {
      if (b.canale === "nota") {
        setNota("");
        setFileNota(null);
      }
      colonna.current?.scrollTo({ top: 0 }); // il più recente è a 0 in tutti e due i versi
      avvisaOk(c.appuntamento_id ? "Salvato e appuntamento messo in calendario" : "Salvato nella timeline");
      setBozza(null);
      qc.invalidateQueries({ queryKey: ["anagrafiche"] });
      qc.invalidateQueries({ queryKey: ["core", "calendario"] });
    },
    onError: avvisaErrore,
  });

  const opzioniUtenti = utenti.filter((u) => u.attivo).map((u) => ({ value: u.id, label: `${u.nome} ${u.cognome}`.trim() || u.email }));

  const chi = (c: Contatto) => {
    if (c.canale === "nota" || c.direzione === "uscita") return nomeUtente(c.operatore_id);
    return nomeReferente(c.referente_id) || (c.mittente?.startsWith("+") ? formattaTelefono(c.mittente) : (c.mittente ?? ""));
  };
  const attivi = [canale, direzione, operatore, periodo[0]].filter(Boolean).length;
  const conNota = (): Bozza => ({ ...bozzaNuova("nota", s.denominazione), testo: nota, file: fileNota });

  const scheda = (v: "whatsapp" | "nota" | "scrivi", etichetta: string) => (
    <Button variant="subtle" color={voce === v ? undefined : "gray"} aria-pressed={voce === v} onClick={() => setVoce(v)}>
      {etichetta}
    </Button>
  );
  const voci = (
    <Group gap={0} wrap="nowrap" style={{ flex: "none" }}>
      {finestre.length > 0 && scheda("whatsapp", "WhatsApp")}
      {scheda("scrivi", "Scrivi")}
      {scheda("nota", "Nota")}
      <Button variant="subtle" color="gray" onClick={() => setBozza(bozzaNuova("telefono", s.denominazione))}>
        Telefonata
      </Button>
    </Group>
  );

  return (
    <div className={classi.colonna}>
      <div className={classi.testata}>
        <Title order={3} className={classi.nome} title={s.denominazione}>
          {s.denominazione || "(senza nome)"}
        </Title>
        <Badge variant="light" color="gray">
          {TIPI[s.tipo]}
        </Badge>
        {s.ruoli.map((r) => (
          <Badge key={r} variant="light" color="gray">
            {RUOLI[r]}
          </Badge>
        ))}
        {s.stato === "archiviato" && (
          <Badge color="gray" variant="filled">
            archiviato
          </Badge>
        )}
        <span style={{ flex: 1 }} />
        <Popover position="bottom-end" withinPortal>
          <Popover.Target>
            <FiltriPulsante attivi={attivi} />
          </Popover.Target>
          <Popover.Dropdown>
            <Stack gap="xs" w={240}>
              <Select
                label="Canale"
                clearable
                placeholder="Tutti"
                comboboxProps={{ withinPortal: false }}
                data={Object.entries(CANALI).map(([value, c]) => ({ value, label: c.etichetta }))}
                value={canale}
                onChange={setCanale}
              />
              <Select
                label="Direzione"
                clearable
                placeholder="Tutte"
                comboboxProps={{ withinPortal: false }}
                data={[
                  { value: "entrata", label: "Entrata" },
                  { value: "uscita", label: "Uscita" },
                ]}
                value={direzione}
                onChange={setDirezione}
              />
              <Select
                label="Operatore"
                clearable
                placeholder="Tutti"
                comboboxProps={{ withinPortal: false }}
                data={opzioniUtenti}
                value={operatore}
                onChange={setOperatore}
              />
              <DatePickerInput
                type="range"
                label="Periodo"
                placeholder="Tutto"
                clearable
                valueFormat="DD/MM/YYYY"
                popoverProps={{ withinPortal: false }}
                value={periodo}
                onChange={(v) => setPeriodo(v as [string | null, string | null])}
              />
              <Button variant="default" onClick={() => setRecentiInBasso(!recentiInBasso)}>
                {recentiInBasso ? "Più recenti in alto" : "Più recenti in basso"}
              </Button>
            </Stack>
          </Popover.Dropdown>
        </Popover>
        <Button variant="default" className={classi.soloStretto} onClick={onScheda}>
          Scheda
        </Button>
      </div>

      <Messaggi riferimento={colonna} contatti={contatti} chi={chi} recentiInBasso={recentiInBasso}>
        {contatti.length === limite && limite < MASSIMO && (
          <Button variant="subtle" className={classi.altri} loading={isFetching} onClick={() => setLimite(Math.min(limite + 200, MASSIMO))}>
            Mostra precedenti
          </Button>
        )}
        {!contatti.length && (
          <Text c={error ? "red" : "dimmed"} ta="center">
            {isLoading ? "Caricamento…" : error ? error.message : "Nessun contatto."}
          </Text>
        )}
      </Messaggi>

      {modificabile && voce === "whatsapp" && (
        <div className={classi.scrivi}>
          <Risposta soggettoId={s.id} finestre={finestre} nome={(f) => nomeReferente(f.referente_id)} voci={voci} />
        </div>
      )}
      {modificabile && voce === "scrivi" && (
        <div className={classi.scrivi}>
          <Scrivi s={s} finestre={finestre} voci={voci} />
        </div>
      )}
      {modificabile && voce === "nota" && (
        <div className={classi.scrivi}>
          <Group gap={6}>
            {voci}
            <span style={{ flex: 1 }} />
            <Button variant="subtle" color="gray" onClick={() => setBozza(conNota())}>
              Altri dati
            </Button>
            <FileButton onChange={setFileNota}>
              {(props) => (
                <Button variant="default" maw={220} {...props}>
                  {fileNota ? fileNota.name : "Allega file"}
                </Button>
              )}
            </FileButton>
            {fileNota && (
              <CloseButton size="xs" aria-label="Togli il file" onClick={() => setFileNota(null)} />
            )}
            <Button disabled={!nota.trim() && !fileNota} loading={salva.isPending} onClick={() => salva.mutate(conNota())}>
              Salva nota
            </Button>
          </Group>
          <Textarea
            aria-label="Nota"
            placeholder="Scrivi una nota interna…"
            autosize
            minRows={2}
            maxRows={6}
            classNames={{ input: classi.campoNota }}
            value={nota}
            onChange={(e) => setNota(e.currentTarget.value)}
          />
        </div>
      )}

      <Modal
        opened={bozza !== null}
        onClose={() => setBozza(null)}
        title={bozza?.canale === "telefono" ? "Registra telefonata" : "Aggiungi nota"}
        size="lg"
      >
        {bozza && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (bozza.data_ora) salva.mutate(bozza);
            }}
          >
            <Stack>
              {bozza.canale === "telefono" && (
                <SegmentedControl
                  value={bozza.direzione}
                  onChange={(v) => setBozza({ ...bozza, direzione: v as Direzione })}
                  data={[
                    { value: "uscita", label: "↑ In uscita" },
                    { value: "entrata", label: "↓ In entrata" },
                  ]}
                />
              )}
              <Group grow>
                <DateTimePicker
                  label="Data e ora"
                  required
                  valueFormat="DD/MM/YYYY HH:mm"
                  value={bozza.data_ora}
                  onChange={(v) => setBozza({ ...bozza, data_ora: v })}
                />
                {s.referenti.length > 0 && (
                  <Select
                    label="Referente"
                    clearable
                    data={s.referenti.map((r) => ({ value: r.id, label: `${r.nome ?? ""} ${r.cognome ?? ""}`.trim() || "(senza nome)" }))}
                    value={bozza.referente_id}
                    onChange={(v) => setBozza({ ...bozza, referente_id: v })}
                  />
                )}
              </Group>
              {bozza.canale === "telefono" && (
                <Group grow>
                  <TextInput label="Numero" value={bozza.numero} onChange={(e) => setBozza({ ...bozza, numero: e.currentTarget.value })} />
                  <NumberInput
                    label="Durata (minuti)"
                    min={0}
                    decimalSeparator=","
                    value={bozza.durata_min}
                    onChange={(v) => setBozza({ ...bozza, durata_min: v })}
                  />
                  <Select
                    label="Esito"
                    clearable
                    data={[
                      { value: "risposta", label: "Risposta" },
                      { value: ESITO_PERSA, label: "Persa" },
                      { value: ESITO_APPUNTAMENTO, label: "Appuntamento fissato" },
                    ]}
                    value={bozza.esito}
                    onChange={(v) => setBozza({ ...bozza, esito: v })}
                  />
                </Group>
              )}
              <TextInput label="Oggetto" value={bozza.oggetto} onChange={(e) => setBozza({ ...bozza, oggetto: e.currentTarget.value })} />
              <Textarea
                label={bozza.canale === "telefono" ? "Note della telefonata" : "Testo"}
                autosize
                minRows={3}
                value={bozza.testo}
                onChange={(e) => setBozza({ ...bozza, testo: e.currentTarget.value })}
              />
              <FileInput label="Allegato" placeholder="Nessuno" clearable value={bozza.file} onChange={(f) => setBozza({ ...bozza, file: f })} />

              {bozza.canale === "telefono" && bozza.esito === ESITO_APPUNTAMENTO && (
                <Paper withBorder p="sm" bg="blue.0">
                  <Stack gap="xs">
                    <Text fw={600} size="sm">
                      Appuntamento da mettere in calendario
                    </Text>
                    <TextInput label="Titolo" value={bozza.app_titolo} onChange={(e) => setBozza({ ...bozza, app_titolo: e.currentTarget.value })} />
                    <Group grow>
                      <DateTimePicker
                        label="Inizio"
                        required
                        valueFormat="DD/MM/YYYY HH:mm"
                        value={bozza.app_inizio}
                        onChange={(v) => setBozza({ ...bozza, app_inizio: v })}
                      />
                      <DateTimePicker
                        label="Fine"
                        required
                        valueFormat="DD/MM/YYYY HH:mm"
                        value={bozza.app_fine}
                        onChange={(v) => setBozza({ ...bozza, app_fine: v })}
                      />
                    </Group>
                    <TextInput label="Luogo" value={bozza.app_luogo} onChange={(e) => setBozza({ ...bozza, app_luogo: e.currentTarget.value })} />
                    <MultiSelect
                      label="Partecipanti"
                      searchable
                      data={opzioniUtenti}
                      value={bozza.app_partecipanti}
                      onChange={(v) => setBozza({ ...bozza, app_partecipanti: v })}
                    />
                  </Stack>
                </Paper>
              )}
              <Group justify="flex-end">
                <Button variant="default" onClick={() => setBozza(null)}>
                  Annulla
                </Button>
                <Button type="submit" loading={salva.isPending}>
                  Salva
                </Button>
              </Group>
            </Stack>
          </form>
        )}
      </Modal>
    </div>
  );
}
