import { useState } from "react";
import { Badge, Button, Group, Modal, Select, Table, Text, TextInput, Title } from "@mantine/core";
import { useDebouncedValue } from "@mantine/hooks";
import { keepPreviousData, useMutation, useQuery } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { useUtente } from "../../core/autenticazione";
import { ElencoCantiere } from "./Cantiere";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import {
  cercaSoggetti,
  creaSoggetto,
  puoImportare,
  puoModificare,
  type RuoloSoggetto,
  type StatoSoggetto,
  type StatoValidazione,
  type TipoSoggetto,
  vedeSoloSchedaRidotta,
} from "./api";
import { RUOLI, TIPI, VALIDAZIONE, opzioni } from "./etichette";
import { FormSoggetto, SOGGETTO_VUOTO } from "./FormSoggetto";

const PER_PAGINA = 50;

/** Elenco dei soggetti con ricerca e filtri (spec 01). */
export function Elenco() {
  const utente = useUtente();
  return vedeSoloSchedaRidotta(utente.ruolo) ? <ElencoCantiere /> : <ElencoCompleto />;
}

function ElencoCompleto() {
  const utente = useUtente();
  const naviga = useNavigate();
  const [testo, setTesto] = useState("");
  const [cerca] = useDebouncedValue(testo, 300);
  const [tipo, setTipo] = useState<string | null>(null);
  const [ruolo, setRuolo] = useState<string | null>(null);
  const [stato, setStato] = useState<string | null>("attivo");
  const [validazione, setValidazione] = useState<string | null>(null);
  const [pagina, setPagina] = useState(0);
  const [nuovo, setNuovo] = useState(false);

  const filtri = {
    testo: cerca.trim() || undefined,
    tipo: tipo as TipoSoggetto | null,
    ruolo: ruolo as RuoloSoggetto | null,
    stato: (stato ?? "attivo") as StatoSoggetto,
    stato_validazione: validazione as StatoValidazione | null,
    limite: PER_PAGINA,
    salta: pagina * PER_PAGINA,
  };
  const { data: soggetti = [], isFetching } = useQuery({
    queryKey: ["anagrafiche", "soggetti", filtri],
    queryFn: () => cercaSoggetti(filtri),
    placeholderData: keepPreviousData,
  });

  const crea = useMutation({
    mutationFn: creaSoggetto,
    onSuccess: (s) => {
      avvisaOk("Soggetto creato");
      naviga(`/anagrafiche/${s.id}`);
    },
    onError: avvisaErrore,
  });

  const cambiaFiltro = <T,>(set: (v: T) => void) => (v: T) => {
    set(v);
    setPagina(0);
  };

  return (
    <>
      <Group justify="space-between" mb="md">
        <Title order={2}>Anagrafiche</Title>
        <Group gap="xs">
          <Button variant="default" component={Link} to="/anagrafiche/da-abbinare">
            Da abbinare
          </Button>
          {puoImportare(utente.ruolo) && (
            <Button variant="default" component={Link} to="/anagrafiche/importa">
              Importa da Excel
            </Button>
          )}
          {puoModificare(utente.ruolo) && <Button onClick={() => setNuovo(true)}>Nuovo soggetto</Button>}
        </Group>
      </Group>

      <Group mb="md" align="flex-end">
        <TextInput
          label="Cerca"
          placeholder="Nome, ragione sociale, partita IVA, telefono, email…"
          value={testo}
          onChange={(e) => cambiaFiltro(setTesto)(e.currentTarget.value)}
          style={{ flex: 1 }}
        />
        <Select label="Tipo" clearable placeholder="Tutti" data={opzioni(TIPI)} value={tipo} onChange={cambiaFiltro(setTipo)} w={140} />
        <Select label="Ruolo" clearable placeholder="Tutti" data={opzioni(RUOLI)} value={ruolo} onChange={cambiaFiltro(setRuolo)} w={150} />
        <Select
          label="Stato"
          allowDeselect={false}
          data={[
            { value: "attivo", label: "Attivi" },
            { value: "archiviato", label: "Archiviati" },
          ]}
          value={stato}
          onChange={cambiaFiltro(setStato)}
          w={140}
        />
        <Select
          label="Validazione"
          clearable
          placeholder="Tutte"
          data={Object.entries(VALIDAZIONE).map(([value, v]) => ({ value, label: v.etichetta }))}
          value={validazione}
          onChange={cambiaFiltro(setValidazione)}
          w={160}
        />
      </Group>

      <Table striped highlightOnHover>
        <Table.Thead>
          <Table.Tr>
            <Table.Th>Nome</Table.Th>
            <Table.Th>Tipo</Table.Th>
            <Table.Th>Ruoli</Table.Th>
            <Table.Th>P. IVA / C. F.</Table.Th>
            <Table.Th>Validazione</Table.Th>
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {soggetti.map((s) => (
            <Table.Tr key={s.id} style={{ cursor: "pointer" }} onClick={() => naviga(`/anagrafiche/${s.id}`)}>
              <Table.Td fw={500}>{s.denominazione || <Text c="dimmed">(senza nome)</Text>}</Table.Td>
              <Table.Td>{TIPI[s.tipo]}</Table.Td>
              <Table.Td>{s.ruoli.map((r) => RUOLI[r]).join(", ")}</Table.Td>
              <Table.Td>{s.partita_iva || s.codice_fiscale}</Table.Td>
              <Table.Td>
                <Badge variant="light" color={VALIDAZIONE[s.stato_validazione].colore}>
                  {VALIDAZIONE[s.stato_validazione].etichetta}
                </Badge>
              </Table.Td>
            </Table.Tr>
          ))}
          {!soggetti.length && !isFetching && (
            <Table.Tr>
              <Table.Td colSpan={5}>
                <Text c="dimmed">Nessun soggetto trovato.</Text>
              </Table.Td>
            </Table.Tr>
          )}
        </Table.Tbody>
      </Table>

      <Group justify="center" mt="md">
        <Button variant="default" size="xs" disabled={pagina === 0} onClick={() => setPagina(pagina - 1)}>
          ‹ Precedenti
        </Button>
        <Text size="sm">Pagina {pagina + 1}</Text>
        <Button variant="default" size="xs" disabled={soggetti.length < PER_PAGINA} onClick={() => setPagina(pagina + 1)}>
          Successivi ›
        </Button>
      </Group>

      <Modal opened={nuovo} onClose={() => setNuovo(false)} title="Nuovo soggetto" size="lg">
        <FormSoggetto
          iniziale={SOGGETTO_VUOTO}
          inSalvataggio={crea.isPending}
          etichettaSalva="Crea"
          onSalva={(d) => crea.mutate(d)}
          onAnnulla={() => setNuovo(false)}
        />
      </Modal>
    </>
  );
}
