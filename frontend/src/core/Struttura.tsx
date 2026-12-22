import { AppShell, Burger, Button, Group, Image, NavLink, Text } from "@mantine/core";
import { useDisclosure } from "@mantine/hooks";
import { NavLink as LinkRouter, Navigate, Outlet, useLocation, useNavigate } from "react-router-dom";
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
  const naviga = useNavigate();
  const { key } = useLocation();

  // Tasto Indietro (specifica 09, decisione 7): torna alla schermata precedente;
  // se la pagina è stata aperta direttamente va alla pagina principale della sezione.
  const conStorico = key !== "default";
  const sezione = voci.find((v) => pathname.startsWith(v.percorso + "/"));
  const indietro = () => {
    if (conStorico) naviga(-1);
    else if (sezione) naviga(sezione.percorso);
  };

  // Una pagina fuori dal proprio ruolo riporta alla prima voce del menu.
  if (!puoAprire(utente.ruolo, pathname)) return <Navigate to={voci[0].percorso} replace />;

  return (
    <AppShell header={{ height: 38 }} navbar={{ width: 200, breakpoint: "lg", collapsed: { mobile: !aperto, desktop: true } }} padding={6}>
      <AppShell.Header>
        <Group h="100%" px="md" justify="space-between">
          <Group gap="sm">
            <Burger opened={aperto} onClick={toggle} hiddenFrom="lg" size="sm" />
            <Image src="/logo-tomellini.png" alt="Tomellini" h={22} w="auto" />
            <Button variant="subtle" color="gray" size="compact-xs" onClick={indietro} disabled={!conStorico && !sezione}>
              ← Indietro
            </Button>
            <Group gap={2} visibleFrom="lg">
              {voci.map((v) => {
                const attiva = pathname === v.percorso || pathname.startsWith(v.percorso + "/");
                return (
                  <Button
                    key={v.percorso}
                    component={LinkRouter}
                    to={v.percorso}
                    size="compact-sm"
                    fw={attiva ? 700 : 500}
                    variant={attiva ? "light" : "subtle"}
                    color={attiva ? undefined : "dark"}
                  >
                    {v.etichetta}
                  </Button>
                );
              })}
            </Group>
          </Group>
          <Group gap="md">
            <Text size="xs" visibleFrom="xs" title={NOMI_RUOLI[utente.ruolo]}>
              {utente.nome} {utente.cognome}
            </Text>
            <Button variant="default" size="compact-xs" onClick={() => esci()}>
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
