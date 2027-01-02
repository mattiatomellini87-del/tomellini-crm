import { useContext, useState } from "react";
import { Anchor, Button, Checkbox, Group, Modal, Select, Stack, Text, Title, UnstyledButton } from "@mantine/core";
import { useDebouncedValue, useMediaQuery } from "@mantine/hooks";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { useUtente } from "../../core/autenticazione";
import { formattaTelefono } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { abbinaContatto, cercaSoggetti, contattiDaAbbinare, leggiSoggetto, puoModificare, type Contatto } from "./api";
import { anteprima, Icona, Iniziali, quando } from "./Conversazioni";
import { OGNI } from "./etichette";
import { Inserti, Risposta, usaFinestre } from "./Risposta";
import { Messaggi } from "./Timeline";
import classi from "./anagrafiche.module.css";

/** Coda dei contatti da numeri o indirizzi sconosciuti, raggruppati per mittente, da collegare a un soggetto (spec 01 §4 e §5). */
export function DaAbbinare() {
  const utente = useUtente();
  const qc = useQueryClient();
  const inserti = useContext(Inserti);
  const { data: contatti = [], isLoading, error } = useQuery({
    queryKey: ["anagrafiche", "da-abbinare"],
    queryFn: contattiDaAbbinare,
    refetchInterval: OGNI,
  });
  const largo = useMediaQuery("(min-width: 1200px)", undefined, { getInitialValueInEffect: false });
  const [aperto, setAperto] = useState<string | null>(null);
  const [scelto, setScelto] = useState<Contatto | null>(null);
  const [ricerca, setRicerca] = useState("");
  const [cerca] = useDebouncedValue(ricerca, 300);
  const [soggettoId, setSoggettoId] = useState<string | null>(null);
  const [referenteId, setReferenteId] = useState<string | null>(null);
  const [salvaRecapito, setSalvaRecapito] = useState(true);

  const { data: trovati = [] } = useQuery({
    queryKey: ["anagrafiche", "soggetti", { testo: cerca, limite: 20 }],
    queryFn: () => cercaSoggetti({ testo: cerca, limite: 20, stato: "attivo" }),
    enabled: scelto !== null && cerca.trim().length >= 2,
  });
  const { data: soggetto } = useQuery({
    queryKey: ["anagrafiche", "soggetto", soggettoId],
    queryFn: () => leggiSoggetto(soggettoId!),
    enabled: soggettoId !== null,
  });

  const abbina = useMutation({
    mutationFn: (d: { contatto: string; soggetto_id: string; referente_id: string | null; salva_recapito: boolean }) => {
      const { contatto, ...dati } = d;
      return abbinaContatto(contatto, dati);
    },
    onSuccess: () => {
      avvisaOk("Contatto abbinato");
      chiudi();
      qc.invalidateQueries({ queryKey: ["anagrafiche"] });
    },
    onError: avvisaErrore,
  });

  function chiudi() {
    setScelto(null);
    setRicerca("");
    setSoggettoId(null);
    setReferenteId(null);
    setSalvaRecapito(true);
  }

  const modificabile = puoModificare(utente.ruolo);
  const mittente = (c: Contatto) => (c.mittente && c.mittente.startsWith("+") ? formattaTelefono(c.mittente) : c.mittente);

  // Un mittente, una conversazione. Senza mittente ogni contatto sta da solo.
  const gruppi = new Map<string, Contatto[]>();
  for (const c of contatti) {
    const chiave = c.mittente || c.id;
    gruppi.set(chiave, [...(gruppi.get(chiave) ?? []), c]);
  }
  const chiavi = [...gruppi.keys()];
  const attivo = aperto && gruppi.has(aperto) ? aperto : largo ? chiavi[0] : undefined;
  const messaggi = attivo ? gruppi.get(attivo)! : [];
  const nome = (c: Contatto) => mittente(c) || "(sconosciuto)";
  const profilo = (gruppo: Contatto[]) => gruppo.find((c) => c.nome_mittente)?.nome_mittente;
  const titolo = (gruppo: Contatto[]) => [profilo(gruppo), nome(gruppo[0])].filter(Boolean).join(" · ");
  const suggerito = messaggi.find((c) => c.suggerito_id);
  const { data: finestre = [] } = usaFinestre(null, modificabile ? (messaggi[0]?.mittente ?? null) : null);

  return (
    <div className={`${classi.chat} ${classi.senzaScheda}`} data-aperta={attivo ? true : undefined}>
      <div className={`${classi.colonna} ${classi.elenco}`}>
        <div className={classi.scorre}>
          {chiavi.map((k) => {
            const c = gruppi.get(k)![0];
            return (
              <UnstyledButton key={k} className={classi.conversazione} aria-current={k === attivo ? "true" : undefined} onClick={() => setAperto(k)}>
                <Iniziali nome="" size={34} />
                <div className={classi.dentro}>
                  <Group justify="space-between" wrap="nowrap" gap={6}>
                    <Text size="sm" fw={600} truncate>
                      {titolo(gruppi.get(k)!)}
                    </Text>
                    <Text size="xs" c="dimmed">
                      {quando(c.data_ora)}
                    </Text>
                  </Group>
                  <Group wrap="nowrap" gap={5}>
                    <Icona u={c} />
                    <Text size="xs" truncate>
                      {anteprima(c)}
                    </Text>
                  </Group>
                </div>
              </UnstyledButton>
            );
          })}
          {!contatti.length && (
            <Text c={error ? "red" : "dimmed"} p={12}>
              {isLoading ? "Caricamento…" : error ? error.message : "Nessun contatto da abbinare."}
            </Text>
          )}
        </div>
      </div>
      <div className={classi.conversa}>
        {attivo && (
          <div className={classi.colonna}>
            <div className={classi.testata}>
              <Button variant="default" className={classi.soloStretto} onClick={() => setAperto(null)}>
                Elenco
              </Button>
              <Title order={3} className={classi.nome}>
                {titolo(messaggi)}
              </Title>
              <span style={{ flex: 1 }} />
              {modificabile && <Button onClick={() => setScelto(messaggi[0])}>Abbina</Button>}
            </div>
            {suggerito && (
              <div className={classi.testata}>
                <Text size="sm">
                  Forse è già in anagrafica:{" "}
                  <Anchor component={Link} to={`/anagrafiche/${suggerito.suggerito_id}`} fw={600}>
                    {suggerito.suggerito_nome}
                  </Anchor>
                </Text>
                <span style={{ flex: 1 }} />
                {modificabile && (
                  <Button
                    variant="light"
                    loading={abbina.isPending}
                    onClick={() =>
                      abbina.mutate({ contatto: suggerito.id, soggetto_id: suggerito.suggerito_id!, referente_id: null, salva_recapito: true })
                    }
                  >
                    Sì, abbina
                  </Button>
                )}
              </div>
            )}
            {inserti && modificabile && messaggi[0].mittente && (
              <inserti.Scheda key={`scheda-${attivo}`} mittente={messaggi[0].mittente} suggerito={Boolean(suggerito)} />
            )}
            <Messaggi key={attivo} contatti={messaggi} chi={(c) => (c.direzione === "uscita" ? "Noi" : nome(c))} />
            {finestre.length > 0 && (
              <div className={classi.scrivi}>
                <Risposta key={attivo} soggettoId={null} finestre={finestre} />
              </div>
            )}
          </div>
        )}
      </div>

      <Modal opened={scelto !== null} onClose={chiudi} title="Abbina a un soggetto">
        <Stack>
          <Select
            label="Soggetto"
            placeholder="Scrivi almeno 2 lettere"
            searchable
            searchValue={ricerca}
            onSearchChange={setRicerca}
            filter={({ options }) => options}
            data={trovati.map((s) => ({ value: s.id, label: s.denominazione || "(senza nome)" }))}
            value={soggettoId}
            onChange={(v) => {
              setSoggettoId(v);
              setReferenteId(null);
            }}
            nothingFoundMessage={cerca.trim().length >= 2 ? "Nessun soggetto trovato" : undefined}
          />
          {soggetto && soggetto.referenti.length > 0 && (
            <Select
              label="Referente"
              clearable
              data={soggetto.referenti.map((r) => ({ value: r.id, label: `${r.nome ?? ""} ${r.cognome ?? ""}`.trim() || "(senza nome)" }))}
              value={referenteId}
              onChange={setReferenteId}
            />
          )}
          {scelto?.mittente && (
            <Checkbox
              label={`Salva ${mittente(scelto)} nei recapiti del soggetto`}
              checked={salvaRecapito}
              onChange={(e) => setSalvaRecapito(e.currentTarget.checked)}
            />
          )}
          <Group justify="flex-end">
            <Button disabled={!soggettoId} loading={abbina.isPending} onClick={() =>
                abbina.mutate({ contatto: scelto!.id, soggetto_id: soggettoId!, referente_id: referenteId, salva_recapito: salvaRecapito })
              }
            >
              Abbina
            </Button>
          </Group>
        </Stack>
      </Modal>
    </div>
  );
}
