import { useState } from "react";
import { Badge, Button, Group, Modal, PasswordInput, Select, Stack, Table, Text, TextInput, Title } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useUtente } from "../../core/autenticazione";
import { formattaTelefono } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { Pagina, Scorre } from "../../core/Pagina";
import { NOMI_RUOLI, type Ruolo } from "../../core/tipi";
import { creaUtente, disattivaUtente, elencoUtenti, riattivaUtente, type NuovoUtente } from "./api";

const VUOTO: NuovoUtente = { email: "", password: "", nome: "", cognome: "", ruolo: "ufficio", telefono: null };

/** Gestione utenti (solo Amministratore, specifica 00 §4.1 e 09 §4.3). */
export function Utenti() {
  const io = useUtente();
  const qc = useQueryClient();
  const { data: utenti = [], isLoading } = useQuery({ queryKey: ["core", "utenti"], queryFn: elencoUtenti });
  const [nuovo, setNuovo] = useState<NuovoUtente | null>(null);

  const aggiorna = () => qc.invalidateQueries({ queryKey: ["core", "utenti"] });
  const crea = useMutation({
    mutationFn: creaUtente,
    onSuccess: () => {
      avvisaOk("Utente creato");
      setNuovo(null);
      aggiorna();
    },
    onError: avvisaErrore,
  });
  const cambiaAttivo = useMutation({
    mutationFn: ({ id, attivo }: { id: string; attivo: boolean }) => (attivo ? riattivaUtente(id) : disattivaUtente(id)),
    onSuccess: (u) => {
      avvisaOk(u.attivo ? "Utente riattivato" : "Utente disattivato");
      aggiorna();
    },
    onError: avvisaErrore,
  });

  const ordinati = [...utenti].sort((a, b) => `${a.cognome} ${a.nome}`.localeCompare(`${b.cognome} ${b.nome}`));

  return (
    <Pagina titolo={<Title order={2}>Utenti</Title>} azioni={<Button onClick={() => setNuovo(VUOTO)}>Nuovo utente</Button>}>
      <Scorre>
        <Table striped highlightOnHover stickyHeader>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Nome</Table.Th>
              <Table.Th>Email</Table.Th>
              <Table.Th>Telefono</Table.Th>
              <Table.Th>Ruolo</Table.Th>
              <Table.Th>Stato</Table.Th>
              <Table.Th />
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {isLoading && (
              <Table.Tr>
                <Table.Td colSpan={6}>
                  <Text c="dimmed">Caricamento…</Text>
                </Table.Td>
              </Table.Tr>
            )}
            {ordinati.map((u) => (
              <Table.Tr key={u.id}>
                <Table.Td>
                  {u.nome} {u.cognome}
                </Table.Td>
                <Table.Td>{u.email}</Table.Td>
                <Table.Td>{formattaTelefono(u.telefono)}</Table.Td>
                <Table.Td>{NOMI_RUOLI[u.ruolo] ?? u.ruolo}</Table.Td>
                <Table.Td>
                  <Badge color={u.attivo ? "green" : "gray"} variant="light">
                    {u.attivo ? "Attivo" : "Disattivato"}
                  </Badge>
                </Table.Td>
                <Table.Td ta="right">
                  {u.id !== io.id && (
                    <Button
                      variant="default"
                      loading={cambiaAttivo.isPending && cambiaAttivo.variables?.id === u.id}
                      onClick={() => cambiaAttivo.mutate({ id: u.id, attivo: !u.attivo })}
                    >
                      {u.attivo ? "Disattiva" : "Riattiva"}
                    </Button>
                  )}
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </Scorre>

      <Modal opened={nuovo !== null} onClose={() => setNuovo(null)} title="Nuovo utente">
        {nuovo && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              crea.mutate({ ...nuovo, email: nuovo.email.trim(), telefono: nuovo.telefono?.trim() || null });
            }}
          >
            <Stack>
              <Group grow>
                <TextInput label="Nome" value={nuovo.nome} onChange={(e) => setNuovo({ ...nuovo, nome: e.currentTarget.value })} />
                <TextInput
                  label="Cognome"
                  value={nuovo.cognome}
                  onChange={(e) => setNuovo({ ...nuovo, cognome: e.currentTarget.value })}
                />
              </Group>
              <TextInput
                label="Email"
                type="email"
                required
                value={nuovo.email}
                onChange={(e) => setNuovo({ ...nuovo, email: e.currentTarget.value })}
              />
              <TextInput
                label="Telefono"
                description="Formato internazionale, es. +393331234567"
                value={nuovo.telefono ?? ""}
                onChange={(e) => setNuovo({ ...nuovo, telefono: e.currentTarget.value })}
              />
              <Select
                label="Ruolo"
                required
                allowDeselect={false}
                data={Object.entries(NOMI_RUOLI).map(([value, label]) => ({ value, label }))}
                value={nuovo.ruolo}
                onChange={(v) => v && setNuovo({ ...nuovo, ruolo: v as Ruolo })}
              />
              <PasswordInput
                label="Password iniziale"
                description="Almeno 8 caratteri"
                required
                minLength={8}
                value={nuovo.password}
                onChange={(e) => setNuovo({ ...nuovo, password: e.currentTarget.value })}
              />
              <Group justify="flex-end">
                <Button variant="default" onClick={() => setNuovo(null)}>
                  Annulla
                </Button>
                <Button type="submit" loading={crea.isPending}>
                  Crea utente
                </Button>
              </Group>
            </Stack>
          </form>
        )}
      </Modal>
    </Pagina>
  );
}
