import { Center, Loader } from "@mantine/core";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useAccesso } from "./core/autenticazione";
import { Struttura } from "./core/Struttura";
import { BozzaRisposta } from "./modules/agenti_ia/BozzaRisposta";
import { PrimaRisposta, StatoRichiesta } from "./modules/agenti_ia/PrimaRisposta";
import { RispostePronte, usaRispostePronte } from "./modules/agenti_ia/RispostePronte";
import { SchedaProposta } from "./modules/agenti_ia/SchedaProposta";
import { Anagrafiche } from "./modules/anagrafiche/Conversazioni";
import { Importa as ImportaAnagrafiche } from "./modules/anagrafiche/Importa";
import { Accesso } from "./modules/core/Accesso";
import { Articoli, NuovoArticoloPagina, SchedaArticolo } from "./modules/configuratore/Articoli";
import { Catalogo } from "./modules/configuratore/Catalogo";
import { Configura, Configurazioni } from "./modules/configuratore/Configura";
import { SchedeTecniche } from "./modules/configuratore/SchedeTecniche";
import { Elenco as ElencoPreventivi } from "./modules/preventivi/Elenco";
import { MessaggiPronti, usaMessaggiPronti } from "./modules/preventivi/MessaggiPronti";
import { Scheda as SchedaPreventivo } from "./modules/preventivi/Scheda";
import { TestiModello } from "./modules/preventivi/TestiModello";
import { Calendario } from "./modules/core/Calendario";
import { UscitaDaCalendario, UscitaInCalendario, VistaSquadre, spostaUscitaDaCalendario } from "./modules/cantieri/InseritiCalendario";
import { CollegaWhatsApp } from "./modules/integrazioni/CollegaWhatsApp";
import { StatoRisposte } from "./modules/integrazioni/StatoRisposte";
import { Utenti } from "./modules/core/Utenti";
import { Cantieri } from "./modules/cantieri/Cantieri";

// Parti di altri moduli nella casella di risposta di Anagrafiche: un modulo non importa da un altro (spec 09 §4.7).
const insertiRisposta = { Bozza: BozzaRisposta, Stato: StatoRisposte, Richiesta: StatoRichiesta, Scheda: SchedaProposta };

// Messaggi preparati dal CRM, da inviare a mano: stanno in Anagrafiche (Mattia, 31/12/2026).
const daInviare = {
  Elenco: () => (
    <>
      <RispostePronte />
      <MessaggiPronti />
    </>
  ),
  Numero: () => {
    const risposte = usaRispostePronte().data;
    const messaggi = usaMessaggiPronti().data;
    return messaggi ? messaggi.length + (risposte?.length ?? 0) : null;
  },
};

// Collega le pagine dei moduli al menu. Le schermate dei moduli si aggiungono qui,
// una per volta, seguendo la specifica approvata di ogni modulo.
export function App() {
  const { utente, caricamento } = useAccesso();

  if (caricamento)
    return (
      <Center mih="100vh">
        <Loader />
      </Center>
    );
  if (!utente) return <Accesso />;

  // La vista "Squadre" è per ufficio e amministratore (squadre e uscite sono loro); il tecnico vede solo le sue uscite.
  const insertiCalendario = {
    Azioni: UscitaDaCalendario,
    perModulo: { cantieri: UscitaInCalendario },
    spostaPerModulo: { cantieri: spostaUscitaDaCalendario },
    Viste: utente.ruolo !== "amministratore" && utente.ruolo !== "ufficio" ? [] : [{ valore: "squadre", etichetta: "Squadre", Componente: VistaSquadre }],
  };

  return (
    <Routes>
      <Route path="/" element={<Navigate to={utente.ruolo === "cantiere" ? "/commesse" : "/calendario"} replace />} />
      <Route path="/da-inviare" element={<Navigate to="/anagrafiche/da-inviare" replace />} />
      <Route path="/cantieri/*" element={<DaCantieriACommesse />} />
      <Route element={<Struttura />}>
        <Route path="/calendario" element={<Calendario inserti={insertiCalendario} />} />
        <Route path="/utenti" element={<Utenti />} />
        <Route path="/whatsapp" element={<CollegaWhatsApp />} />
        <Route path="/anagrafiche/da-abbinare" element={<Anagrafiche vista="da-abbinare" inserti={insertiRisposta} daInviare={daInviare} />} />
        <Route path="/anagrafiche/da-inviare" element={<Anagrafiche vista="da-inviare" inserti={insertiRisposta} daInviare={daInviare} />} />
        <Route path="/anagrafiche/importa" element={<ImportaAnagrafiche />} />
        <Route path="/anagrafiche/:id?" element={<Anagrafiche inserti={insertiRisposta} daInviare={daInviare} />} />
        <Route path="/configuratore" element={<Configurazioni />} />
        <Route path="/configuratore/nuova" element={<Configura key="nuova" />} />
        <Route path="/configuratore/configurazioni/:id" element={<Configura />} />
        <Route path="/configuratore/catalogo" element={<Catalogo />} />
        <Route path="/configuratore/schede-tecniche" element={<SchedeTecniche />} />
        <Route path="/configuratore/articoli" element={<Articoli />} />
        <Route path="/configuratore/articoli/nuovo" element={<NuovoArticoloPagina />} />
        <Route path="/configuratore/articoli/:id" element={<SchedaArticolo />} />
        <Route path="/preventivi" element={<ElencoPreventivi />} />
        <Route path="/preventivi/testi-modello" element={<TestiModello />} />
        <Route path="/preventivi/:id" element={<SchedaPreventivo />} />
        <Route path="/commesse/*" element={<Cantieri />} />
        <Route path="/proposte-ia/*" element={<PrimaRisposta />} />
        <Route path="*" element={<Navigate to="/calendario" replace />} />
      </Route>
    </Routes>
  );
}

/** I vecchi link /cantieri/... (per esempio dalla scheda del cliente) portano a /commesse/... */
function DaCantieriACommesse() {
  const { pathname, search } = useLocation();
  return <Navigate to={pathname.replace(/^\/cantieri/, "/commesse") + search} replace />;
}
