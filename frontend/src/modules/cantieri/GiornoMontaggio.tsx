import { useEffect, useState } from "react";
import { Anchor, Badge, Button, Group, Paper, Select, Stack, Text, TextInput, Textarea, Title } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { formattaDataOra } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import {
  cambiaGiorniPosa,
  confermaPosa,
  elencoSquadre,
  giorniLiberi,
  inviaPosa,
  leggiPosa,
  posaDaGestire,
  preparaPosa,
  promemoriaPosa,
  rispostaPosa,
  segnaPronta,
  type Commessa,
  type Posa,
  type StatoPosa,
} from "./api";

/** Giorno di montaggio dopo "Lavoro pronto" (31/12/2026, spec 06 §4.1-quinquies): il CRM prepara, l'ufficio invia. */

export const ETICHETTE_POSA: Record<StatoPosa, { etichetta: string; colore: string }> = {
  non_pronta: { etichetta: "Lavoro non pronto", colore: "gray" },
  azienda: { etichetta: "Azienda: giorno da fissare come sempre", colore: "gray" },
  controlla_tipo: { etichetta: "Controlla il tipo di cliente", colore: "orange" },
  senza_giorni: { etichetta: "Scegli due giorni", colore: "orange" },
  bozza: { etichetta: "Richiesta da inviare", colore: "orange" },
  inviata: { etichetta: "Richiesta inviata", colore: "blue" },
  promemoria: { etichetta: "Promemoria da inviare", colore: "orange" },
  in_attesa: { etichetta: "In attesa del cliente", colore: "orange" },
  da_leggere: { etichetta: "Il cliente ha risposto", colore: "orange" },
  scelto: { etichetta: "Giorno scelto: da confermare", colore: "orange" },
  altro_giorno: { etichetta: "Il cliente vuole un altro giorno", colore: "orange" },
  confermata: { etichetta: "Montaggio confermato", colore: "green" },
};

export const giornoEsteso = (g: string) => new Date(`${g}T12:00:00`).toLocaleDateString("it-IT", { weekday: "long", day: "numeric", month: "long" });

export function LavoroPronto({ m }: { m: Commessa }) {
  const coda = useQueryClient();
  const pronta = useMutation({
    mutationFn: () => segnaPronta(m.id),
    onSuccess: () => {
      avvisaOk("Lavoro segnato pronto: il CRM prepara la richiesta del giorno");
      coda.invalidateQueries({ queryKey: ["cantieri"] });
    },
    onError: avvisaErrore,
  });
  if (m.pronta_il || (m.stato !== "aperta" && m.stato !== "da_finire")) return null;
  return (
    <Button variant="default" loading={pronta.isPending} onClick={() => pronta.mutate()}>
      Lavoro pronto
    </Button>
  );
}

function Destinatario({ p }: { p: Posa }) {
  if (!p.destinatario)
    return (
      <Text size="xs" c="orange">
        Il cliente non ha né cellulare né email.
      </Text>
    );
  return (
    <Text size="xs" c="dimmed">
      Parte {p.canale === "email" ? "per email" : "su WhatsApp"} a {p.destinatario}, solo quando premi il tasto.
    </Text>
  );
}

function Scelte({ p, onRisposta }: { p: Posa; onRisposta: (r: string) => void }) {
  return (
    <Group gap="xs">
      <Text size="xs">Segna la risposta:</Text>
      {p.giorni.map((g) => (
        <Button key={g.giorno} size="compact-xs" variant="default" onClick={() => onRisposta(g.giorno)}>
          {giornoEsteso(g.giorno)}
        </Button>
      ))}
      <Button size="compact-xs" variant="default" onClick={() => onRisposta("altro")}>
        Altro giorno
      </Button>
    </Group>
  );
}

export function GiornoMontaggio({ cantiereId, soggettoId, pronta }: { cantiereId: string; soggettoId: string | null; pronta: boolean }) {
  const coda = useQueryClient();
  const { data: p } = useQuery({
    queryKey: ["cantieri", "posa", cantiereId],
    queryFn: () => leggiPosa(cantiereId),
    refetchInterval: (q) => (pronta && q.state.data?.stato === "non_pronta" ? 2000 : false),
  });
  const scegliGiorni = p?.stato === "bozza" || p?.stato === "senza_giorni" || p?.stato === "altro_giorno";
  const { data: liberi = [] } = useQuery({ queryKey: ["cantieri", "posa", "liberi"], queryFn: () => giorniLiberi(), enabled: scegliGiorni });
  const { data: squadre = [] } = useQuery({ queryKey: ["cantieri", "squadre"], queryFn: elencoSquadre, enabled: p?.stato === "scelto" });
  const [testo, setTesto] = useState("");
  const [squadra, setSquadra] = useState<string | null>(null);
  const [orari, setOrari] = useState({ ora_inizio: "08:00", ora_fine: "17:00" });
  useEffect(() => setTesto(p?.bozza ?? ""), [p?.bozza]);
  useEffect(() => {
    if (p?.stato === "scelto") setSquadra(p.giorni.find((g) => g.giorno === p.risposta)?.can_squ_id ?? null);
  }, [p?.stato, p?.risposta, p?.giorni]);

  const dopo = (messaggio: string) => (nuova: Posa) => {
    avvisaOk(messaggio);
    coda.setQueryData(["cantieri", "posa", cantiereId], nuova);
    coda.invalidateQueries({ queryKey: ["cantieri"] });
  };
  const modificato = testo.trim() && testo !== p?.bozza ? testo : null;
  const giorni = useMutation({ mutationFn: (g: { giorno: string; can_squ_id: string | null }[]) => cambiaGiorniPosa(cantiereId, g), onSuccess: dopo("Giorni cambiati"), onError: avvisaErrore });
  const invia = useMutation({ mutationFn: () => inviaPosa(cantiereId, modificato), onSuccess: dopo("Richiesta inviata al cliente"), onError: avvisaErrore });
  const promemoria = useMutation({ mutationFn: () => promemoriaPosa(cantiereId, modificato), onSuccess: dopo("Promemoria inviato"), onError: avvisaErrore });
  const risposta = useMutation({ mutationFn: (r: string) => rispostaPosa(cantiereId, r), onSuccess: dopo("Risposta registrata"), onError: avvisaErrore });
  const prepara = useMutation({ mutationFn: () => preparaPosa(cantiereId), onSuccess: dopo("Controllato di nuovo"), onError: avvisaErrore });
  const conferma = useMutation({
    mutationFn: () => confermaPosa(cantiereId, { giorno: p!.risposta!, can_squ_id: squadra!, ...orari, testo: modificato }),
    onSuccess: dopo("Uscita creata e conferma inviata al cliente"),
    onError: avvisaErrore,
  });

  if (!p || p.stato === "non_pronta") return null;
  const stato = ETICHETTE_POSA[p.stato];
  const opzioni = liberi.map((l) => ({ value: l.giorno, label: `${giornoEsteso(l.giorno)} · ${l.squadre.map((s) => s.nome).join(", ")}` }));
  const cambia = (i: number, valore: string | null) => {
    if (!valore) return;
    const scelti = [0, 1].map((k) => (k === i ? valore : p.giorni[k]?.giorno)).filter(Boolean) as string[];
    if (scelti.length === 2) giorni.mutate(scelti.map((g) => ({ giorno: g, can_squ_id: liberi.find((l) => l.giorno === g)?.squadre[0]?.id ?? null })));
  };
  const attesa = p.stato === "inviata" || p.stato === "promemoria" || p.stato === "in_attesa" || p.stato === "da_leggere";

  return (
    <Paper withBorder p="sm" mb="sm">
      <Stack gap="xs">
        <Group justify="space-between">
          <Title order={5}>Giorno di montaggio</Title>
          <Badge variant="light" color={stato.colore}>
            {stato.etichetta}
          </Badge>
        </Group>

        {p.stato === "azienda" && <Text size="sm">Per le aziende non parte nessun messaggio automatico: il giorno si fissa come sempre.</Text>}
        {p.stato === "controlla_tipo" && (
          <Group gap="xs">
            <Text size="sm">
              Il tipo di cliente non torna (privato con partita IVA o ragione sociale, o il contrario).{" "}
              {soggettoId && <Anchor component={Link} to={`/anagrafiche/${soggettoId}`}>Apri la scheda</Anchor>}
            </Text>
            <Button size="compact-xs" variant="default" loading={prepara.isPending} onClick={() => prepara.mutate()}>
              Ricontrolla
            </Button>
          </Group>
        )}

        {scegliGiorni && (
          <Group grow>
            {[0, 1].map((i) => (
              <Select
                key={i}
                label={`Giorno ${i + 1}`}
                placeholder="Scegli un giorno libero"
                data={[...opzioni, ...(p.giorni[i] && !opzioni.some((o) => o.value === p.giorni[i].giorno) ? [{ value: p.giorni[i].giorno, label: giornoEsteso(p.giorni[i].giorno) }] : [])]}
                value={p.giorni[i]?.giorno ?? null}
                onChange={(v) => cambia(i, v)}
              />
            ))}
          </Group>
        )}

        {attesa && (
          <Text size="sm">
            Richiesta inviata il {formattaDataOra(p.chiesta_il!)}
            {p.promemoria_il ? `, promemoria il ${formattaDataOra(p.promemoria_il)}` : ""}. Giorni proposti: {p.giorni.map((g) => giornoEsteso(g.giorno)).join(" o ")}.
          </Text>
        )}
        {p.stato === "da_leggere" && (
          <Text size="sm" c="orange">
            Il cliente ha risposto con parole sue: {soggettoId ? <Anchor component={Link} to={`/anagrafiche/${soggettoId}`}>leggi la conversazione</Anchor> : "leggi la conversazione"} e segna cosa ha scelto.
          </Text>
        )}
        {p.stato === "scelto" && (
          <>
            <Text size="sm">
              Il cliente ha scelto <b>{giornoEsteso(p.risposta!)}</b>. Scegli squadra e orari: alla conferma nasce l'uscita in Pianificazione e parte il messaggio.
            </Text>
            <Group grow>
              <Select label="Squadra" data={squadre.map((s) => ({ value: s.id, label: s.nome }))} value={squadra} onChange={setSquadra} />
              <TextInput type="time" label="Dalle" value={orari.ora_inizio} onChange={(e) => setOrari({ ...orari, ora_inizio: e.currentTarget.value })} />
              <TextInput type="time" label="Alle" value={orari.ora_fine} onChange={(e) => setOrari({ ...orari, ora_fine: e.currentTarget.value })} />
            </Group>
          </>
        )}
        {p.stato === "confermata" && p.risposta && (
          <Text size="sm">
            Montaggio {giornoEsteso(p.risposta)}: uscita creata in Pianificazione e conferma inviata al cliente il {formattaDataOra(p.confermata_il!)}.
          </Text>
        )}

        {p.bozza && (
          <>
            <Textarea label="Messaggio (bozza, puoi modificarlo)" autosize minRows={4} value={testo} onChange={(e) => setTesto(e.currentTarget.value)} />
            <Destinatario p={p} />
          </>
        )}

        <Group gap="xs">
          {(p.stato === "bozza" || p.stato === "altro_giorno") && (
            <Button color="green" disabled={!p.destinatario} loading={invia.isPending} onClick={() => invia.mutate()}>
              Invia al cliente
            </Button>
          )}
          {p.stato === "promemoria" && (
            <Button color="green" disabled={!p.destinatario} loading={promemoria.isPending} onClick={() => promemoria.mutate()}>
              Invia promemoria
            </Button>
          )}
          {p.stato === "scelto" && (
            <Button color="green" disabled={!squadra || !p.destinatario} loading={conferma.isPending} onClick={() => conferma.mutate()}>
              Conferma e avvisa il cliente
            </Button>
          )}
        </Group>
        {attesa && <Scelte p={p} onRisposta={(r) => risposta.mutate(r)} />}
      </Stack>
    </Paper>
  );
}

/** In Pianificazione: commesse che aspettano un clic dell'ufficio per il giorno di montaggio. */
export function DaGestire() {
  const { data = [] } = useQuery({ queryKey: ["cantieri", "posa", "da-gestire"], queryFn: posaDaGestire });
  if (!data.length) return null;
  return (
    <Paper withBorder p="xs" mb="xs" bg="orange.0">
      <Text size="sm" fw={700}>
        Giorni di montaggio da gestire ({data.length})
      </Text>
      <Group gap="md">
        {data.map((p) => (
          <Anchor key={p.cantiere_id} component={Link} to={`/commesse/${p.cantiere_id}`} size="sm">
            {p.numero} · {p.cliente ?? "cliente"} · {ETICHETTE_POSA[p.stato].etichetta}
          </Anchor>
        ))}
      </Group>
    </Paper>
  );
}
