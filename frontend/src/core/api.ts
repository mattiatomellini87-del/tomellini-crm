// Collegamento alle API del backend, con il token di accesso.

const CHIAVE_TOKEN = "tomellini.token";

export function leggiToken(): string | null {
  return localStorage.getItem(CHIAVE_TOKEN);
}

export function salvaToken(token: string | null): void {
  if (token) localStorage.setItem(CHIAVE_TOKEN, token);
  else localStorage.removeItem(CHIAVE_TOKEN);
}

/** Errore restituito dal backend: il messaggio è già in italiano. */
export class ErroreApi extends Error {
  constructor(
    public stato: number,
    messaggio: string,
  ) {
    super(messaggio);
  }
}

// Chi gestisce l'accesso si iscrive qui per sapere quando il token non vale più.
let quandoNonAutorizzato: () => void = () => {};
export function suNonAutorizzato(f: () => void): void {
  quandoNonAutorizzato = f;
}

function messaggioDa(corpo: unknown, stato: number): string {
  const dettaglio = (corpo as { detail?: unknown } | null)?.detail;
  if (typeof dettaglio === "string") return dettaglio;
  if (Array.isArray(dettaglio)) {
    // Errori di validazione di FastAPI: si mostra il primo.
    const primo = dettaglio[0] as { msg?: string; loc?: unknown[] } | undefined;
    if (primo?.msg) return `Dato non valido (${(primo.loc ?? []).slice(1).join(".")}): ${primo.msg}`;
  }
  if (stato >= 500) return "Errore del server, riprova tra poco";
  return `Richiesta non riuscita (codice ${stato})`;
}

export async function chiamaApi<T>(
  percorso: string,
  opzioni: { metodo?: string; corpo?: unknown; parametri?: Record<string, string> } = {},
): Promise<T> {
  const url = opzioni.parametri ? `${percorso}?${new URLSearchParams(opzioni.parametri)}` : percorso;
  const intestazioni: Record<string, string> = {};
  const token = leggiToken();
  if (token) intestazioni.Authorization = `Bearer ${token}`;
  if (opzioni.corpo !== undefined) intestazioni["Content-Type"] = "application/json";

  let risposta: Response;
  try {
    risposta = await fetch(url, {
      method: opzioni.metodo ?? (opzioni.corpo !== undefined ? "POST" : "GET"),
      headers: intestazioni,
      body: opzioni.corpo !== undefined ? JSON.stringify(opzioni.corpo) : undefined,
    });
  } catch {
    throw new ErroreApi(0, "Impossibile raggiungere il server: controlla la connessione");
  }

  if (risposta.status === 204) return undefined as T;
  const testo = await risposta.text();
  const corpo = testo ? (JSON.parse(testo) as unknown) : null;
  if (!risposta.ok) {
    if (risposta.status === 401 && token) quandoNonAutorizzato();
    throw new ErroreApi(risposta.status, messaggioDa(corpo, risposta.status));
  }
  return corpo as T;
}
