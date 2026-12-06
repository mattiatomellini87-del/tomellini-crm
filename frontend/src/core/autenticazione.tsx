import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { chiamaApi, leggiToken, salvaToken, suNonAutorizzato } from "./api";
import type { RispostaAccesso, Utente } from "./tipi";

interface StatoAccesso {
  utente: Utente | null;
  caricamento: boolean;
  /** Messaggio da mostrare nella pagina di accesso (es. sessione scaduta). */
  avviso: string | null;
  accedi: (email: string, password: string) => Promise<void>;
  esci: (avviso?: string) => void;
}

const Contesto = createContext<StatoAccesso | null>(null);

export function ProviderAccesso({ children }: { children: ReactNode }) {
  const [utente, setUtente] = useState<Utente | null>(null);
  const [caricamento, setCaricamento] = useState(() => leggiToken() !== null);
  const [avviso, setAvviso] = useState<string | null>(null);
  const queryClient = useQueryClient();

  const esci = useCallback(
    (messaggio?: string) => {
      salvaToken(null);
      setUtente(null);
      setAvviso(messaggio ?? null);
      queryClient.clear();
    },
    [queryClient],
  );

  useEffect(() => {
    suNonAutorizzato(() => esci("La sessione è scaduta: accedi di nuovo."));
  }, [esci]);

  // All'apertura, se c'è già un token, si legge l'utente.
  useEffect(() => {
    if (!leggiToken()) return;
    chiamaApi<Utente>("/api/core/me")
      .then(setUtente)
      .catch(() => salvaToken(null))
      .finally(() => setCaricamento(false));
  }, []);

  const accedi = useCallback(async (email: string, password: string) => {
    const risposta = await chiamaApi<RispostaAccesso>("/api/core/login", { corpo: { email, password } });
    salvaToken(risposta.access_token);
    setAvviso(null);
    setUtente(risposta.utente);
  }, []);

  return (
    <Contesto.Provider value={{ utente, caricamento, avviso, accedi, esci }}>{children}</Contesto.Provider>
  );
}

export function useAccesso(): StatoAccesso {
  const c = useContext(Contesto);
  if (!c) throw new Error("useAccesso va usato dentro ProviderAccesso");
  return c;
}

/** Utente collegato: da usare solo nelle pagine dietro l'accesso. */
export function useUtente(): Utente {
  const { utente } = useAccesso();
  if (!utente) throw new Error("Nessun utente collegato");
  return utente;
}
