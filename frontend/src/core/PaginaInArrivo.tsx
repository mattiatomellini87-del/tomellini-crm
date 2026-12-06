import { Alert, Title } from "@mantine/core";

/** Segnaposto per le schermate di un modulo non ancora fatte. */
export function PaginaInArrivo({ titolo }: { titolo: string }) {
  return (
    <>
      <Title order={2} mb="md">
        {titolo}
      </Title>
      <Alert color="gray" title="In preparazione">
        Le schermate di questa sezione arriveranno nei prossimi aggiornamenti.
      </Alert>
    </>
  );
}
