import { useContext, useEffect, useState } from "react";
import { Alert, Avatar, Button, Group, Modal, Stack, Text, TextInput, Title, UnstyledButton } from "@mantine/core";
import { useDebouncedValue, useMediaQuery } from "@mantine/hooks";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { useUtente } from "../../core/autenticazione";
import { adessoInItalia, formattaData, formattaOra, giornoItaliano } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { Pagina, Scorre } from "../../core/Pagina";
import {
  conversazioni,
  creaSoggetto,
  leggiSoggetto,
  puoImportare,
  puoModificare,
  vedeSoloSchedaRidotta,
  type Conversazione,
  type UltimoContatto,
} from "./api";
import { ElencoCantiere, SchedaCantiere } from "./Cantiere";
import { DaAbbinare } from "./DaAbbinare";
import { Elenco } from "./Elenco";
import { CANALI, ESITO_PERSA, OGNI } from "./etichette";
import { FormSoggetto, SOGGETTO_VUOTO } from "./FormSoggetto";
import { Inserti, type InsertiRisposta } from "./Risposta";
import { Scheda } from "./Scheda";
import { Timeline } from "./Timeline";
import { DA_ABBINARE, DA_INVIARE, DaInviare, trovaVista, Viste, type MessaggiDaInviare, type Vista } from "./Viste";
import classi from "./anagrafiche.module.css";

const PER_VOLTA = 50;

/** Anagrafiche: viste, conversazioni, conversazione aperta e scheda, oppure la tabella dei contatti (spec 01 §4).
 *  Il ruolo Cantiere ha la sua vista ridotta (§10). */
export function Anagrafiche({
  vista,
  inserti = null,
  daInviare = null,
}: {
  vista?: string;
  inserti?: InsertiRisposta | null;
  daInviare?: MessaggiDaInviare | null;
}) {
  const { ruolo } = useUtente();
  const { id } = useParams();
  if (vedeSoloSchedaRidotta(ruolo)) return id ? <SchedaCantiere /> : <ElencoCantiere />;
  return (
    <Inserti.Provider value={inserti}>
      <DaInviare.Provider value={daInviare}>
        <Completa vistaFissa={vista} id={id} />
      </DaInviare.Provider>
    </Inserti.Provider>
  );
}

function Completa({ vistaFissa, id }: { vistaFissa?: string; id?: string }) {
  const { ruolo } = useUtente();
  const naviga = useNavigate();
  const qc = useQueryClient();
  const [parametri] = useSearchParams();
  const vista = trovaVista(vistaFissa ?? parametri.get("vista"));
  const messaggi = useContext(DaInviare);
  const [nuovo, setNuovo] = useState(false);
  const crea = useMutation({
    mutationFn: creaSoggetto,
    onSuccess: (s) => {
      avvisaOk("Soggetto creato");
      setNuovo(false);
      qc.invalidateQueries({ queryKey: ["anagrafiche"] });
      naviga(`/anagrafiche/${s.id}`);
    },
    onError: avvisaErrore,
  });

  return (
    <Pagina
      titolo={<Title order={2}>Anagrafiche</Title>}
      azioni={
        <>
          {puoImportare(ruolo) && (
            <Button variant="default" component={Link} to="/anagrafiche/importa">
              Importa da Excel
            </Button>
          )}
          {puoModificare(ruolo) && <Button onClick={() => setNuovo(true)}>Nuovo soggetto</Button>}
        </>
      }
    >
      <div className={classi.colonne} data-aperta={id ? true : undefined}>
        <Viste attiva={vista.chiave} />
        {vista.chiave === DA_ABBINARE ? (
          <DaAbbinare />
        ) : vista.chiave === DA_INVIARE ? (
          <Scorre>
            <Stack gap={8} p={4} maw={900}>
              {messaggi && <messaggi.Elenco />}
            </Stack>
          </Scorre>
        ) : vista.tabella && !id ? (
          <Elenco key={vista.chiave} vista={vista} />
        ) : (
          <Chat key={vista.chiave} vista={vista} id={id} />
        )}
      </div>

      <Modal opened={nuovo} onClose={() => setNuovo(false)} title="Nuovo soggetto" size="lg">
        <FormSoggetto
          iniziale={SOGGETTO_VUOTO}
          inSalvataggio={crea.isPending}
          etichettaSalva="Crea"
          onSalva={(d) => crea.mutate(d)}
          onAnnulla={() => setNuovo(false)}
        />
      </Modal>
    </Pagina>
  );
}

/** "10:39" oggi, "Ieri", altrimenti la data. */
export function quando(d: string) {
  const oggi = adessoInItalia();
  const g = giornoItaliano(d);
  if (g === oggi.format("YYYY-MM-DD")) return formattaOra(d);
  if (g === oggi.subtract(1, "day").format("YYYY-MM-DD")) return "Ieri";
  return formattaData(d);
}

export function anteprima(u: UltimoContatto) {
  const telefonata = u.canale === "telefono" ? (u.esito === ESITO_PERSA ? "Chiamata persa" : "Telefonata") : null;
  const testo = [telefonata, u.oggetto, u.testo].filter(Boolean).join(" · ") || "Allegato";
  return u.direzione === "uscita" ? `Noi: ${testo}` : testo;
}

export function Icona({ u }: { u: UltimoContatto }) {
  const c = CANALI[u.canale];
  return (
    <Text span size="sm" c={c.colore} title={c.etichetta}>
      {c.icona}
    </Text>
  );
}

const iniziali = (nome: string) =>
  nome
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0].toUpperCase())
    .join("");

export function Iniziali({ nome, size }: { nome: string; size: number }) {
  return (
    <Avatar size={size} color="gray" aria-hidden>
      {iniziali(nome) || "?"}
    </Avatar>
  );
}

function Voce({ c, attiva, a }: { c: Conversazione; attiva: boolean; a: string }) {
  const nome = c.soggetto.denominazione || "(senza nome)";
  return (
    <UnstyledButton component={Link} to={a} className={classi.conversazione} aria-current={attiva ? "true" : undefined}>
      <Iniziali nome={c.soggetto.denominazione} size={34} />
      <div className={classi.dentro}>
        <Group justify="space-between" wrap="nowrap" gap={6}>
          <Text size="sm" fw={600} truncate>
            {nome}
          </Text>
          <Text size="xs" c="dimmed" style={{ whiteSpace: "nowrap" }}>
            {c.ultimo && quando(c.ultimo.data_ora)}
          </Text>
        </Group>
        <Group wrap="nowrap" gap={5}>
          {c.ultimo && <Icona u={c.ultimo} />}
          <Text size="xs" truncate flex={1} c={c.ultimo ? undefined : "dimmed"}>
            {c.ultimo ? anteprima(c.ultimo) : "Nessun contatto"}
          </Text>
          {c.da_rispondere && <span className={classi.pallino} role="img" aria-label="Da rispondere" title="Da rispondere" />}
        </Group>
      </div>
    </UnstyledButton>
  );
}

function Chat({ vista, id }: { vista: Vista; id?: string }) {
  const utente = useUtente();
  const largo = useMediaQuery("(min-width: 1200px)", undefined, { getInitialValueInEffect: false });
  const [testo, setTesto] = useState("");
  const [cerca] = useDebouncedValue(testo.trim(), 300);
  const [limite, setLimite] = useState(PER_VOLTA);
  const [primo, setPrimo] = useState<string | null>(null);
  const [scheda, setScheda] = useState(false);

  // La ricerca nella vista "Tutte" trova anche i soggetti senza contatti.
  const filtri = { ...vista.filtri, testo: cerca || undefined, limite, ...(cerca && vista.chiave === "tutte" ? { tutti: true } : {}) };
  const { data: elenco = [], isLoading, isFetching, error } = useQuery({
    queryKey: ["anagrafiche", "conversazioni", filtri],
    queryFn: () => conversazioni(filtri),
    placeholderData: keepPreviousData,
    refetchInterval: OGNI,
  });

  // Su schermo largo si apre la prima conversazione, e resta quella anche se nel frattempo ne arriva un'altra in cima.
  const prima = elenco[0]?.soggetto.id;
  useEffect(() => {
    if (!primo && prima) setPrimo(prima);
  }, [primo, prima]);
  useEffect(() => setScheda(false), [id]);
  const aperto = id ?? (largo ? primo : null);

  const { data: s, error: erroreScheda } = useQuery({
    queryKey: ["anagrafiche", "soggetto", aperto],
    queryFn: () => leggiSoggetto(aperto!),
    enabled: aperto !== null,
  });
  const modificabile = puoModificare(utente.ruolo);
  const coda = vista.chiave === "tutte" ? "" : `?vista=${vista.chiave}`;

  return (
    <div className={classi.chat} data-scheda={scheda || undefined}>
      <div className={`${classi.colonna} ${classi.elenco}`}>
        <TextInput
          m={8}
          aria-label="Cerca"
          placeholder="Cerca nome, telefono, email…"
          value={testo}
          onChange={(e) => {
            setTesto(e.currentTarget.value);
            setLimite(PER_VOLTA);
          }}
        />
        <div className={classi.scorre}>
          {elenco.map((c) => (
            <Voce key={c.soggetto.id} c={c} attiva={c.soggetto.id === aperto} a={`/anagrafiche/${c.soggetto.id}${coda}`} />
          ))}
          {elenco.length === limite && limite < 500 && (
            <Button variant="subtle" fullWidth loading={isFetching} onClick={() => setLimite(Math.min(limite + 100, 500))}>
              Mostra altre
            </Button>
          )}
          {!elenco.length && (
            <Text c={error ? "red" : "dimmed"} p={12}>
              {isLoading ? "Caricamento…" : error ? error.message : "Nessuna conversazione."}
            </Text>
          )}
        </div>
      </div>
      {erroreScheda ? (
        <Alert color="red">{erroreScheda.message}</Alert>
      ) : s ? (
        <>
          <div className={classi.conversa}>
            <Timeline key={s.id} s={s} modificabile={modificabile} onScheda={() => setScheda(true)} />
          </div>
          <div className={classi.lato}>
            <Button variant="default" m={8} className={classi.soloStretto} onClick={() => setScheda(false)}>
              Conversazione
            </Button>
            <Scheda key={s.id} s={s} modificabile={modificabile} />
          </div>
        </>
      ) : (
        <div className={classi.conversa} />
      )}
    </div>
  );
}
