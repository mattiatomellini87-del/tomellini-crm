import { useState } from "react";
import { Badge, Group, Select, Table, Text, TextInput } from "@mantine/core";
import { useDebouncedValue } from "@mantine/hooks";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { formattaTelefono } from "../../core/formati";
import { conversazioni, type RuoloSoggetto, type StatoValidazione, type TipoSoggetto } from "./api";
import { anteprima, Icona, Iniziali, quando } from "./Conversazioni";
import { RUOLI, TIPI, VALIDAZIONE, opzioni } from "./etichette";
import { Pagine } from "./Pagine";
import type { Vista } from "./Viste";
import classi from "./anagrafiche.module.css";

const PER_PAGINA = 50;

/** Tabella dei contatti con ricerca e filtri (spec 01 §4). Un clic apre la conversazione. */
export function Elenco({ vista }: { vista: Vista }) {
  const naviga = useNavigate();
  const [testo, setTesto] = useState("");
  const [cerca] = useDebouncedValue(testo, 300);
  const [tipo, setTipo] = useState<string | null>(null);
  const [ruolo, setRuolo] = useState<string | null>(null);
  const [validazione, setValidazione] = useState<string | null>(null);
  const [pagina, setPagina] = useState(0);

  const filtri = {
    ...vista.filtri,
    testo: cerca.trim() || undefined,
    tipo: tipo as TipoSoggetto | null,
    ruolo: vista.filtri.ruolo ?? (ruolo as RuoloSoggetto | null),
    stato_validazione: validazione as StatoValidazione | null,
    limite: PER_PAGINA,
    salta: pagina * PER_PAGINA,
  };
  const { data: contatti = [], isFetching, error } = useQuery({
    queryKey: ["anagrafiche", "conversazioni", filtri],
    queryFn: () => conversazioni(filtri),
    placeholderData: keepPreviousData,
  });

  const cambiaFiltro = <T,>(set: (v: T) => void) => (v: T) => {
    set(v);
    setPagina(0);
  };

  return (
    <div className={`${classi.colonna} ${classi.tabella}`}>
      <Group gap={6} p={8}>
        <TextInput
          aria-label="Cerca"
          placeholder="Cerca nome, partita IVA, telefono, email…"
          value={testo}
          onChange={(e) => cambiaFiltro(setTesto)(e.currentTarget.value)}
          style={{ flex: 1, minWidth: 220 }}
        />
        <Select aria-label="Tipo" clearable placeholder="Tipo" data={opzioni(TIPI)} value={tipo} onChange={cambiaFiltro(setTipo)} w={120} />
        {!vista.filtri.ruolo && (
          <Select aria-label="Ruolo" clearable placeholder="Ruolo" data={opzioni(RUOLI)} value={ruolo} onChange={cambiaFiltro(setRuolo)} w={130} />
        )}
        <Select
          aria-label="Validazione"
          clearable
          placeholder="Validazione"
          data={Object.entries(VALIDAZIONE).map(([value, v]) => ({ value, label: v.etichetta }))}
          value={validazione}
          onChange={cambiaFiltro(setValidazione)}
          w={140}
        />
        <Pagine pagina={pagina} altre={contatti.length === PER_PAGINA} onCambia={setPagina} />
      </Group>
      <div className={classi.scorre}>
        <Table highlightOnHover stickyHeader miw={1000}>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Nome</Table.Th>
              <Table.Th>Ruoli</Table.Th>
              <Table.Th>Telefono</Table.Th>
              <Table.Th>Email</Table.Th>
              <Table.Th>Comune</Table.Th>
              <Table.Th>Ultimo contatto</Table.Th>
              <Table.Th />
              <Table.Th>Validazione</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {contatti.map(({ soggetto: s, ultimo, telefono, email, comune }) => {
              const percorso = `/anagrafiche/${s.id}?vista=${vista.chiave}`;
              return (
                <Table.Tr key={s.id} style={{ cursor: "pointer" }} onClick={() => naviga(percorso)}>
                  <Table.Td>
                    <Group gap={8} wrap="nowrap">
                      <Iniziali nome={s.denominazione} size={24} />
                      <Link to={percorso} className={classi.link} onClick={(e) => e.stopPropagation()}>
                        {s.denominazione || "(senza nome)"}
                      </Link>
                    </Group>
                  </Table.Td>
                  <Table.Td>{s.ruoli.map((r) => RUOLI[r]).join(", ")}</Table.Td>
                  <Table.Td style={{ whiteSpace: "nowrap" }}>{formattaTelefono(telefono)}</Table.Td>
                  <Table.Td>{email}</Table.Td>
                  <Table.Td>{comune}</Table.Td>
                  <Table.Td maw={320}>
                    {ultimo && (
                      <Group gap={6} wrap="nowrap">
                        <Icona u={ultimo} />
                        <Text size="xs" truncate>
                          {anteprima(ultimo)}
                        </Text>
                      </Group>
                    )}
                  </Table.Td>
                  <Table.Td c="dimmed">{ultimo && quando(ultimo.data_ora)}</Table.Td>
                  <Table.Td>
                    <Badge variant="light" color={VALIDAZIONE[s.stato_validazione].colore}>
                      {VALIDAZIONE[s.stato_validazione].etichetta}
                    </Badge>
                  </Table.Td>
                </Table.Tr>
              );
            })}
          </Table.Tbody>
        </Table>
        {!contatti.length && !isFetching && (
          <Text c={error ? "red" : "dimmed"} p={8}>
            {error ? error.message : "Nessun soggetto trovato."}
          </Text>
        )}
      </div>
    </div>
  );
}
