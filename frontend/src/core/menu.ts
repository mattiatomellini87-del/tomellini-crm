import type { Ruolo } from "./tipi";

export interface VoceMenu {
  etichetta: string;
  percorso: string;
  ruoli: Ruolo[];
}

const TUTTI: Ruolo[] = ["amministratore", "ufficio", "agente", "cantiere"];

// Menu per ruolo (specifica 09, §4.2). È solo una comodità: i permessi li controlla il backend.
// Il modulo 02 Agenti commerciali è in pausa e non compare.
export const MENU: VoceMenu[] = [
  { etichetta: "Calendario", percorso: "/calendario", ruoli: TUTTI },
  { etichetta: "Anagrafiche", percorso: "/anagrafiche", ruoli: TUTTI },
  { etichetta: "Configuratore", percorso: "/configuratore", ruoli: ["amministratore"] },
  { etichetta: "Preventivi", percorso: "/preventivi", ruoli: ["amministratore", "ufficio", "agente"] },
  { etichetta: "Da inviare", percorso: "/da-inviare", ruoli: ["amministratore", "ufficio", "agente"] },
  // Commesse e Cantieri in una sola voce (Mattia, 28/12/2026). Il tecnico ci trova le sue ore e i lavori.
  { etichetta: "Commesse", percorso: "/commesse", ruoli: ["amministratore", "ufficio", "agente"] },
  { etichetta: "Le mie ore", percorso: "/commesse", ruoli: ["cantiere"] },
  { etichetta: "Proposte IA", percorso: "/proposte-ia", ruoli: ["amministratore", "ufficio"] },
  { etichetta: "Utenti", percorso: "/utenti", ruoli: ["amministratore"] },
  { etichetta: "WhatsApp", percorso: "/whatsapp", ruoli: ["amministratore"] },
];

export const vociPerRuolo = (ruolo: Ruolo) => MENU.filter((v) => v.ruoli.includes(ruolo));

/** L'Ufficio configura un prodotto solo da un preventivo: l'indirizzo porta il ritorno al preventivo (spec 03, Allegato AE). */
export const configuraDaPreventivo = (ruolo: Ruolo, percorso: string, parametri: string) =>
  ruolo === "ufficio" &&
  (percorso === "/configuratore/nuova" || percorso.startsWith("/configuratore/configurazioni/")) &&
  !!new URLSearchParams(parametri).get("ritorno")?.startsWith("/preventivi/");

export const puoAprire = (ruolo: Ruolo, percorso: string, parametri: string) =>
  vociPerRuolo(ruolo).some((v) => percorso === v.percorso || percorso.startsWith(v.percorso + "/")) ||
  configuraDaPreventivo(ruolo, percorso, parametri);
