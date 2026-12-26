import { Route, Routes } from "react-router-dom";
import { useUtente } from "../../core/autenticazione";
import { DaFare } from "./DaFare";
import { Elenco } from "./Elenco";
import { FotoDaCollegare } from "./FotoDaCollegare";
import { FotoVideo } from "./FotoVideo";
import { Lavoro } from "./Lavoro";
import { MieOre } from "./MieOre";
import { Pianificazione } from "./Pianificazione";
import { Presenze } from "./Presenze";
import { RiepilogoOre } from "./RiepilogoOre";
import { Scheda } from "./Scheda";
import { Scontrini } from "./Scontrini";
import { Squadre } from "./Squadre";

/** Pagine di Cantieri: l'ufficio gestisce, il tecnico (ruolo Cantiere) vede le sue ore e il lavoro da fare. */
export function Cantieri() {
  const { ruolo } = useUtente();
  if (ruolo === "cantiere")
    return (
      <Routes>
        <Route path=":id/lavoro" element={<Lavoro />} />
        <Route path="*" element={<MieOre />} />
      </Routes>
    );
  return (
    <Routes>
      <Route index element={<Elenco />} />
      <Route path="pianificazione" element={<Pianificazione />} />
      <Route path="squadre" element={<Squadre />} />
      <Route path="presenze" element={<Presenze />} />
      <Route path="riepilogo-ore" element={<RiepilogoOre />} />
      <Route path="scontrini" element={<Scontrini />} />
      <Route path="da-fare" element={<DaFare />} />
      <Route path="le-mie-ore" element={<MieOre />} />
      <Route path="foto" element={<FotoVideo />} />
      <Route path="foto-da-collegare" element={<FotoDaCollegare />} />
      <Route path=":id/lavoro" element={<Lavoro />} />
      <Route path=":id" element={<Scheda />} />
    </Routes>
  );
}
