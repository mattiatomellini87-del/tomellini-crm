import { AppShell, Burger, Button, Group, Image, NavLink, Text } from "@mantine/core";
import { useDisclosure } from "@mantine/hooks";
import { NavLink as LinkRouter, Navigate, Outlet, useLocation } from "react-router-dom";
import { useAccesso, useUtente } from "./autenticazione";
import { puoAprire, vociPerRuolo } from "./menu";
import { Foglio, useTelefono } from "./Telefono";
import { NOMI_RUOLI } from "./tipi";
import classi from "./Struttura.module.css";

// Voci sempre visibili in basso sul telefono; le altre stanno in "Altro".
const IN_BARRA = ["/preventivi", "/commesse", "/calendario", "/anagrafiche"];
const peso = (p: string) => (IN_BARRA.includes(p) ? IN_BARRA.indexOf(p) : 99);
const TRATTI: Record<string, string> = {
  "/preventivi": "M6 3h9l4 4v14H6zM9 12h7M9 16h7M9 8h3",
  "/commesse": "M3 21h18M5 21V9l7-5 7 5v12M10 21v-6h4v6",
  "/calendario": "M4 6h16v15H4zM4 10h16M8 3v4M16 3v4",
  "/anagrafiche": "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21c0-4 4-6 8-6s8 2 8 6",
  altro: "M5 7h14M5 12h14M5 17h14",
};
const Icona = ({ percorso }: { percorso: string }) => (
  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" strokeLinecap="round" aria-hidden>
    <path d={TRATTI[percorso] ?? TRATTI.altro} />
  </svg>
);

/** Intestazione, menu per ruolo e contenuto della pagina. Sul telefono il menu è una barra in basso. */
export function Struttura() {
  const utente = useUtente();
  const { esci } = useAccesso();
  const [aperto, { toggle, close }] = useDisclosure();
  const { pathname, search } = useLocation();
  const voci = vociPerRuolo(utente.ruolo);
  const telefono = useTelefono();

  // Una pagina fuori dal proprio ruolo riporta alla prima voce del menu.
  if (!puoAprire(utente.ruolo, pathname, search)) return <Navigate to={voci[0].percorso} replace />;

  if (telefono) {
    const attiva = (p: string) => pathname === p || pathname.startsWith(p + "/");
    const ordinate = [...voci].sort((a, b) => peso(a.percorso) - peso(b.percorso));
    const inBarra = ordinate.length <= 5 ? ordinate : ordinate.slice(0, 4);
    const altre = ordinate.slice(inBarra.length);
    return (
      <>
        <main className={classi.contenuto}>
          <Outlet />
        </main>
        <nav className={classi.barra}>
          {inBarra.map((v) => (
            <LinkRouter key={v.percorso} to={v.percorso} className={classi.voce} data-attiva={attiva(v.percorso) || undefined}>
              <Icona percorso={v.percorso} />
              {v.etichetta}
            </LinkRouter>
          ))}
          <button type="button" data-altro className={classi.voce} data-attiva={altre.some((v) => attiva(v.percorso)) || undefined} onClick={toggle}>
            <Icona percorso="altro" />
            Altro
          </button>
        </nav>
        <Foglio aperto={aperto} chiudi={close} titolo={`${utente.nome} ${utente.cognome} · ${NOMI_RUOLI[utente.ruolo]}`}>
          {altre.map((v) => (
            <Button key={v.percorso} component={LinkRouter} to={v.percorso} variant={attiva(v.percorso) ? "light" : "default"} size="md">
              {v.etichetta}
            </Button>
          ))}
          <Button variant="subtle" color="gray" size="md" onClick={() => esci()}>
            Esci
          </Button>
        </Foglio>
      </>
    );
  }

  return (
    <AppShell header={{ height: 38 }} navbar={{ width: 200, breakpoint: "lg", collapsed: { mobile: !aperto, desktop: true } }} padding={6}>
      <AppShell.Header>
        <Group h="100%" px="md" justify="space-between">
          <Group gap="sm">
            <Burger opened={aperto} onClick={toggle} hiddenFrom="lg" size="sm" />
            <Image src="/logo-tomellini.png" alt="Tomellini" h={22} w="auto" />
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
