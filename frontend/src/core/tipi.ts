// Oggetti restituiti da /api/core (vedi backend/app/core/schemas.py).

export type Ruolo = "amministratore" | "ufficio" | "agente" | "cantiere";

export const NOMI_RUOLI: Record<Ruolo, string> = {
  amministratore: "Amministratore",
  ufficio: "Ufficio",
  agente: "Agente",
  cantiere: "Cantiere",
};

export interface Utente {
  id: string;
  email: string;
  nome: string;
  cognome: string;
  ruolo: Ruolo;
  telefono: string | null;
  attivo: boolean;
}

export interface RispostaAccesso {
  access_token: string;
  token_type: string;
  utente: Utente;
}
