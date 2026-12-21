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
  { etichetta: "Configuratore", percorso: "/configuratore", ruoli: ["amministratore", "ufficio"] },
  { etichetta: "Preventivi", percorso: "/preventivi", ruoli: ["amministratore", "ufficio", "agente"] },
  { etichetta: "Commesse", percorso: "/commesse", ruoli: ["amministratore", "ufficio", "agente"] },
  { etichetta: "Cantieri", percorso: "/cantieri", ruoli: ["amministratore", "ufficio", "cantiere"] },
  { etichetta: "Proposte IA", percorso: "/proposte-ia", ruoli: ["amministratore", "ufficio"] },
  { etichetta: "Utenti", percorso: "/utenti", ruoli: ["amministratore"] },
  { etichetta: "WhatsApp", percorso: "/whatsapp", ruoli: ["amministratore"] },
  { etichetta: "Interni", percorso: "/interni", ruoli: ["amministratore"] },
];

export const vociPerRuolo = (ruolo: Ruolo) => MENU.filter((v) => v.ruoli.includes(ruolo));

export const puoAprire = (ruolo: Ruolo, percorso: string) =>
  vociPerRuolo(ruolo).some((v) => percorso === v.percorso || percorso.startsWith(v.percorso + "/"));
