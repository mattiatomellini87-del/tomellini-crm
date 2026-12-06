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

/** Parametri di ricerca: i valori vuoti (undefined, null, "") non si mandano. */
export type Parametri = Record<string, string | number | boolean | null | undefined>;

function conParametri(percorso: string, parametri?: Parametri): string {
  if (!parametri) return percorso;
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(parametri)) if (v !== undefined && v !== null && v !== "") p.set(k, String(v));
  const q = p.toString();
  return q ? `${percorso}?${q}` : percorso;
}

async function esegui(url: string, init: RequestInit): Promise<Response> {
  const token = leggiToken();
  const intestazioni = new Headers(init.headers);
  if (token) intestazioni.set("Authorization", `Bearer ${token}`);
  let risposta: Response;
  try {
    risposta = await fetch(url, { ...init, headers: intestazioni });
  } catch {
    throw new ErroreApi(0, "Impossibile raggiungere il server: controlla la connessione");
  }
  if (!risposta.ok) {
    if (risposta.status === 401 && token) quandoNonAutorizzato();
    const testo = await risposta.text();
    let corpo: unknown = null;
    try {
      corpo = testo ? JSON.parse(testo) : null;
    } catch {
      corpo = null;
    }
    throw new ErroreApi(risposta.status, messaggioDa(corpo, risposta.status));
  }
  return risposta;
}

export async function chiamaApi<T>(
  percorso: string,
  opzioni: { metodo?: string; corpo?: unknown; parametri?: Parametri } = {},
): Promise<T> {
  const conCorpo = opzioni.corpo !== undefined;
  const risposta = await esegui(conParametri(percorso, opzioni.parametri), {
    method: opzioni.metodo ?? (conCorpo ? "POST" : "GET"),
    headers: conCorpo ? { "Content-Type": "application/json" } : undefined,
    body: conCorpo ? JSON.stringify(opzioni.corpo) : undefined,
  });
  if (risposta.status === 204) return undefined as T;
  const testo = await risposta.text();
  return (testo ? JSON.parse(testo) : null) as T;
}

/** Invia un file (campo "file") a un endpoint che lo accetta. */
export async function inviaFile<T>(percorso: string, file: File): Promise<T> {
  const dati = new FormData();
  dati.append("file", file);
  const risposta = await esegui(percorso, { method: "POST", body: dati });
  return (await risposta.json()) as T;
}

/** Invia un modulo multipart con campi di testo e, se c'è, un file (campo "file"). */
export async function inviaModulo<T>(percorso: string, campi: Record<string, string | boolean | null | undefined>, file?: File | null): Promise<T> {
  const dati = new FormData();
  for (const [k, v] of Object.entries(campi)) if (v !== undefined && v !== null && v !== "") dati.append(k, String(v));
  if (file) dati.append("file", file);
  const risposta = await esegui(percorso, { method: "POST", body: dati });
  return (await risposta.json()) as T;
}

/** Apre in una nuova scheda un file restituito da un endpoint (es. l'anteprima di un PDF). */
export async function apriFile(percorso: string): Promise<void> {
  const finestra = window.open("", "_blank");
  try {
    const risposta = await esegui(percorso, { method: "GET" });
    const url = URL.createObjectURL(await risposta.blob());
    if (finestra) finestra.location.href = url;
    else window.location.href = url;
  } catch (e) {
    finestra?.close();
    throw e;
  }
}

/** Scarica un documento di core.documenti con il token e lo salva sul computer. */
export async function scaricaDocumento(documentoId: string, nome: string): Promise<void> {
  const risposta = await esegui(`/api/core/documenti/${documentoId}/file`, { method: "GET" });
  const url = URL.createObjectURL(await risposta.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = nome;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

/** Apre un documento (es. un PDF) in una nuova scheda del browser. */
export const apriDocumento = (documentoId: string) => apriFile(`/api/core/documenti/${documentoId}/file`);
