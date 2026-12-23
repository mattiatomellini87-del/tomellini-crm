// Chiamate a /api/agenti-ia (vedi backend/app/modules/agenti_ia/schemas.py).
import { chiamaApi } from "../../core/api";

export interface BozzaRisposta {
  esecuzione_id: string | null;
  esito: "bozza" | "non_sicura" | "non_serve" | "non_disponibile";
  testo: string;
  motivo: string;
  telefonare: boolean;
  riusata: boolean;
}

export const chiediBozza = (d: {
  soggetto_id: string | null;
  numero: string;
  rifai?: boolean;
  istruzioni?: string | null;
  bozza_attuale?: string | null;
}) => chiamaApi<BozzaRisposta>("/api/agenti-ia/bozze-risposta", { corpo: d });
