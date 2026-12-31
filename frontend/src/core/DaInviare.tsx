import type { ReactNode } from "react";
import { Stack, Title } from "@mantine/core";
import { Pagina, Scorre } from "./Pagina";

/** Messaggi preparati dal CRM, da inviare a mano: ogni modulo aggiunge i suoi in App.tsx (spec 09 §4.7). */
export function DaInviare({ children }: { children: ReactNode }) {
  return (
    <Pagina titolo={<Title order={3}>Da inviare</Title>}>
      <Scorre>
        <Stack gap="md" p={4} maw={900}>
          {children}
        </Stack>
      </Scorre>
    </Pagina>
  );
}
