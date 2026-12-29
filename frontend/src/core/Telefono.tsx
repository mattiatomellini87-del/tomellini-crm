import type { ReactNode } from "react";
import { Drawer, Group, Stack, Text, UnstyledButton } from "@mantine/core";
import { useMediaQuery } from "@mantine/hooks";
import classi from "./Telefono.module.css";

/** Vero sotto i 768 px: le pagine mostrano schede da toccare al posto delle tabelle. */
export const useTelefono = () => useMediaQuery("(max-width: 767px)", undefined, { getInitialValueInEffect: false }) ?? false;

/** Una riga di elenco come scheda: titolo e importo sopra, dettagli e stati sotto. */
export function SchedaElenco({
  titolo,
  destra,
  sotto,
  etichette,
  azioni,
  colore,
  onClick,
}: {
  titolo: ReactNode;
  destra?: ReactNode;
  sotto?: ReactNode;
  etichette?: ReactNode;
  azioni?: ReactNode;
  colore?: string;
  onClick?: () => void;
}) {
  const bordo = colore ? { borderLeft: `4px solid var(--mantine-color-${colore}-6)` } : undefined;
  return (
    <div className={classi.scheda} style={bordo}>
      <UnstyledButton component={onClick ? "button" : "div"} onClick={onClick} className={classi.tocca}>
        <Group justify="space-between" wrap="nowrap" align="flex-start" gap={8}>
          <Text fz={15} fw={700} style={{ minWidth: 0 }}>
            {titolo}
          </Text>
          <Text component="div" fz={15} fw={700} style={{ whiteSpace: "nowrap" }}>
            {destra}
          </Text>
        </Group>
        {sotto && (
          <Text component="div" fz={13} c="gray.7">
            {sotto}
          </Text>
        )}
        {etichette && (
          <Group gap={6} mt={6}>
            {etichette}
          </Group>
        )}
      </UnstyledButton>
      {azioni && <div className={classi.azioni}>{azioni}</div>}
    </div>
  );
}

/** Foglio che sale dal basso, con pulsanti larghi quanto lo schermo. */
export function Foglio({ aperto, chiudi, titolo, children }: { aperto: boolean; chiudi: () => void; titolo?: ReactNode; children: ReactNode }) {
  return (
    <Drawer opened={aperto} onClose={chiudi} title={titolo} position="bottom" size="auto" keepMounted classNames={{ content: classi.foglio, inner: classi.interno }}>
      <Stack
        gap={8}
        className={classi.elencoAzioni}
        onClick={(e) => {
          const b = (e.target as HTMLElement).closest("button, a");
          if (b && !b.getAttribute("aria-haspopup")) chiudi();
        }}
      >
        {children}
      </Stack>
    </Drawer>
  );
}
