import { useMemo, useState, type ComponentType } from "react";
import {
  ActionIcon,
  Button,
  CopyButton,
  Group,
  Modal,
  MultiSelect,
  Paper,
  SegmentedControl,
  Stack,
  Text,
  TextInput,
  Textarea,
  Title,
  UnstyledButton,
} from "@mantine/core";
import { DateTimePicker } from "@mantine/dates";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type Dayjs } from "dayjs";
import { useUtente } from "../../core/autenticazione";
import { adessoInItalia, daOraItaliana, formattaOra, giornoItaliano, inOraItaliana } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { Pagina, Scorre } from "../../core/Pagina";
import {
  annullaAppuntamento,
  appuntamenti,
  creaAppuntamento,
  elencoUtenti,
  linkCalendario,
  modificaAppuntamento,
  rigeneraLinkCalendario,
  type Appuntamento,
  type DatiAppuntamento,
} from "./api";
import classi from "./calendario.module.css";

type Vista = string; // "mese", "settimana", "giorno" o una vista di un modulo (inserti.Viste)

/** Props di una vista aggiunta da un modulo: due settimane da `dal`, con gli appuntamenti già caricati. */
export interface PropsVistaCalendario {
  dal: string; // primo giorno, "YYYY-MM-DD" in ora italiana
  giorni: number;
  appuntamenti: Appuntamento[];
  utenti: { id: string; nome: string; cognome: string; ruolo: string }[];
  onApri: (a: Appuntamento) => void;
  onFatto: () => void;
}

const GIORNI_VISTA_MODULO = 14;

/** Parti che un modulo aggiunge al Calendario (App.tsx le passa), senza che il Core lo importi. */
export interface InsertiCalendario {
  /** Nella barra in alto, es. il tasto "Uscita in cantiere". */
  Azioni?: ComponentType<{ dataIniziale?: Date; onFatto: () => void }>;
  /** Si apre al posto della finestra di modifica per gli appuntamenti di quel modulo. */
  perModulo?: Record<string, ComponentType<{ appuntamentoId: string; riferimentoId: string; onChiudi: () => void }>>;
  /** Viste in più accanto a Mese, Settimana e Giorno, es. "Squadre" di Cantieri (29/12/2026). */
  Viste?: { valore: string; etichetta: string; Componente: ComponentType<PropsVistaCalendario> }[];
}

const MODULO_CANTIERI = "cantieri";

interface Bozza {
  id: string | null;
  titolo: string;
  inizio: string | null;
  fine: string | null;
  luogo: string;
  descrizione: string;
  partecipanti: string[];
}

const FORMATO_PICKER = "YYYY-MM-DD HH:mm:ss";
const NOMI_GIORNI = ["Lun", "Mar", "Mer", "Gio", "Ven", "Sab", "Dom"];

function intervallo(vista: Vista, giorno: Dayjs): [Dayjs, Dayjs] {
  if (vista === "giorno") return [giorno.startOf("day"), giorno.endOf("day")];
  if (vista === "settimana") return [giorno.startOf("week"), giorno.endOf("week")];
  if (vista !== "mese") return [giorno.startOf("week"), giorno.startOf("week").add(GIORNI_VISTA_MODULO - 1, "day").endOf("day")];
  // Mese: dalla settimana del primo giorno all'ultima settimana del mese, per riempire la griglia.
  return [giorno.startOf("month").startOf("week"), giorno.endOf("month").endOf("week")];
}

function giorniTra(dal: Dayjs, al: Dayjs): Dayjs[] {
  const giorni: Dayjs[] = [];
  for (let g = dal; g.isBefore(al); g = g.add(1, "day")) giorni.push(g);
  return giorni;
}

function titoloPeriodo(vista: Vista, giorno: Dayjs): string {
  if (vista === "mese") return giorno.format("MMMM YYYY");
  if (vista === "giorno") return giorno.format("dddd D MMMM YYYY");
  const [dal, al] = intervallo(vista, giorno);
  return `${dal.format("D MMM")} – ${al.format("D MMM YYYY")}`;
}

function nuovaBozza(giorno: Dayjs): Bozza {
  const inizio = giorno.hour(9).minute(0).second(0);
  return {
    id: null,
    titolo: "",
    inizio: inizio.format(FORMATO_PICKER),
    fine: inizio.add(1, "hour").format(FORMATO_PICKER),
    luogo: "",
    descrizione: "",
    partecipanti: [],
  };
}

function bozzaDa(a: Appuntamento): Bozza {
  return {
    id: a.id,
    titolo: a.titolo,
    inizio: inOraItaliana(a.inizio).format(FORMATO_PICKER),
    fine: inOraItaliana(a.fine).format(FORMATO_PICKER),
    luogo: a.luogo ?? "",
    descrizione: a.descrizione ?? "",
    partecipanti: a.partecipanti,
  };
}

/** Calendario personale con vista mese, settimana e giorno (specifica 09 §4.3). */
export function Calendario({ inserti = {} }: { inserti?: InsertiCalendario }) {
  const qc = useQueryClient();
  const io = useUtente();
  const [aperto, setAperto] = useState<Appuntamento | null>(null);
  const [vista, setVista] = useState<Vista>("settimana");
  const [giorno, setGiorno] = useState(() => adessoInItalia());
  const [bozza, setBozza] = useState<Bozza | null>(null);

  const [dal, al] = intervallo(vista, giorno);
  const { data: eventi = [] } = useQuery({
    queryKey: ["core", "calendario", dal.toISOString(), al.toISOString()],
    queryFn: () => appuntamenti(dal.toISOString(), al.toISOString()),
  });
  const { data: utenti = [] } = useQuery({ queryKey: ["core", "utenti"], queryFn: elencoUtenti });

  const perGiorno = useMemo(() => {
    const mappa = new Map<string, Appuntamento[]>();
    for (const e of [...eventi].sort((a, b) => a.inizio.localeCompare(b.inizio))) {
      if (e.stato === "annullato") continue;
      const chiave = giornoItaliano(e.inizio);
      mappa.set(chiave, [...(mappa.get(chiave) ?? []), e]);
    }
    return mappa;
  }, [eventi]);

  const aggiorna = () => qc.invalidateQueries({ queryKey: ["core", "calendario"] });
  const salva = useMutation({
    mutationFn: ({ id, dati }: { id: string | null; dati: DatiAppuntamento }) =>
      id ? modificaAppuntamento(id, dati) : creaAppuntamento(dati),
    onSuccess: () => {
      avvisaOk("Appuntamento salvato");
      setBozza(null);
      aggiorna();
    },
    onError: avvisaErrore,
  });
  const annulla = useMutation({
    mutationFn: annullaAppuntamento,
    onSuccess: () => {
      avvisaOk("Appuntamento annullato");
      setBozza(null);
      aggiorna();
    },
    onError: avvisaErrore,
  });

  // Stesse regole del server (calendario.puo_modificare in core/service.py).
  const puoCreare = io.ruolo !== "cantiere";
  const puoModificare = (a: Appuntamento) =>
    a.modulo !== MODULO_CANTIERI &&
    io.ruolo !== "cantiere" &&
    (io.ruolo === "amministratore" || a.organizzatore_id === io.id || (io.ruolo === "ufficio" && a.partecipanti.includes(io.id)));

  function apri(a: Appuntamento) {
    if (a.modulo && a.riferimento_id && inserti.perModulo?.[a.modulo]) setAperto(a);
    else setBozza(bozzaDa(a));
  }
  const Inserto = aperto?.modulo ? inserti.perModulo?.[aperto.modulo] : undefined;
  const inModifica = bozza?.id ? eventi.find((e) => e.id === bozza.id) : undefined;
  const sola = inModifica ? !puoModificare(inModifica) : false;

  const passo = vista === "mese" ? "month" : vista === "giorno" ? "day" : "week";
  const VistaModulo = inserti.Viste?.find((v) => v.valore === vista)?.Componente;
  const giorni = giorniTra(dal, al);

  function Evento({ e }: { e: Appuntamento }) {
    return (
      <UnstyledButton onClick={() => apri(e)} w="100%">
        {vista === "mese" ? (
          <Text size="xs" truncate bg="blue.0" px={4} style={{ borderRadius: 4 }}>
            <b>{formattaOra(e.inizio)}</b> {e.titolo}
          </Text>
        ) : (
          <Text component="div" size="xs" bg="blue.0" px={6} py={3} style={{ borderRadius: 4 }}>
            <b>
              {formattaOra(e.inizio)} – {formattaOra(e.fine)}
            </b>
            <div>{e.titolo}</div>
            {e.luogo && <Text size="xs" c="dimmed">{e.luogo}</Text>}
          </Text>
        )}
      </UnstyledButton>
    );
  }

  return (
    <Pagina
      titolo={
        <>
          <Title order={2}>Calendario</Title>
          <Button variant="default" onClick={() => setGiorno(adessoInItalia())}>
            Oggi
          </Button>
          <ActionIcon variant="default" aria-label="Precedente" onClick={() => setGiorno(giorno.subtract(1, passo))}>
            ‹
          </ActionIcon>
          <ActionIcon variant="default" aria-label="Successivo" onClick={() => setGiorno(giorno.add(1, passo))}>
            ›
          </ActionIcon>
          <Text fw={600} size="lg" tt="capitalize">
            {titoloPeriodo(vista, giorno)}
          </Text>
        </>
      }
      azioni={
        <>
          <SegmentedControl
            size="xs"
            value={vista}
            onChange={(v) => setVista(v as Vista)}
            data={[
              { value: "mese", label: "Mese" },
              { value: "settimana", label: "Settimana" },
              { value: "giorno", label: "Giorno" },
              ...(inserti.Viste ?? []).map((v) => ({ value: v.valore, label: v.etichetta })),
            ]}
          />
          <LinkPersonale />
          {inserti.Azioni && <inserti.Azioni dataIniziale={giorno.toDate()} onFatto={aggiorna} />}
          {puoCreare && <Button onClick={() => setBozza(nuovaBozza(giorno))}>Nuovo appuntamento</Button>}
        </>
      }
    >
      {VistaModulo ? (
        <Scorre>
          <VistaModulo
            dal={dal.format("YYYY-MM-DD")}
            giorni={GIORNI_VISTA_MODULO}
            appuntamenti={eventi.filter((e) => e.stato !== "annullato")}
            utenti={utenti}
            onApri={apri}
            onFatto={aggiorna}
          />
        </Scorre>
      ) : vista === "giorno" ? (
        <Scorre>
          <Stack gap="xs">
            {(perGiorno.get(giorno.format("YYYY-MM-DD")) ?? []).map((e) => (
              <Paper key={e.id} withBorder p="sm" onClick={() => apri(e)} style={{ cursor: "pointer" }}>
                <Group justify="space-between">
                  <Text fw={600}>{e.titolo}</Text>
                  <Text size="sm" c="dimmed">
                    {formattaOra(e.inizio)} – {formattaOra(e.fine)}
                  </Text>
                </Group>
                {e.luogo && <Text size="sm">{e.luogo}</Text>}
              </Paper>
            ))}
            {!perGiorno.get(giorno.format("YYYY-MM-DD"))?.length && <Text c="dimmed">Nessun appuntamento.</Text>}
          </Stack>
        </Scorre>
      ) : (
        <div className={classi.griglia}>
          {NOMI_GIORNI.map((n) => (
            <Text key={n} size="xs" fw={700} c="dimmed" ta="center">
              {n}
            </Text>
          ))}
          {giorni.map((g) => {
            const chiave = g.format("YYYY-MM-DD");
            const fuoriMese = vista === "mese" && g.month() !== giorno.month();
            const oggi = g.format("YYYY-MM-DD") === adessoInItalia().format("YYYY-MM-DD");
            return (
              <Paper
                key={chiave}
                withBorder
                p={4}
                className={classi.giorno}
                bg={fuoriMese ? "gray.0" : undefined}
                style={{ borderColor: oggi ? "var(--mantine-color-blue-6)" : undefined }}
              >
                <UnstyledButton
                  onClick={() => {
                    setGiorno(g);
                    setVista("giorno");
                  }}
                >
                  <Text size="xs" fw={oggi ? 700 : 400} c={fuoriMese ? "dimmed" : undefined}>
                    {g.date()}
                  </Text>
                </UnstyledButton>
                <Stack gap={2} className={classi.eventi}>
                  {(perGiorno.get(chiave) ?? []).map((e) => (
                    <Evento key={e.id} e={e} />
                  ))}
                </Stack>
              </Paper>
            );
          })}
        </div>
      )}

      <Modal
        opened={bozza !== null}
        onClose={() => setBozza(null)}
        title={bozza?.id ? (sola ? "Appuntamento" : "Modifica appuntamento") : "Nuovo appuntamento"}
      >
        {bozza && (
          <form
            onSubmit={(ev) => {
              ev.preventDefault();
              if (!bozza.inizio || !bozza.fine) return;
              salva.mutate({
                id: bozza.id,
                dati: {
                  titolo: bozza.titolo.trim(),
                  inizio: daOraItaliana(bozza.inizio),
                  fine: daOraItaliana(bozza.fine),
                  luogo: bozza.luogo.trim() || null,
                  descrizione: bozza.descrizione.trim() || null,
                  partecipanti: bozza.partecipanti,
                },
              });
            }}
          >
            <Stack component="fieldset" {...{ disabled: sola }} style={{ border: 0, padding: 0, margin: 0 }}>
              <TextInput
                label="Titolo"
                required
                value={bozza.titolo}
                onChange={(e) => setBozza({ ...bozza, titolo: e.currentTarget.value })}
              />
              <Group grow>
                <DateTimePicker
                  label="Inizio"
                  required
                  valueFormat="DD/MM/YYYY HH:mm"
                  value={bozza.inizio}
                  onChange={(v) => setBozza({ ...bozza, inizio: v })}
                />
                <DateTimePicker
                  label="Fine"
                  required
                  valueFormat="DD/MM/YYYY HH:mm"
                  value={bozza.fine}
                  onChange={(v) => setBozza({ ...bozza, fine: v })}
                />
              </Group>
              <TextInput label="Luogo" value={bozza.luogo} onChange={(e) => setBozza({ ...bozza, luogo: e.currentTarget.value })} />
              <MultiSelect
                label="Partecipanti"
                searchable
                data={utenti.filter((u) => u.attivo).map((u) => ({ value: u.id, label: `${u.nome} ${u.cognome}`.trim() || u.email }))}
                value={bozza.partecipanti}
                onChange={(v) => setBozza({ ...bozza, partecipanti: v })}
              />
              <Textarea
                label="Note"
                autosize
                minRows={2}
                value={bozza.descrizione}
                onChange={(e) => setBozza({ ...bozza, descrizione: e.currentTarget.value })}
              />
              <Group justify="space-between" hidden={sola}>
                {bozza.id ? (
                  <Button color="gray" variant="subtle" loading={annulla.isPending} onClick={() => annulla.mutate(bozza.id!)}>
                    Annulla appuntamento
                  </Button>
                ) : (
                  <span />
                )}
                <Button type="submit" loading={salva.isPending}>
                  Salva
                </Button>
              </Group>
            </Stack>
          </form>
        )}
      </Modal>

      {aperto && Inserto && (
        <Inserto
          appuntamentoId={aperto.id}
          riferimentoId={aperto.riferimento_id!}
          onChiudi={() => {
            setAperto(null);
            aggiorna();
          }}
        />
      )}
    </Pagina>
  );
}

/** Link .ics personale da aggiungere al telefono o a Outlook (sola lettura). */
function LinkPersonale() {
  const qc = useQueryClient();
  const [aperto, setAperto] = useState(false);
  const [conferma, setConferma] = useState(false);
  const { data } = useQuery({ queryKey: ["core", "calendario-link"], queryFn: linkCalendario, enabled: aperto });
  const rigenera = useMutation({
    mutationFn: rigeneraLinkCalendario,
    onSuccess: (nuovo) => {
      qc.setQueryData(["core", "calendario-link"], nuovo);
      setConferma(false);
      avvisaOk("Nuovo link creato: quello vecchio non funziona più");
    },
    onError: avvisaErrore,
  });

  return (
    <>
      <Button variant="default" onClick={() => setAperto(true)}>
        Calendario sul telefono
      </Button>

      <Modal opened={aperto} onClose={() => setAperto(false)} title="Il tuo calendario sul telefono o in Outlook" size="lg">
        <Stack>
          <Text size="sm">
            Aggiungi questo link come "calendario da internet" (sola lettura). Non condividerlo: chi ha il link vede i tuoi appuntamenti.
          </Text>
          <Group>
            <TextInput aria-label="Link del calendario" readOnly value={data?.url ?? ""} style={{ flex: 1 }} />
            <CopyButton value={data?.url ?? ""}>
              {({ copied, copy }) => (
                <Button variant="default" onClick={copy} disabled={!data}>
                  {copied ? "Copiato" : "Copia"}
                </Button>
              )}
            </CopyButton>
            <Button variant="subtle" color="gray" onClick={() => setConferma(true)}>
              Crea un nuovo link
            </Button>
          </Group>
        </Stack>
      </Modal>

      <Modal opened={conferma} onClose={() => setConferma(false)} title="Creare un nuovo link?">
        <Text size="sm" mb="md">
          Il link attuale smetterà di funzionare e andrà sostituito sul telefono e in Outlook.
        </Text>
        <Group justify="flex-end">
          <Button variant="default" onClick={() => setConferma(false)}>
            Annulla
          </Button>
          <Button loading={rigenera.isPending} onClick={() => rigenera.mutate()}>
            Crea nuovo link
          </Button>
        </Group>
      </Modal>
    </>
  );
}
