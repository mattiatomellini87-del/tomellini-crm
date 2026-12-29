import { useState } from "react";
import { Button, Checkbox, Group, Modal, SimpleGrid, Stack, Table, Text, TextInput } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { modificaPreventivo, referentiCliente, salvaReferente, type DatiReferente, type PreventivoDettaglio, type ReferenteStampato } from "./api";
import { nomeReferente } from "./clienti";
import { vuotoANull } from "./etichette";

const VUOTO = { nome: "", cognome: "", ruolo: "", telefono: "", email: "" };
type Campi = typeof VUOTO;
const CAMPI: { campo: keyof Campi; etichetta: string }[] = [
  { campo: "nome", etichetta: "Nome" },
  { campo: "cognome", etichetta: "Cognome" },
  { campo: "ruolo", etichetta: "Ruolo" },
  { campo: "telefono", etichetta: "Telefono" },
  { campo: "email", etichetta: "Email" },
];

const Intestazione = ({ scelta }: { scelta?: boolean }) => (
  <Table.Thead>
    <Table.Tr>
      {scelta && <Table.Th w={36} />}
      <Table.Th>Nome</Table.Th>
      <Table.Th>Ruolo</Table.Th>
      <Table.Th>Telefono</Table.Th>
      <Table.Th>Email</Table.Th>
      {scelta && <Table.Th w={100} />}
    </Table.Tr>
  </Table.Thead>
);

/** Referenti della versione inviata: sola lettura, com'erano all'invio. */
function Stampati({ referenti }: { referenti: ReferenteStampato[] }) {
  if (!referenti.length) return <Text c="dimmed">Nessun referente.</Text>;
  return (
    <Table>
      <Intestazione />
      <Table.Tbody>
        {referenti.map((r, i) => (
          <Table.Tr key={i}>
            <Table.Td>{r.nome}</Table.Td>
            <Table.Td>{r.ruolo}</Table.Td>
            <Table.Td>{r.telefono}</Table.Td>
            <Table.Td>{r.email}</Table.Td>
          </Table.Tr>
        ))}
      </Table.Tbody>
    </Table>
  );
}

function Scelta({ preventivo, chiudi }: { preventivo: PreventivoDettaglio; chiudi: () => void }) {
  const qc = useQueryClient();
  const chiave = ["preventivi", "referenti", preventivo.id];
  const { data, error } = useQuery({ queryKey: chiave, queryFn: () => referentiCliente(preventivo.id) });
  const [scelti, setScelti] = useState(preventivo.referenti_id);
  const [inModifica, setInModifica] = useState<string | null>(null);
  const [campi, setCampi] = useState<Campi>(VUOTO);
  const compilato = Object.values(campi).some((v) => v.trim());

  const pulisci = () => {
    setInModifica(null);
    setCampi(VUOTO);
  };
  /** Salva il referente scritto nei campi; se è nuovo lo spunta. */
  const registra = async () => {
    const dati = Object.fromEntries(CAMPI.map(({ campo }) => [campo, vuotoANull(campi[campo])])) as unknown as DatiReferente;
    const r = await salvaReferente(preventivo.id, dati, inModifica);
    const nuovi = inModifica || scelti.includes(r.id) ? scelti : [...scelti, r.id];
    setScelti(nuovi);
    pulisci();
    qc.invalidateQueries({ queryKey: ["preventivi"] });
    qc.invalidateQueries({ queryKey: ["anagrafiche"] });
    return nuovi;
  };
  const scheda = useMutation({ mutationFn: registra, onError: avvisaErrore });
  const salva = useMutation({
    mutationFn: async () => modificaPreventivo(preventivo.id, { referenti_id: compilato ? await registra() : scelti }),
    onSuccess: () => {
      avvisaOk("Referenti salvati");
      qc.invalidateQueries({ queryKey: ["preventivi"] });
      chiudi();
    },
    onError: avvisaErrore,
  });
  const occupato = scheda.isPending || salva.isPending;

  if (error) return <Text c="red">{error.message}</Text>;
  if (!data) return <Text c="dimmed">Caricamento…</Text>;
  return (
    <Stack>
      {data.length > 0 ? (
        <Table>
          <Intestazione scelta />
          <Table.Tbody>
            {data.map((r) => (
              <Table.Tr key={r.id}>
                <Table.Td>
                  <Checkbox
                    aria-label={`Metti ${nomeReferente(r)} nel preventivo`}
                    checked={scelti.includes(r.id)}
                    onChange={(e) => setScelti(e.currentTarget.checked ? [...scelti, r.id] : scelti.filter((x) => x !== r.id))}
                  />
                </Table.Td>
                <Table.Td fw={scelti.includes(r.id) ? 600 : undefined}>{nomeReferente(r)}</Table.Td>
                <Table.Td>{r.ruolo}</Table.Td>
                <Table.Td>{r.telefono}</Table.Td>
                <Table.Td>{r.email}</Table.Td>
                <Table.Td>
                  <Button
                    size="compact-sm"
                    variant="default"
                    disabled={occupato}
                    onClick={() => {
                      setInModifica(r.id);
                      setCampi({ nome: r.nome ?? "", cognome: r.cognome ?? "", ruolo: r.ruolo ?? "", telefono: r.telefono ?? "", email: r.email ?? "" });
                    }}
                  >
                    Modifica
                  </Button>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      ) : (
        <Text c="dimmed">Il cliente non ha ancora referenti.</Text>
      )}
      <Text fw={600} size="sm">
        {inModifica ? "Modifica referente" : "Nuovo referente"}
      </Text>
      <SimpleGrid cols={{ base: 1, sm: 5 }} spacing="xs">
        {CAMPI.map(({ campo, etichetta }) => (
          <TextInput
            key={campo}
            label={etichetta}
            value={campi[campo]}
            onChange={(e) => {
              const valore = e.currentTarget.value;
              setCampi((c) => ({ ...c, [campo]: valore }));
            }}
          />
        ))}
      </SimpleGrid>
      <Text size="xs" c="dimmed">
        I dati si salvano nella scheda del cliente.
      </Text>
      <Group justify="space-between">
        <Group gap="xs">
          <Button variant="default" disabled={!compilato || occupato} loading={scheda.isPending} onClick={() => scheda.mutate()}>
            {inModifica ? "Salva nella scheda cliente" : "Aggiungi alla scheda cliente"}
          </Button>
          {inModifica && (
            <Button variant="subtle" disabled={occupato} onClick={pulisci}>
              Annulla modifica
            </Button>
          )}
        </Group>
        <Group gap="xs">
          <Button variant="default" onClick={chiudi}>
            Annulla
          </Button>
          <Button color="green" disabled={scheda.isPending} loading={salva.isPending} onClick={() => salva.mutate()}>
            Salva
          </Button>
        </Group>
      </Group>
    </Stack>
  );
}

/** Referenti del preventivo (spec 04 §4.2-duodecies): in bozza si scelgono, dopo l'invio si leggono soltanto. */
export function Referenti({ preventivo, stampati, modificabile, chiudi }: {
  preventivo: PreventivoDettaglio;
  stampati: ReferenteStampato[];
  modificabile: boolean;
  chiudi: () => void;
}) {
  return (
    <Modal opened onClose={chiudi} title="Referenti del preventivo" size={960}>
      {modificabile ? <Scelta preventivo={preventivo} chiudi={chiudi} /> : <Stampati referenti={stampati} />}
    </Modal>
  );
}
