import { useState } from "react";
import { Anchor, Badge, Button, Checkbox, Group, Modal, Select, Stack, Text, TextInput, Title } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { formattaDataOra } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import {
  archiviaSoggetto,
  impostaMessaggi,
  impostaValidazione,
  modificaSoggetto,
  possibiliDuplicati,
  ripristinaSoggetto,
  type SoggettoDettaglio,
  type StatoValidazione,
} from "./api";
import { Documenti } from "./Documenti";
import { FotoVideo } from "./FotoVideo";
import { VALIDAZIONE, vuotoANull } from "./etichette";
import { FormSoggetto } from "./FormSoggetto";
import { Matita, Recapiti, Riga, Vuoto } from "./Recapiti";
import { InAlto } from "./InAlto";
import classi from "./anagrafiche.module.css";

/** Stato di validazione e possibili doppioni (spec 01 §11-bis). */
function Validazione({ s, modificabile, barra }: { s: SoggettoDettaglio; modificabile: boolean; barra: HTMLElement | null }) {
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
    <div className={classi.riquadro}>
      {modificabile && (
        <InAlto barra={barra}>
          <Button variant="default" onClick={() => setAperta(true)}>
            Validazione
          </Button>
        </InAlto>
      )}
      <Group gap="xs">
        <Title order={4}>Validazione</Title>
        <Badge color={v.colore} variant="light">
          {v.etichetta}
        </Badge>
        {s.validato_il && (
          <Text size="xs" c="dimmed">
            {formattaDataOra(s.validato_il)}
          </Text>
        )}
        {modificabile && (
          <span style={{ marginLeft: "auto" }}>
            <Matita nome="Modifica validazione" onClick={() => setAperta(true)} />
          </span>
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
    </div>
  );
}

/** Consenso e stop ai messaggi automatici, solo per i privati (spec 01 §5.9). */
function Messaggi({ s, modificabile }: { s: SoggettoDettaglio; modificabile: boolean }) {
  const qc = useQueryClient();
  const salva = useMutation({
    mutationFn: (d: { consenso?: boolean; stop?: boolean }) => impostaMessaggi(s.id, d),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["anagrafiche"] }),
    onError: avvisaErrore,
  });
  if (s.tipo !== "privato" || s.partita_iva || s.ragione_sociale) return null;
  const data = (v: string | null) => (v ? ` (${formattaDataOra(v)})` : "");
  return (
    <div className={classi.riquadro}>
      <Title order={4}>Messaggi automatici</Title>
      <Checkbox
        size="xs"
        label={`Ha dato il consenso${data(s.messaggi_consenso_il)}`}
        checked={!!s.messaggi_consenso_il}
        disabled={!modificabile || salva.isPending}
        onChange={(e) => salva.mutate({ consenso: e.currentTarget.checked })}
      />
      <Checkbox
        size="xs"
        mt={6}
        label={`Non vuole altri messaggi${data(s.messaggi_stop_il)}`}
        checked={!!s.messaggi_stop_il}
        disabled={!modificabile || salva.isPending}
        onChange={(e) => salva.mutate({ stop: e.currentTarget.checked })}
      />
    </div>
  );
}

/** Scheda del soggetto: la colonna a destra della conversazione, con i pulsanti in alto (spec 01 §4). */
export function Scheda({ s, modificabile }: { s: SoggettoDettaglio; modificabile: boolean }) {
  const { id } = s;
  const qc = useQueryClient();
  const [modifica, setModifica] = useState(false);
  const [barra, setBarra] = useState<HTMLElement | null>(null);
  const [confermaArchivia, setConfermaArchivia] = useState(false);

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

  const apriModifica = modificabile ? () => setModifica(true) : null;
  const dati: [string, string | null][] = [
    ["Partita IVA", s.partita_iva],
    ["Codice fiscale", s.codice_fiscale],
    ["PEC", s.pec],
    ["Codice SDI", s.codice_sdi],
    ["Note", s.note],
  ];
  const compilati = dati.filter(([, valore]) => valore);

  return (
    <div className={classi.colonna}>
      <div className={classi.testata}>
        {modificabile && (
          <Button variant="default" onClick={() => setModifica(true)}>
            Modifica
          </Button>
        )}
        <Group gap={6} ref={setBarra} />
        <span style={{ flex: 1 }} />
        {modificabile &&
          (s.stato === "attivo" ? (
            <Button variant="subtle" color="gray" onClick={() => setConfermaArchivia(true)}>
              Archivia
            </Button>
          ) : (
            <Button variant="subtle" loading={archivio.isPending} onClick={() => archivio.mutate(false)}>
              Ripristina
            </Button>
          ))}
      </div>
      <div className={classi.scorre}>
        <Recapiti s={s} modificabile={modificabile} barra={barra} />
        <div className={classi.riquadro}>
          <Title order={4}>Dati</Title>
          {compilati.map(([etichetta, valore]) => (
            <Riga key={etichetta} etichetta={etichetta} onModifica={apriModifica}>
              {valore}
            </Riga>
          ))}
          {!compilati.length && <Vuoto testo="Nessun dato inserito." nome="Inserisci dati" onInserisci={apriModifica} />}
        </div>
        <Messaggi s={s} modificabile={modificabile} />
        <FotoVideo soggettoId={s.id} />
        <Documenti soggettoId={s.id} />
        <Validazione key={`${s.stato_validazione}-${s.validato_il}`} s={s} modificabile={modificabile} barra={barra} />
      </div>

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
    </div>
  );
}
