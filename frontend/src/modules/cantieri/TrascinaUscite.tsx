import { useEffect, useRef, useState, type DragEvent } from "react";
import { Button, Group, Text } from "@mantine/core";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { creaUscita, leggiUscita, modificaUscita, type DatiUscita, type Uscita } from "./api";
import { giorno } from "./etichette";
import classi from "./cantieri.module.css";

/** Dove si lascia o si incolla un'uscita: una squadra o un tecnico cambiano anche chi ci va. */
export interface Destinazione {
  tipo: "squadra" | "tecnico" | "giorno";
  id?: string;
}

const spostaData = (g: string, n: number) => {
  const [a, m, d] = g.split("-").map(Number);
  return giorno(new Date(a, m - 1, d + n));
};
export const differenzaGiorni = (da: string, a: string) => Math.round((Date.parse(a) - Date.parse(da)) / 86_400_000);
const conCtrl = (e: { ctrlKey: boolean; metaKey: boolean; altKey: boolean }) => e.ctrlKey || e.metaKey || e.altKey;

function chiVa(d?: Destinazione): Partial<DatiUscita> {
  if (d?.tipo === "squadra") return { can_squ_id: d.id!, tecnici: [] };
  if (d?.tipo === "tecnico") return { can_squ_id: null, tecnici: [d.id!] };
  return {};
}

/** La copia porta cantiere, squadra, orari e nota; ore, foto e presenze no (Mattia, 29/12/2026). */
function salva(u: Uscita, giorni: number, copia: boolean, d?: Destinazione) {
  const date = { dal: spostaData(u.dal, giorni), al: spostaData(u.al, giorni) };
  if (!copia) return modificaUscita(u.id, { ...date, ...chiVa(d) });
  return creaUscita({
    can_can_id: u.can_can_id,
    can_squ_id: u.can_squ_id,
    tecnici: u.tecnici,
    ora_inizio: u.ora_inizio,
    ora_fine: u.ora_fine,
    nota_evidenza: u.nota_evidenza,
    ...date,
    ...chiVa(d),
  });
}

/** Per il Calendario del Core: sposta o copia l'uscita dietro un appuntamento. */
export const spostaUscitaDaCalendario = async (id: string, giorni: number, copia: boolean) => salva(await leggiUscita(id), giorni, copia);

/** Trascina (con Ctrl premuto copia) e Ctrl+C / Ctrl+V delle uscite, per Pianificazione e vista Squadre. */
export function useTrascinaUscite({
  attivo,
  uscite,
  onFatto,
  onAppuntamento,
}: {
  attivo: boolean;
  uscite: Uscita[];
  onFatto?: () => void;
  onAppuntamento?: (id: string, giorni: number, copia: boolean) => void;
}) {
  const coda = useQueryClient();
  const [copiata, setCopiata] = useState<Uscita | null>(null);
  const [bersaglio, setBersaglio] = useState<string | null>(null);
  const sopraUscita = useRef<{ u: Uscita; g: string } | null>(null);
  const sopraCella = useRef<{ g: string; d?: Destinazione } | null>(null);

  const muta = useMutation({
    mutationFn: ({ u, giorni, copia, d }: { u: Uscita; giorni: number; copia: boolean; d?: Destinazione }) => salva(u, giorni, copia, d),
    onSuccess: (_, { copia }) => {
      avvisaOk(copia ? "Uscita incollata" : "Uscita spostata");
      coda.invalidateQueries({ queryKey: ["cantieri"] });
      coda.invalidateQueries({ queryKey: ["core", "calendario"] });
      onFatto?.();
    },
    onError: avvisaErrore,
  });

  const copia = (u: Uscita) => {
    setCopiata(u);
    avvisaOk(`Copiata: ${u.cantiere_codice ?? ""} ${u.cantiere_nome ?? ""}`.trim());
  };
  const incolla = (g: string, d?: Destinazione) =>
    copiata &&
    muta.mutate({
      u: copiata,
      giorni: differenzaGiorni(copiata.dal, g),
      copia: true,
      d,
    });

  const tastiera = useRef({ attivo, copia, incolla });
  tastiera.current = { attivo, copia, incolla };
  useEffect(() => {
    const tasto = (e: KeyboardEvent) => {
      const z = tastiera.current;
      if (!z.attivo || !(e.ctrlKey || e.metaKey) || (e.target as HTMLElement).closest("input, textarea, [contenteditable=true], .mantine-Modal-root")) return;
      const k = e.key.toLowerCase();
      if (k === "c" && sopraUscita.current && !window.getSelection()?.toString()) z.copia(sopraUscita.current.u);
      if (k === "v" && sopraCella.current) z.incolla(sopraCella.current.g, sopraCella.current.d);
    };
    window.addEventListener("keydown", tasto);
    return () => window.removeEventListener("keydown", tasto);
  }, []);

  /** Props della cella di un giorno; `d` assente = la cella non cambia chi ci va. */
  const cella = (g: string, d?: Destinazione, accettaUscite = true) => {
    const chiave = `${d?.id ?? ""}|${g}`;
    return {
      className: bersaglio === chiave ? classi.bersaglio : "",
      onMouseEnter: () => (sopraCella.current = accettaUscite ? { g, d } : null),
      onMouseLeave: () => (sopraCella.current = null),
      onDragOver: (e: DragEvent) => {
        if (!attivo) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = conCtrl(e) ? "copy" : "move";
        setBersaglio(chiave);
      },
      onDragLeave: () => setBersaglio((b) => (b === chiave ? null : b)),
      onDrop: (e: DragEvent) => {
        e.preventDefault();
        setBersaglio(null);
        if (!attivo) return;
        try {
          const { id, app, da } = JSON.parse(e.dataTransfer.getData("text/plain"));
          const giorni = differenzaGiorni(da, g);
          if (app) return onAppuntamento?.(app, giorni, conCtrl(e));
          const u = uscite.find((x) => x.id === id);
          if (!u || !accettaUscite) return;
          const stessoPosto = !d || (d.tipo === "squadra" ? u.can_squ_id === d.id : !u.can_squ_id && u.tecnici.includes(d.id!));
          if (giorni === 0 && stessoPosto && !conCtrl(e)) return;
          muta.mutate({ u, giorni, copia: conCtrl(e), d });
        } catch {
          /* trascinato qualcosa che non è un'uscita */
        }
      },
    };
  };

  /** Props di una scheda uscita: si trascina e si copia. */
  const scheda = (u: Uscita, g: string) => ({
    trascinabile: attivo,
    onCopia: attivo ? () => copia(u) : undefined,
    onSopra: (dentro: boolean) => (sopraUscita.current = dentro ? { u, g } : null),
  });

  const avviso =
    copiata && attivo ? (
      <Group gap="xs" className={classi.copiata}>
        <Text size="sm">
          Copiata: <b>{copiata.cantiere_nome}</b>. Premi Ctrl+V su un giorno o «Incolla».
        </Text>
        <Button size="compact-xs" variant="subtle" color="gray" onClick={() => setCopiata(null)}>
          Chiudi
        </Button>
      </Group>
    ) : null;

  return { cella, scheda, avviso, copiata: attivo ? copiata : null, incolla };
}
