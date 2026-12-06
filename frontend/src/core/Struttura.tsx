import { AppShell, Burger, Button, Group, Image, NavLink, Stack, Text } from "@mantine/core";
import { useDisclosure } from "@mantine/hooks";
import { NavLink as LinkRouter, Navigate, Outlet, useLocation } from "react-router-dom";
import { useAccesso, useUtente } from "./autenticazione";
import { puoAprire, vociPerRuolo } from "./menu";
import { NOMI_RUOLI } from "./tipi";

/** Intestazione, menu laterale per ruolo e contenuto della pagina. */
export function Struttura() {
  const utente = useUtente();
  const { esci } = useAccesso();
  const [aperto, { toggle, close }] = useDisclosure();
  const { pathname } = useLocation();
  const voci = vociPerRuolo(utente.ruolo);

  // Una pagina fuori dal proprio ruolo riporta alla prima voce del menu.
  if (!puoAprire(utente.ruolo, pathname)) return <Navigate to={voci[0].percorso} replace />;

  return (
    <AppShell
      header={{ height: 60 }}
      navbar={{ width: 230, breakpoint: "sm", collapsed: { mobile: !aperto } }}
      padding="md"
    >
      <AppShell.Header>
        <Group h="100%" px="md" justify="space-between">
          <Group gap="sm">
            <Burger opened={aperto} onClick={toggle} hiddenFrom="sm" size="sm" />
            <Image src="/logo-tomellini.png" alt="Tomellini" h={32} w="auto" />
          </Group>
          <Group gap="md">
            <Stack gap={0} align="flex-end" visibleFrom="xs">
              <Text size="sm" fw={600}>
                {utente.nome} {utente.cognome}
              </Text>
              <Text size="xs" c="dimmed">
                {NOMI_RUOLI[utente.ruolo]}
              </Text>
            </Stack>
            <Button variant="default" size="xs" onClick={() => esci()}>
              Esci
            </Button>
          </Group>
        </Group>
      </AppShell.Header>

      <AppShell.Navbar p="xs">
        {voci.map((v) => (
          <NavLink
            key={v.percorso}
            component={LinkRouter}
            to={v.percorso}
            label={v.etichetta}
            active={pathname === v.percorso || pathname.startsWith(v.percorso + "/")}
            onClick={close}
          />
        ))}
      </AppShell.Navbar>

      <AppShell.Main>
        <Outlet />
      </AppShell.Main>
    </AppShell>
  );
}
