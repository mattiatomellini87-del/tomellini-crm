import { Button, Group, Text } from "@mantine/core";

/** Avanti e indietro tra le pagine di un elenco, accanto ai filtri. */
export function Pagine({ pagina, altre, onCambia }: { pagina: number; altre: boolean; onCambia: (p: number) => void }) {
  return (
    <Group gap={6}>
      <Button variant="default" disabled={pagina === 0} onClick={() => onCambia(pagina - 1)}>
        ‹ Precedenti
      </Button>
      <Text size="sm">Pagina {pagina + 1}</Text>
      <Button variant="default" disabled={!altre} onClick={() => onCambia(pagina + 1)}>
        Successivi ›
      </Button>
    </Group>
  );
}
