import { useState, type ReactNode } from "react";
import { ActionIcon, Group } from "@mantine/core";
import { useLocation, useNavigate } from "react-router-dom";
import { useUtente } from "./autenticazione";
import { configuraDaPreventivo, vociPerRuolo } from "./menu";
import { Foglio, useTelefono } from "./Telefono";
import classi from "./Pagina.module.css";

/** Riquadro che occupa lo spazio rimasto e scorre da solo: pulsanti e filtri restano fermi. */
export function Scorre({ children }: { children: ReactNode }) {
  return <div className={classi.scorre}>{children}</div>;
}

/** Tasto Indietro accanto al titolo (specifica 09, decisione 10): torna alla schermata precedente; se la pagina è stata aperta
 *  direttamente va alla pagina principale della sezione. Nelle pagine principali del menu non compare. */
function Indietro() {
  const { ruolo } = useUtente();
  const { pathname, search, key } = useLocation();
  const naviga = useNavigate();
  const sezione = configuraDaPreventivo(ruolo, pathname, search)
    ? "/preventivi"
    : vociPerRuolo(ruolo).find((v) => pathname.startsWith(v.percorso + "/"))?.percorso;
  if (!sezione) return null;
  return (
    <ActionIcon
      variant="default"
      size={26}
      aria-label="Indietro"
      title="Indietro"
      onClick={() => (key !== "default" ? naviga(-1) : naviga(sezione))}
    >
      ←
    </ActionIcon>
  );
}

/** Pagina a tutto schermo: barra con titolo e pulsanti sempre visibile in alto, sotto il contenuto che riempie lo
 *  spazio rimasto. Scorrono solo i riquadri che lo prevedono (vedi `Scorre`). Sotto i 1200 px di larghezza la pagina scorre normalmente.
 *  Sul telefono (sotto i 768 px) il titolo resta fisso in alto. Una pagina che passa `principale` (anche null) tiene lì quel
 *  pulsante e apre gli altri con ⋯; senza `principale` i pulsanti restano sotto il titolo. */
export function Pagina({ titolo, azioni, principale, children }: { titolo: ReactNode; azioni?: ReactNode; principale?: ReactNode; children: ReactNode }) {
  const telefono = useTelefono();
  const [foglio, setFoglio] = useState(false);
  if (telefono) {
    const raccolti = principale !== undefined && !!azioni;
    return (
      <div className={classi.pagina}>
        <div className={classi.barraTelefono}>
          <Indietro />
          <div className={classi.titoloTelefono}>{titolo}</div>
          {principale}
          {raccolti && (
            <ActionIcon variant="default" size={42} aria-label="Altre azioni" fz={20} onClick={() => setFoglio(true)}>
              ⋯
            </ActionIcon>
          )}
        </div>
        {!raccolti && azioni && <Group gap={6}>{azioni}</Group>}
        <div className={classi.corpo}>{children}</div>
        {raccolti && (
          <Foglio aperto={foglio} chiudi={() => setFoglio(false)}>
            {azioni}
          </Foglio>
        )}
      </div>
    );
  }
  return (
    <div className={classi.pagina}>
      <div className={classi.barra}>
        <Group gap={8} style={{ flex: 1, minWidth: 0 }}>
          <Indietro />
          {titolo}
        </Group>
        <Group gap={6}>{azioni}</Group>
      </div>
      <div className={classi.corpo}>{children}</div>
    </div>
  );
}
