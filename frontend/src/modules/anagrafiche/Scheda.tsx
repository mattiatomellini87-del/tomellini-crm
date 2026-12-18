import { useState } from "react";
import { Alert, Anchor, Badge, Button, Grid, Group, Modal, Paper, Select, Stack, Text, TextInput, Title } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { useUtente } from "../../core/autenticazione";
import { SchedaCantiere } from "./Cantiere";
import { formattaDataOra } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import {
  archiviaSoggetto,
  impostaValidazione,
  leggiSoggetto,
  modificaSoggetto,
  possibiliDuplicati,
  puoModificare,
  ripristinaSoggetto,
  type SoggettoDettaglio,
  type StatoValidazione,
  vedeSoloSchedaRidotta,
} from "./api";
import { Documenti } from "./Documenti";
import { RUOLI, TIPI, VALIDAZIONE, vuotoANull } from "./etichette";
import { FormSoggetto } from "./FormSoggetto";
import { Recapiti } from "./Recapiti";
import { Timeline } from "./Timeline";

function Dato({ etichetta, valore }: { etichetta: string; valore: string | null | undefined }) {
  if (!valore) return null;
  return (
    <Text size="sm">
      <Text span c="dimmed">
        {etichetta}:
      </Text>{" "}
      {valore}
    </Text>
  );
}

/** Stato di validazione e possibili doppioni (spec 01 §11-bis). */
function Validazione({ s, modificabile }: { s: SoggettoDettaglio; modificabile: boolean }) {
  const qc = useQueryClient();
  const [aperta, setAperta] = useState(false);
  const [stato, setStato] = useState<StatoValidazione>(s.stato_validazione);
  const [nota, setNota] = useState(s.validazione_nota ?? "");
  const [originale, setOriginale] = useState<string | null>(s.duplicato_di_id);
  const { data: doppioni = [] } = useQuery({
    queryKey: ["anagrafiche", "duplicati", s.id],
    queryFn: () => possibiliDuplicati(s.id),
  });
  const salva = useMutation({
    mutationFn: () =>
      impostaValidazione(s.id, { stato, nota: vuotoANull(nota), duplicato_di_id: stato === "duplicato_rilevato" ? originale : null }),
    onSuccess: () => {
      avvisaOk("Stato di validazione aggiornato");
      setAperta(false);
      qc.invalidateQueries({ queryKey: ["anagrafiche"] });
    },
    onError: avvisaErrore,
  });
  const v = VALIDAZIONE[s.stato_validazione];

  return (
    <Paper withBorder p="md">
      <Group justify="space-between" mb="xs">
        <Title order={4}>Validazione dati</Title>
        {modificabile && (
          <Button size="xs" variant="light" onClick={() => setAperta(true)}>
            Cambia
          </Button>
        )}
      </Group>
      <Group gap="xs">
        <Badge color={v.colore} variant="light">
          {v.etichetta}
        </Badge>
        {s.validato_il && (
          <Text size="xs" c="dimmed">
            {formattaDataOra(s.validato_il)}
          </Text>
        )}
      </Group>
      {s.validazione_nota && (
        <Text size="sm" mt={4}>
          {s.validazione_nota}
        </Text>
      )}
      {s.duplicato_di_id && (
        <Anchor component={Link} to={`/anagrafiche/${s.duplicato_di_id}`} size="sm">
          Vai alla scheda originale
        </Anchor>
      )}
      {doppioni.length > 0 && (
        <Stack gap={4} mt="sm">
          <Text size="sm" fw={600}>
            Possibili doppioni
          </Text>
          {doppioni.map((d) => (
            <Text key={d.soggetto.id} size="sm">
              <Anchor component={Link} to={`/anagrafiche/${d.soggetto.id}`}>
                {d.soggetto.denominazione || "(senza nome)"}
              </Anchor>{" "}
              <Text span c="dimmed" size="xs">
                {d.motivi.join(", ")}
              </Text>
            </Text>
          ))}
        </Stack>
      )}

      <Modal opened={aperta} onClose={() => setAperta(false)} title="Stato di validazione">
        <Stack>
          <Select
            label="Stato"
            allowDeselect={false}
            data={Object.entries(VALIDAZIONE).map(([value, x]) => ({ value, label: x.etichetta }))}
            value={stato}
            onChange={(x) => x && setStato(x as StatoValidazione)}
          />
          {stato === "duplicato_rilevato" && (
            <Select
              label="È un doppione di"
              required
              data={doppioni.map((d) => ({ value: d.soggetto.id, label: d.soggetto.denominazione || "(senza nome)" }))}
              value={originale}
              onChange={setOriginale}
              description={doppioni.length ? undefined : "Nessun possibile doppione trovato"}
            />
          )}
          <TextInput label="Motivo" value={nota} onChange={(e) => setNota(e.currentTarget.value)} />
          <Group justify="flex-end">
            <Button loading={salva.isPending} disabled={stato === "duplicato_rilevato" && !originale} onClick={() => salva.mutate()}>
              Salva
            </Button>
          </Group>
        </Stack>
      </Modal>
    </Paper>
  );
}

/** Scheda del soggetto (spec 01 §4). */
export function Scheda() {
  const utente = useUtente();
  return vedeSoloSchedaRidotta(utente.ruolo) ? <SchedaCantiere /> : <SchedaCompleto />;
}

function SchedaCompleto() {
  const { id = "" } = useParams();
  const utente = useUtente();
  const qc = useQueryClient();
  const [modifica, setModifica] = useState(false);
  const [confermaArchivia, setConfermaArchivia] = useState(false);
  const { data: s, error } = useQuery({ queryKey: ["anagrafiche", "soggetto", id], queryFn: () => leggiSoggetto(id) });

  const aggiorna = () => qc.invalidateQueries({ queryKey: ["anagrafiche"] });
  const salva = useMutation({
    mutationFn: (d: Parameters<typeof modificaSoggetto>[1]) => modificaSoggetto(id, d),
    onSuccess: () => {
      avvisaOk("Soggetto aggiornato");
      setModifica(false);
      aggiorna();
    },
    onError: avvisaErrore,
  });
  const archivio = useMutation({
    mutationFn: (archivia: boolean) => (archivia ? archiviaSoggetto(id) : ripristinaSoggetto(id)),
    onSuccess: (x) => {
      avvisaOk(x.stato === "archiviato" ? "Soggetto archiviato" : "Soggetto ripristinato");
      setConfermaArchivia(false);
      aggiorna();
    },
    onError: avvisaErrore,
  });

  if (error) return <Alert color="red">{error.message}</Alert>;
  if (!s) return <Text c="dimmed">Caricamento…</Text>;

  const modificabile = puoModificare(utente.ruolo);

  return (
    <>
      <Anchor component={Link} to="/anagrafiche" size="sm">
        ‹ Anagrafiche
      </Anchor>
      <Group justify="space-between" mt="xs" mb="md" align="flex-start">
        <div>
          <Group gap="xs">
            <Title order={2}>{s.denominazione || "(senza nome)"}</Title>
            {s.stato === "archiviato" && (
              <Badge color="gray" variant="filled">
                archiviato
              </Badge>
            )}
          </Group>
          <Group gap="xs" mt={4}>
            <Badge variant="outline" color="dark">
              {TIPI[s.tipo]}
            </Badge>
            {s.ruoli.map((r) => (
              <Badge key={r} variant="light">
                {RUOLI[r]}
              </Badge>
            ))}
          </Group>
        </div>
        {modificabile && (
          <Group gap="xs">
            <Button variant="default" onClick={() => setModifica(true)}>
              Modifica dati
            </Button>
            {s.stato === "attivo" ? (
              <Button variant="subtle" color="gray" onClick={() => setConfermaArchivia(true)}>
                Archivia
              </Button>
            ) : (
              <Button variant="subtle" loading={archivio.isPending} onClick={() => archivio.mutate(false)}>
                Ripristina
              </Button>
            )}
          </Group>
        )}
      </Group>

      <Grid>
        <Grid.Col span={{ base: 12, md: 5 }}>
          <Stack>
            <Paper withBorder p="md">
              <Title order={4} mb="xs">
                Dati
              </Title>
              <Dato etichetta="Partita IVA" valore={s.partita_iva} />
              <Dato etichetta="Codice fiscale" valore={s.codice_fiscale} />
              <Dato etichetta="PEC" valore={s.pec} />
              <Dato etichetta="Codice SDI" valore={s.codice_sdi} />
              {s.note && (
                <Text size="sm" mt="xs" style={{ whiteSpace: "pre-wrap" }}>
                  {s.note}
                </Text>
              )}
              {!s.partita_iva && !s.codice_fiscale && !s.pec && !s.codice_sdi && !s.note && (
                <Text size="sm" c="dimmed">
                  Nessun dato inserito.
                </Text>
              )}
            </Paper>
            <Recapiti s={s} modificabile={modificabile} />
            <Validazione key={`${s.stato_validazione}-${s.validato_il}`} s={s} modificabile={modificabile} />
            <Documenti soggettoId={s.id} modificabile={modificabile} />
          </Stack>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 7 }}>
          <Timeline s={s} modificabile={modificabile} />
        </Grid.Col>
      </Grid>

      <Modal opened={modifica} onClose={() => setModifica(false)} title="Modifica dati" size="lg">
        <FormSoggetto
          iniziale={s}
          inSalvataggio={salva.isPending}
          etichettaSalva="Salva"
          onSalva={(d) => salva.mutate(d)}
          onAnnulla={() => setModifica(false)}
        />
      </Modal>

      <Modal opened={confermaArchivia} onClose={() => setConfermaArchivia(false)} title="Archiviare il soggetto?">
        <Text size="sm" mb="md">
          Il soggetto non comparirà più nell'elenco degli attivi. Nessun dato viene cancellato e si può ripristinare in qualsiasi momento.
        </Text>
        <Group justify="flex-end">
          <Button variant="default" onClick={() => setConfermaArchivia(false)}>
            Annulla
          </Button>
          <Button loading={archivio.isPending} onClick={() => archivio.mutate(true)}>
            Archivia
          </Button>
        </Group>
      </Modal>
    </>
  );
}
