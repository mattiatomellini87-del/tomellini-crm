import { useState } from "react";
import {
  Anchor,
  Badge,
  Button,
  FileInput,
  Group,
  Modal,
  MultiSelect,
  NumberInput,
  Paper,
  SegmentedControl,
  Select,
  Stack,
  Text,
  TextInput,
  Textarea,
  Title,
} from "@mantine/core";
import { DatePickerInput, DateTimePicker } from "@mantine/dates";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apriDocumento, scaricaDocumento } from "../../core/api";
import { adessoInItalia, daOraItaliana, formattaDataOra } from "../../core/formati";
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
import { CANALI, ESITO_APPUNTAMENTO, ESITO_PERSA, dimensioneLeggibile, vuotoANull } from "./etichette";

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
      <Anchor size="sm" onClick={() => scaricaDocumento(a.documento_id, a.nome_originale).catch(avvisaErrore)}>
        📎 {a.nome_originale}
      </Anchor>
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

function Voce({ c, nomeOperatore, nomeReferente }: { c: Contatto; nomeOperatore: string; nomeReferente: string }) {
  const canale = CANALI[c.canale];
  return (
    <Paper withBorder p="sm">
      <Group justify="space-between" wrap="nowrap" align="flex-start">
        <Group gap="xs">
          <Badge color={canale.colore} variant="light" leftSection={canale.icona}>
            {canale.etichetta}
          </Badge>
          {c.direzione && (
            <Text size="sm" c="dimmed" title={c.direzione === "entrata" ? "In entrata" : "In uscita"}>
              {c.direzione === "entrata" ? "↓ entrata" : "↑ uscita"}
            </Text>
          )}
          {c.esito === ESITO_PERSA && (
            <Badge color="red" variant="light">
              persa
            </Badge>
          )}
          {c.esito && c.esito !== ESITO_PERSA && <Badge variant="outline">{c.esito}</Badge>}
          {c.appuntamento_id && <Badge color="tomellini" variant="light">appuntamento in calendario</Badge>}
        </Group>
        <Text size="sm" c="dimmed" style={{ whiteSpace: "nowrap" }}>
          {formattaDataOra(c.data_ora)}
        </Text>
      </Group>
      {c.oggetto && (
        <Text fw={600} mt={4}>
          {c.oggetto}
        </Text>
      )}
      {c.testo && (
        <Text size="sm" mt={4} style={{ whiteSpace: "pre-wrap" }}>
          {c.testo}
        </Text>
      )}
      <Group gap="md" mt={4}>
        {c.durata_sec != null && c.durata_sec > 0 && (
          <Text size="xs" c="dimmed">
            Durata {Math.floor(c.durata_sec / 60)}:{String(c.durata_sec % 60).padStart(2, "0")}
          </Text>
        )}
        {c.mittente && (
          <Text size="xs" c="dimmed">
            {c.mittente}
          </Text>
        )}
        {nomeReferente && (
          <Text size="xs" c="dimmed">
            Referente: {nomeReferente}
          </Text>
        )}
        {nomeOperatore && (
          <Text size="xs" c="dimmed">
            Operatore: {nomeOperatore}
          </Text>
        )}
      </Group>
      {c.allegati.length > 0 && (
        <Stack gap={2} mt="xs">
          {c.allegati.map((a) => (
            <VoceAllegato key={a.documento_id} a={a} />
          ))}
        </Stack>
      )}
    </Paper>
  );
}

/** Timeline del soggetto (spec 01 §4 e §5): dal più recente in alto, con filtri e inserimento manuale. */
export function Timeline({ s, modificabile }: { s: SoggettoDettaglio; modificabile: boolean }) {
  const qc = useQueryClient();
  const [recentiPrima, setRecentiPrima] = useState(true);
  const [canale, setCanale] = useState<string | null>(null);
  const [direzione, setDirezione] = useState<string | null>(null);
  const [operatore, setOperatore] = useState<string | null>(null);
  const [periodo, setPeriodo] = useState<[string | null, string | null]>([null, null]);
  const [bozza, setBozza] = useState<Bozza | null>(null);

  const filtri = {
    canale: canale as Canale | null,
    direzione: direzione as Direzione | null,
    operatore_id: operatore,
    dal: periodo[0] ? daOraItaliana(`${periodo[0]} 00:00:00`) : null,
    al: periodo[1] ? daOraItaliana(`${periodo[1]} 23:59:59`) : null,
    piu_recenti_prima: recentiPrima,
  };
  const { data: contatti = [], isLoading } = useQuery({
    queryKey: ["anagrafiche", "timeline", s.id, filtri],
    queryFn: () => timeline(s.id, filtri),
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
    onSuccess: (c) => {
      avvisaOk(c.appuntamento_id ? "Salvato e appuntamento messo in calendario" : "Salvato nella timeline");
      setBozza(null);
      qc.invalidateQueries({ queryKey: ["anagrafiche"] });
      qc.invalidateQueries({ queryKey: ["core", "calendario"] });
    },
    onError: avvisaErrore,
  });

  const opzioniUtenti = utenti.filter((u) => u.attivo).map((u) => ({ value: u.id, label: `${u.nome} ${u.cognome}`.trim() || u.email }));

  return (
    <Paper withBorder p="md">
      <Group justify="space-between" mb="sm">
        <Title order={4}>Storico contatti</Title>
        {modificabile && (
          <Group gap="xs">
            <Button size="xs" variant="light" onClick={() => setBozza(bozzaNuova("nota", s.denominazione))}>
              Aggiungi nota
            </Button>
            <Button size="xs" variant="light" onClick={() => setBozza(bozzaNuova("telefono", s.denominazione))}>
              Registra telefonata
            </Button>
          </Group>
        )}
      </Group>

      <Group mb="sm" align="flex-end" gap="xs">
        <Select
          size="xs"
          label="Canale"
          clearable
          placeholder="Tutti"
          w={130}
          data={Object.entries(CANALI).map(([value, c]) => ({ value, label: c.etichetta }))}
          value={canale}
          onChange={setCanale}
        />
        <Select
          size="xs"
          label="Direzione"
          clearable
          placeholder="Tutte"
          w={120}
          data={[
            { value: "entrata", label: "Entrata" },
            { value: "uscita", label: "Uscita" },
          ]}
          value={direzione}
          onChange={setDirezione}
        />
        <Select size="xs" label="Operatore" clearable placeholder="Tutti" w={160} data={opzioniUtenti} value={operatore} onChange={setOperatore} />
        <DatePickerInput
          size="xs"
          type="range"
          label="Periodo"
          placeholder="Sempre"
          clearable
          valueFormat="DD/MM/YYYY"
          w={210}
          value={periodo}
          onChange={(v) => setPeriodo(v as [string | null, string | null])}
        />
        <Button size="xs" variant="default" onClick={() => setRecentiPrima(!recentiPrima)}>
          {recentiPrima ? "↓ Più recenti in alto" : "↑ Più vecchi in alto"}
        </Button>
      </Group>

      <Stack gap="xs">
        {isLoading && <Text c="dimmed">Caricamento…</Text>}
        {!isLoading && !contatti.length && <Text c="dimmed">Nessun contatto.</Text>}
        {contatti.map((c) => (
          <Voce key={c.id} c={c} nomeOperatore={nomeUtente(c.operatore_id)} nomeReferente={nomeReferente(c.referente_id)} />
        ))}
      </Stack>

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
                <Paper withBorder p="sm" bg="tomellini.0">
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
    </Paper>
  );
}
