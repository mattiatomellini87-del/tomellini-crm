import { useState } from "react";
import { Button, Checkbox, Group, Select, Table, Text, TextInput, Title } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { elencoInterni, modificaInterno, nuovoInterno, utentiPerInterni, type Interno } from "./api";

/** Interni del centralino abbinati agli utenti (solo Amministratore, specifica 07 §4.9). */
export function Interni() {
  const qc = useQueryClient();
  const { data: interni = [], isLoading } = useQuery({
    queryKey: ["integrazioni", "interni"],
    queryFn: elencoInterni,
  });
  const { data: utenti = [] } = useQuery({
    queryKey: ["core", "utenti"],
    queryFn: utentiPerInterni,
  });
  const [numero, setNumero] = useState("");
  const aggiorna = () => qc.invalidateQueries({ queryKey: ["integrazioni"] });

  const scelte = utenti
    .filter((u) => u.attivo)
    .map((u) => ({
      value: u.id,
      label: `${u.nome ?? ""} ${u.cognome ?? ""}`.trim() || u.email,
    }));

  const crea = useMutation({
    mutationFn: () =>
      nuovoInterno({
        numero: numero.trim(),
        descrizione: null,
        utente_id: null,
        avvisi: true,
      }),
    onSuccess: () => {
      avvisaOk("Interno aggiunto");
      setNumero("");
      aggiorna();
    },
    onError: avvisaErrore,
  });
  const modifica = useMutation({
    mutationFn: ({ id, dati }: { id: string; dati: Partial<Interno> }) => modificaInterno(id, dati),
    onSuccess: aggiorna,
    onError: avvisaErrore,
  });

  return (
    <>
      <Title order={2} mb="xs">
        Interni del centralino
      </Title>
      <Text c="dimmed" mb="md">
        Abbina ogni telefono a chi lo usa. Quando chiama un cliente, la finestra della chiamata si apre a chi ha "Riceve
        la finestra".
      </Text>

      <Table striped>
        <Table.Thead>
          <Table.Tr>
            <Table.Th>Interno</Table.Th>
            <Table.Th>Descrizione</Table.Th>
            <Table.Th>Utente</Table.Th>
            <Table.Th>Riceve la finestra</Table.Th>
            <Table.Th>Attivo</Table.Th>
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {isLoading && (
            <Table.Tr>
              <Table.Td colSpan={5}>
                <Text c="dimmed">Caricamento…</Text>
              </Table.Td>
            </Table.Tr>
          )}
          {interni.map((i) => (
            <Table.Tr key={i.id}>
              <Table.Td fw={600}>{i.numero}</Table.Td>
              <Table.Td>
                <TextInput
                  size="xs"
                  defaultValue={i.descrizione ?? ""}
                  placeholder="es. Ufficio, Produzione"
                  onBlur={(e) => {
                    const valore = e.currentTarget.value.trim();
                    if (valore !== (i.descrizione ?? ""))
                      modifica.mutate({
                        id: i.id,
                        dati: { descrizione: valore || null },
                      });
                  }}
                />
              </Table.Td>
              <Table.Td>
                <Select
                  size="xs"
                  data={scelte}
                  value={i.utente_id}
                  clearable
                  placeholder="Nessuno"
                  onChange={(v) => modifica.mutate({ id: i.id, dati: { utente_id: v } })}
                />
              </Table.Td>
              <Table.Td>
                <Checkbox
                  checked={i.avvisi}
                  onChange={(e) =>
                    modifica.mutate({
                      id: i.id,
                      dati: { avvisi: e.currentTarget.checked },
                    })
                  }
                />
              </Table.Td>
              <Table.Td>
                <Checkbox
                  checked={i.attivo}
                  onChange={(e) =>
                    modifica.mutate({
                      id: i.id,
                      dati: { attivo: e.currentTarget.checked },
                    })
                  }
                />
              </Table.Td>
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          crea.mutate();
        }}
      >
        <Group mt="md" align="flex-end">
          <TextInput
            label="Nuovo interno"
            placeholder="es. 201"
            value={numero}
            onChange={(e) => setNumero(e.currentTarget.value.replace(/\D/g, ""))}
          />
          <Button type="submit" disabled={!numero} loading={crea.isPending}>
            Aggiungi
          </Button>
        </Group>
      </form>
    </>
  );
}
