import { useState } from "react";
import { Badge, Button, Checkbox, Group, Modal, Select, Stack, Table, Text, Title } from "@mantine/core";
import { useDebouncedValue } from "@mantine/hooks";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useUtente } from "../../core/autenticazione";
import { formattaDataOra, formattaTelefono } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { Pagina, Scorre } from "../../core/Pagina";
import { abbinaContatto, cercaSoggetti, contattiDaAbbinare, leggiSoggetto, puoModificare, type Contatto } from "./api";
import { CANALI } from "./etichette";
import classi from "./anagrafiche.module.css";

/** Coda dei contatti da numeri o indirizzi sconosciuti, da collegare a un soggetto (spec 01 §5). */
export function DaAbbinare() {
  const utente = useUtente();
  const qc = useQueryClient();
  const { data: contatti = [], isLoading } = useQuery({ queryKey: ["anagrafiche", "da-abbinare"], queryFn: contattiDaAbbinare });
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
    mutationFn: () => abbinaContatto(scelto!.id, { soggetto_id: soggettoId!, referente_id: referenteId, salva_recapito: salvaRecapito }),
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

  return (
    <Pagina titolo={<Title order={2}>Contatti da abbinare{contatti.length ? ` (${contatti.length})` : ""}</Title>}>
      <Scorre>
        {isLoading && <Text c="dimmed">Caricamento…</Text>}
        {!isLoading && !contatti.length && <Text c="dimmed">Nessun contatto da abbinare.</Text>}
        {contatti.length > 0 && (
          <div className={classi.larga}>
            <Table striped highlightOnHover stickyHeader>
              <Table.Thead>
                <Table.Tr>
                  <Table.Th w={130}>Data</Table.Th>
                  <Table.Th w={150}>Canale</Table.Th>
                  <Table.Th w={230}>Da</Table.Th>
                  <Table.Th>Messaggio</Table.Th>
                  {modificabile && <Table.Th w={90} />}
                </Table.Tr>
              </Table.Thead>
              <Table.Tbody>
                {contatti.map((c) => (
                  <Table.Tr key={c.id}>
                    <Table.Td>{formattaDataOra(c.data_ora)}</Table.Td>
                    <Table.Td>
                      <Badge color={CANALI[c.canale].colore} variant="light" leftSection={CANALI[c.canale].icona}>
                        {CANALI[c.canale].etichetta}
                      </Badge>
                    </Table.Td>
                    <Table.Td fw={600}>{mittente(c) || "(sconosciuto)"}</Table.Td>
                    <Table.Td>
                      {c.esito && (
                        <Badge variant="outline" mr={6}>
                          {c.esito}
                        </Badge>
                      )}
                      <Text span size="xs" lineClamp={2}>
                        {[c.oggetto, c.testo].filter(Boolean).join(" · ")}
                      </Text>
                    </Table.Td>
                    {modificabile && (
                      <Table.Td>
                        <Button variant="light" onClick={() => setScelto(c)}>
                          Abbina
                        </Button>
                      </Table.Td>
                    )}
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          </div>
        )}
      </Scorre>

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
            <Button disabled={!soggettoId} loading={abbina.isPending} onClick={() => abbina.mutate()}>
              Abbina
            </Button>
          </Group>
        </Stack>
      </Modal>
    </Pagina>
  );
}
