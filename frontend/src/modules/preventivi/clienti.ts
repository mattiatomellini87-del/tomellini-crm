import { useQueries, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useDebouncedValue } from "@mantine/hooks";
import { cercaClienti, leggiCliente } from "./api";

/** Nomi dei clienti (dalle Anagrafiche) per un elenco di id, con cache condivisa. */
export function useNomiClienti(ids: string[]): Record<string, string> {
  const unici = [...new Set(ids)];
  const risultati = useQueries({
    queries: unici.map((id) => ({ queryKey: ["preventivi", "cliente", id], queryFn: () => leggiCliente(id), staleTime: 60_000 })),
  });
  const nomi: Record<string, string> = {};
  risultati.forEach((r, i) => {
    if (r.data) nomi[unici[i]] = r.data.denominazione || "(senza nome)";
  });
  return nomi;
}

export function useCliente(id: string | null | undefined) {
  return useQuery({
    queryKey: ["preventivi", "cliente", id],
    queryFn: () => leggiCliente(id!),
    enabled: !!id,
    staleTime: 60_000,
  });
}

/** Ricerca dei clienti per un Select: testo digitato e risultati. */
export function useRicercaClienti() {
  const [testo, setTesto] = useState("");
  const [cerca] = useDebouncedValue(testo, 300);
  const { data = [] } = useQuery({
    queryKey: ["preventivi", "ricerca-clienti", cerca],
    queryFn: () => cercaClienti(cerca),
    enabled: cerca.trim().length >= 2,
  });
  return { testo, setTesto, risultati: data, cercaAttiva: cerca.trim().length >= 2 };
}

export function descriviIndirizzo(i: { via: string | null; cap: string | null; comune: string | null; provincia: string | null }) {
  return [i.via, [i.cap, i.comune].filter(Boolean).join(" "), i.provincia && `(${i.provincia})`].filter(Boolean).join(", ");
}

export const nomeReferente = (r: { nome: string | null; cognome: string | null }) => [r.nome, r.cognome].filter(Boolean).join(" ") || "(senza nome)";
