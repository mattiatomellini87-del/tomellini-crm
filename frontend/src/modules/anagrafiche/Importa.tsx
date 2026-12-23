import { useState } from "react";
import { Alert, Anchor, Badge, Button, FileInput, Table, Text, Title } from "@mantine/core";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { avvisaErrore } from "../../core/notifiche";
import { Pagina, Scorre } from "../../core/Pagina";
import { importaExcel, type RisultatoImport } from "./api";

/** Importazione iniziale dei soggetti da Excel (spec 01 §11). Solo Amministratore e Ufficio. */
export function Importa() {
  const qc = useQueryClient();
  const [file, setFile] = useState<File | null>(null);
  const [esito, setEsito] = useState<RisultatoImport | null>(null);
  const importa = useMutation({
    mutationFn: importaExcel,
    onSuccess: (r) => {
      setEsito(r);
      setFile(null);
      qc.invalidateQueries({ queryKey: ["anagrafiche"] });
    },
    onError: avvisaErrore,
  });

  return (
    <Pagina
      titolo={<Title order={2}>Importa da Excel</Title>}
      azioni={
        <>
          <FileInput aria-label="File Excel" placeholder="Scegli il file .xlsx" accept=".xlsx" value={file} onChange={setFile} w={300} />
          <Button disabled={!file} loading={importa.isPending} onClick={() => file && importa.mutate(file)}>
            Importa
          </Button>
        </>
      }
    >
      <Text size="sm">
        Intestazioni della prima riga, nessuna obbligatoria:{" "}
        <i>tipo, ragione sociale, nome, cognome, partita iva, codice fiscale, codice sdi, pec, telefono, cellulare, email, via, cap,
        comune, provincia, nazione, ruoli, note</i>.
      </Text>
      <Text size="sm" c="dimmed">
        I doppioni (stessa partita IVA, codice fiscale, email o telefono) non si importano: compaiono nell'elenco da controllare.
      </Text>

      {esito && (
        <Scorre>
          <Alert color="green" title="Importazione completata">
            Soggetti creati: {esito.creati}. Righe da controllare: {esito.da_controllare.length}.
          </Alert>
          {esito.da_controllare.length > 0 && (
            <Table striped stickyHeader>
              <Table.Thead>
                <Table.Tr>
                  <Table.Th>Riga</Table.Th>
                  <Table.Th>Motivo</Table.Th>
                  <Table.Th>Importata</Table.Th>
                  <Table.Th />
                </Table.Tr>
              </Table.Thead>
              <Table.Tbody>
                {esito.da_controllare.map((r) => (
                  <Table.Tr key={`${r.riga}-${r.motivo}`}>
                    <Table.Td>{r.riga}</Table.Td>
                    <Table.Td>{r.motivo}</Table.Td>
                    <Table.Td>
                      <Badge variant="light" color={r.importata ? "green" : "orange"}>
                        {r.importata ? "sì" : "no"}
                      </Badge>
                    </Table.Td>
                    <Table.Td>
                      {r.soggetto_id && (
                        <Anchor component={Link} to={`/anagrafiche/${r.soggetto_id}`} size="sm">
                          {r.importata ? "apri scheda" : "apri scheda esistente"}
                        </Anchor>
                      )}
                    </Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          )}
        </Scorre>
      )}
    </Pagina>
  );
}
