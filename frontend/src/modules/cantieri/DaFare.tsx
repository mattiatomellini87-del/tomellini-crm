import { useState } from "react";
import { Badge, Button, Card, Group, Modal, MultiSelect, Stack, Text, TextInput, Title } from "@mantine/core";
import { DateTimePicker } from "@mantine/dates";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Pagina, Scorre } from "../../core/Pagina";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { appuntamentoDaNota, cosaMancaDaNota, notaFatta, noteDaFare, useUtenti, type NotaDaFare } from "./api";
import { dataBreve } from "./etichette";
import classi from "./cantieri.module.css";

function CreaAppuntamento({ n, onFatto }: { n: NotaDaFare; onFatto: () => void }) {
  const { utenti, nomi } = useUtenti();
  const [titolo, setTitolo] = useState(`${n.cantiere_codice ?? n.cliente ?? "Nota"}: ${n.testo}`.slice(0, 120));
  const [inizio, setInizio] = useState<string | null>(null);
  const [persone, setPersone] = useState<string[]>([]);
  const crea = useMutation({
    mutationFn: () => {
      const da = new Date(inizio!);
      return appuntamentoDaNota(n, { titolo, inizio: da.toISOString(), fine: new Date(da.getTime() + 3600_000).toISOString(), partecipanti: persone });
    },
    onSuccess: () => {
      avvisaOk("Appuntamento creato. La nota resta da fare finché non premi Fatta");
      onFatto();
    },
    onError: avvisaErrore,
  });
  return (
    <Stack>
      <TextInput label="Titolo" value={titolo} onChange={(e) => setTitolo(e.currentTarget.value)} />
      <DateTimePicker label="Quando" value={inizio} onChange={(v) => setInizio(v as string | null)} />
      <MultiSelect label="Partecipanti" searchable data={utenti.filter((u) => u.attivo).map((u) => ({ value: u.id, label: nomi[u.id] }))} value={persone} onChange={setPersone} />
      <Group justify="flex-end">
        <Button color="green" disabled={!inizio} loading={crea.isPending} onClick={() => crea.mutate()}>
          Crea appuntamento
        </Button>
      </Group>
    </Stack>
  );
}

/** Note dei tecnici: restano "da fare" ed evidenziate finché l'ufficio non preme Fatta (Mattia, 26/12/2026). */
export function DaFare({ cantiereId }: { cantiereId?: string }) {
  const coda = useQueryClient();
  const { nomi } = useUtenti();
  const { data = [] } = useQuery({ queryKey: ["cantieri", "note-da-fare"], queryFn: noteDaFare });
  const [appuntamento, setAppuntamento] = useState<NotaDaFare | null>(null);
  const aggiorna = () => coda.invalidateQueries({ queryKey: ["cantieri"] });
  const esegui = useMutation({
    mutationFn: ({ f }: { f: () => Promise<unknown>; ok: string }) => f(),
    onSuccess: (_, { ok }) => {
      avvisaOk(ok);
      aggiorna();
    },
    onError: avvisaErrore,
  });
  const note = cantiereId ? data.filter((n) => n.can_can_id === cantiereId) : data;

  const elenco = (
    <Stack gap="xs">
      {note.map((n) => (
        <Card key={`${n.tipo}-${n.id}`} withBorder padding="xs" className={classi.daFare}>
          <Group justify="space-between" align="flex-start" wrap="nowrap">
            <div>
              <Group gap={6}>
                <Badge color="orange">Da fare</Badge>
                <Text size="sm" fw={600}>
                  {dataBreve(n.data)} · {nomi[n.cor_ute_id] ?? "…"}
                </Text>
                {n.can_can_id ? (
                  <Link to={`/cantieri/${n.can_can_id}`}>
                    {n.cantiere_codice} · {n.cantiere_nome}
                  </Link>
                ) : (
                  <Text size="sm">Lavoro non in elenco: {[n.cliente, n.luogo].filter(Boolean).join(" · ")}</Text>
                )}
                {n.cor_cal_id && <Badge variant="light">appuntamento creato</Badge>}
                {n.com_man_id && <Badge variant="light">in "cosa manca"</Badge>}
              </Group>
              <Text mt={4} className={classi.nota}>
                {n.testo}
              </Text>
            </div>
            <Group gap={4} wrap="nowrap">
              <Button size="xs" variant="default" onClick={() => setAppuntamento(n)}>
                Crea appuntamento
              </Button>
              {n.com_com_id && !n.com_man_id && (
                <Button size="xs" variant="default" onClick={() => esegui.mutate({ f: () => cosaMancaDaNota(n), ok: "Aggiunta a cosa manca della commessa" })}>
                  Aggiungi a cosa manca
                </Button>
              )}
              <Button size="xs" color="green" onClick={() => esegui.mutate({ f: () => notaFatta(n), ok: "Nota segnata come fatta" })}>
                Fatta
              </Button>
            </Group>
          </Group>
        </Card>
      ))}
      {note.length === 0 && <Text c="dimmed">Nessuna nota da fare</Text>}
      <Modal opened={!!appuntamento} onClose={() => setAppuntamento(null)} title="Crea appuntamento dalla nota">
        {appuntamento && (
          <CreaAppuntamento
            n={appuntamento}
            onFatto={() => {
              setAppuntamento(null);
              aggiorna();
            }}
          />
        )}
      </Modal>
    </Stack>
  );

  if (cantiereId) return elenco;
  return (
    <Pagina titolo={<Title order={2}>Note dei tecnici da fare ({note.length})</Title>}>
      <Scorre>{elenco}</Scorre>
    </Pagina>
  );
}
