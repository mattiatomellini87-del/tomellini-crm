import { Alert, Badge, Button, Group, Stack, Switch, Table, Text, Title } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { useUtente } from "../../core/autenticazione";
import { formattaDataOra, formattaTelefono } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { Pagina, Scorre } from "../../core/Pagina";
import { useTelefono } from "../../core/Telefono";
import { fermaPercorso, impostazioni, percorsi, preparaBozza, salvaImpostazioni, type Percorso } from "./api";

const LAVORI: Record<string, string> = {
  finestre_porte: "Finestre e porte",
  ringhiere: "Ringhiere e cancelli",
  inferriate: "Inferriate",
  scuri: "Scuri e persiane",
  altro: "Altro",
};
const CHIAVE = ["agenti_ia", "percorsi"];
const finito = (p: Percorso) => p.passo === "concluso" || p.passo === "ufficio";

/** Colori della specifica 09 §4.5: blu = ci lavora il CRM, verde = a buon fine, arancione = aspetta l'ufficio. */
function stato(p: Percorso): { testo: string; colore: string; nota?: string | null } {
  if (p.bozza_stato === "creata") return { testo: "Bozza da controllare", colore: "green" };
  if (p.bozza_stato === "richiesta") return { testo: "Preparo la bozza", colore: "blue" };
  if (p.bozza_stato === "attesa_scheda") return { testo: "Abbina il numero", colore: "orange", nota: "La bozza parte quando il numero ha una scheda" };
  if (p.bozza_stato === "errore") return { testo: "Bozza non riuscita", colore: "red", nota: p.bozza_errore };
  if (finito(p)) return { testo: "Tocca all'ufficio", colore: "orange", nota: p.motivo };
  if (p.passo === "attesa") return { testo: "Leggo i messaggi", colore: "blue" };
  return { testo: "Aspetto il cliente", colore: "blue" };
}

function Azioni({ p }: { p: Percorso }) {
  const qc = useQueryClient();
  const opzioni = { onSettled: () => qc.invalidateQueries({ queryKey: CHIAVE }), onError: avvisaErrore };
  const ferma = useMutation({ mutationFn: () => fermaPercorso(p.id), ...opzioni });
  const bozza = useMutation({ mutationFn: () => preparaBozza(p.id), ...opzioni });
  if (p.preventivo_id)
    return (
      <Button size="compact-sm" component={Link} to={`/preventivi/${p.preventivo_id}`}>
        Apri il preventivo
      </Button>
    );
  if (!finito(p))
    return (
      <Button size="compact-sm" variant="default" loading={ferma.isPending} onClick={() => ferma.mutate()}>
        Ferma
      </Button>
    );
  if (p.bozza_stato === "richiesta") return null;
  return (
    <Button size="compact-sm" variant="default" loading={bozza.isPending} onClick={() => bozza.mutate()}>
      {p.bozza_stato === "errore" ? "Riprova la bozza" : "Prepara la bozza"}
    </Button>
  );
}

/** Riga nella conversazione di Anagrafiche: a che punto è la richiesta del cliente nuovo (spec 08 §4.6). */
export function StatoRichiesta({ numero }: { numero: string }) {
  const { data = [] } = useQuery({ queryKey: [...CHIAVE, numero], queryFn: () => percorsi(numero), refetchInterval: 15_000 });
  const p = data[0];
  if (!p) return null;
  const s = stato(p);
  const dettaglio = [p.lavoro && LAVORI[p.lavoro], s.nota].filter(Boolean).join(" · ");
  return (
    <Group gap={8} wrap="nowrap">
      <Badge variant="light" color={s.colore} style={{ flex: "none" }}>
        {s.testo}
      </Badge>
      <Text size="xs" c="dimmed" truncate flex={1} title={dettaglio}>
        {dettaglio}
      </Text>
      <Azioni p={p} />
    </Group>
  );
}

const Cliente = ({ p }: { p: Percorso }) => (
  <Link to={p.soggetto_id ? `/anagrafiche/${p.soggetto_id}` : "/anagrafiche/da-abbinare"}>{p.cliente || formattaTelefono(p.numero)}</Link>
);

const Stato = ({ p }: { p: Percorso }) => {
  const s = stato(p);
  return (
    <>
      <Badge variant="light" color={s.colore}>
        {s.testo}
      </Badge>
      {s.nota && (
        <Text size="xs" c="dimmed">
          {s.nota}
        </Text>
      )}
    </>
  );
};

/** Pagina Proposte IA: interruttore della prima risposta (solo Amministratore) e ultime richieste (spec 08 §4.6). */
export function PrimaRisposta() {
  const { ruolo } = useUtente();
  const telefono = useTelefono();
  const qc = useQueryClient();
  const { data: imp } = useQuery({ queryKey: ["agenti_ia", "impostazioni"], queryFn: impostazioni });
  const { data = [], isLoading } = useQuery({ queryKey: CHIAVE, queryFn: () => percorsi(), refetchInterval: 30_000 });
  const salva = useMutation({
    mutationFn: salvaImpostazioni,
    onSuccess: (d) => {
      qc.setQueryData(["agenti_ia", "impostazioni"], d);
      avvisaOk(d.prima_risposta_attiva ? "Prima risposta accesa" : "Prima risposta spenta");
    },
    onError: avvisaErrore,
  });
  const attiva = imp?.prima_risposta_attiva ?? false;

  return (
    <Pagina titolo={<Title order={2}>Proposte IA</Title>}>
      <Alert color={attiva ? "green" : "gray"} mb="sm">
        <Switch
          checked={attiva}
          disabled={!imp || ruolo !== "amministratore" || salva.isPending}
          onChange={(e) => salva.mutate({ prima_risposta_attiva: e.currentTarget.checked })}
          label={`Prima risposta automatica ai privati: ${attiva ? "accesa" : "spenta"}`}
          description="Saluta i clienti privati nuovi su WhatsApp, fa le domande per il preventivo e ne prepara la bozza. Il preventivo lo controlla e lo invia l'ufficio."
        />
      </Alert>
      <Scorre>
        {!isLoading && data.length === 0 ? (
          <Text c="dimmed">Nessuna richiesta.</Text>
        ) : telefono ? (
          <Stack gap="md">
            {data.map((p) => (
              <Stack key={p.id} gap={4}>
                <Group justify="space-between">
                  <Cliente p={p} />
                  <Text size="xs" c="dimmed">
                    {formattaDataOra(p.creato_il)}
                  </Text>
                </Group>
                <Text size="sm">{[p.lavoro && LAVORI[p.lavoro], p.riassunto].filter(Boolean).join(" · ")}</Text>
                <div>
                  <Stato p={p} />
                </div>
                <div>
                  <Azioni p={p} />
                </div>
              </Stack>
            ))}
          </Stack>
        ) : (
          <Table striped highlightOnHover stickyHeader>
            <Table.Thead>
              <Table.Tr>
                <Table.Th>Arrivata</Table.Th>
                <Table.Th>Cliente</Table.Th>
                <Table.Th>Lavoro</Table.Th>
                <Table.Th>Richiesta</Table.Th>
                <Table.Th>Stato</Table.Th>
                <Table.Th />
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {data.map((p) => (
                <Table.Tr key={p.id}>
                  <Table.Td style={{ whiteSpace: "nowrap" }}>{formattaDataOra(p.creato_il)}</Table.Td>
                  <Table.Td>
                    <Cliente p={p} />
                  </Table.Td>
                  <Table.Td>{p.lavoro && LAVORI[p.lavoro]}</Table.Td>
                  <Table.Td>{p.riassunto}</Table.Td>
                  <Table.Td>
                    <Stato p={p} />
                  </Table.Td>
                  <Table.Td ta="right">
                    <Azioni p={p} />
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        )}
      </Scorre>
    </Pagina>
  );
}
