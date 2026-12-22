import type { ReactNode } from "react";
import { Group } from "@mantine/core";
import classi from "./Pagina.module.css";

/** Riquadro che occupa lo spazio rimasto e scorre da solo: pulsanti e filtri restano fermi. */
export function Scorre({ children }: { children: ReactNode }) {
  return <div className={classi.scorre}>{children}</div>;
}

/** Pagina a tutto schermo: barra con titolo e pulsanti sempre visibile in alto, sotto il contenuto che riempie lo
 *  spazio rimasto. Scorrono solo i riquadri che lo prevedono (vedi `Scorre`). Sotto i 1200 px di larghezza la pagina scorre normalmente. */
export function Pagina({ titolo, azioni, children }: { titolo: ReactNode; azioni?: ReactNode; children: ReactNode }) {
  return (
    <div className={classi.pagina}>
      <div className={classi.barra}>
        <Group gap={8} style={{ flex: 1, minWidth: 0 }}>
          {titolo}
        </Group>
        <Group gap={6}>{azioni}</Group>
      </div>
      <div className={classi.corpo}>{children}</div>
    </div>
  );
}
