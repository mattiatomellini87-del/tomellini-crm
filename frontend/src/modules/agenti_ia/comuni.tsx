import { Link } from "react-router-dom";
import { formattaTelefono } from "../../core/formati";
import type { Percorso } from "./api";

export const LAVORI: Record<string, string> = {
  finestre_porte: "Finestre e porte",
  ringhiere: "Ringhiere e cancelli",
  inferriate: "Inferriate",
  scuri: "Scuri e persiane",
  altro: "Altro",
};
export const CHIAVE = ["agenti_ia", "percorsi"];
export const finito = (p: Percorso) => p.passo === "concluso" || p.passo === "ufficio";

export const Cliente = ({ p }: { p: Percorso }) => (
  <Link to={p.soggetto_id ? `/anagrafiche/${p.soggetto_id}` : "/anagrafiche/da-abbinare"}>{p.cliente || formattaTelefono(p.numero)}</Link>
);
