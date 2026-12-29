import { Fragment, useState } from "react";
import { Badge, Group, Text } from "@mantine/core";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { formattaOra, giornoItaliano } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { modificaUscita, type Presenza, type Squadra, type Uscita } from "./api";
import { GIORNI, giorno, ore } from "./etichette";
import classi from "./cantieri.module.css";

// Colori calmi, uno per squadra o tecnico; il rosso resta per gli errori (spec 09 §4.5).
const COLORI = ["blue", "green", "violet", "orange", "cyan", "grape", "teal", "indigo", "lime", "pink"];

const aggiungi = (d: Date, n: number) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
const nelGiorno = (u: { dal: string; al: string }, g: string) => u.dal <= g && g <= u.al;
const differenzaGiorni = (da: string, a: string) => Math.round((new Date(a).getTime() - new Date(da).getTime()) / 86_400_000);
const spostaData = (g: string, n: number) => giorno(aggiungi(new Date(g), n));

/** Appuntamento normale del Calendario (non un'uscita di cantiere). */
export interface AppuntamentoRiga {
  id: string;
  titolo: string;
  inizio: string;
  fine: string;
  partecipanti: string[];
  organizzatore_id: string | null;
}

export interface Riga {
  id: string;
  nome: string;
  sotto: string;
  colore: string;
  tipo: "squadra" | "tecnico" | "persona" | "altri";
  uscite: Uscita[];
  appuntamenti: { a: AppuntamentoRiga; chi: string | null }[];
  iniziale?: Partial<Uscita>;
}

function oreDi(u: Uscita, g: string, presenze: Presenza[]) {
  const righe = presenze.filter((p) => p.can_can_id === u.can_can_id && p.data === g && u.persone.includes(p.cor_ute_id));
  const totale = righe.reduce((s, p) => s + (p.non_lavorato ? 0 : Number(p.ore ?? 0)), 0);
  const mancanti = u.persone.filter((id) => !righe.some((p) => p.cor_ute_id === id)).length;
  return { totale, mancanti };
}

export function SchedaUscita({
  u,
  g,
  nomi,
  presenze,
  colore = "blue",
  trascinabile = false,
  onApri,
}: {
  u: Uscita;
  g: string;
  nomi: Record<string, string>;
  presenze: Presenza[];
  colore?: string;
  trascinabile?: boolean;
  onApri: () => void;
}) {
  const { totale, mancanti } = oreDi(u, g, presenze);
  const passato = g < giorno(new Date());
  return (
    <div
      className={classi.uscita}
      style={{ borderLeftColor: `var(--mantine-color-${colore}-6)`, background: `var(--mantine-color-${colore}-0)` }}
      draggable={trascinabile}
      onDragStart={(e) => {
        e.dataTransfer.setData("text/plain", JSON.stringify({ id: u.id, da: g }));
        e.dataTransfer.effectAllowed = "move";
      }}
      onClick={(e) => {
        e.stopPropagation();
        onApri();
      }}
    >
      <Text size="xs" fw={700}>
        {u.cantiere_codice} · {u.cantiere_nome}
      </Text>
      <Text size="xs">{u.persone.map((id) => nomi[id] ?? "…").join(", ")}</Text>
      <Group gap={4}>
        <Text size="xs" c="dimmed">
          {u.ora_inizio.slice(0, 5)}–{u.ora_fine.slice(0, 5)}
        </Text>
        {totale > 0 && (
          <Badge size="xs" color="green" variant="light">
            {ore(totale)} h fatte
          </Badge>
        )}
        {passato && mancanti > 0 && (
          <Badge size="xs" color="orange" variant="light">
            ore da inserire ({mancanti})
          </Badge>
        )}
      </Group>
      {u.nota_evidenza && (
        <Text size="xs" className={classi.nota}>
          ⚠ {u.nota_evidenza}
        </Text>
      )}
    </div>
  );
}

/** Righe di squadre e tecnici singoli, con le loro uscite; senza squadra attiva un tecnico ha la sua riga. */
export function righeSquadre(squadre: Squadra[], tecnici: { id: string }[], uscite: Uscita[], nomi: Record<string, string>): Riga[] {
  const attive = squadre.filter((s) => s.stato !== "sciolta");
  const inSquadra = new Set(attive.flatMap((s) => s.membri));
  const singoli = tecnici.filter((t) => !inSquadra.has(t.id) || uscite.some((u) => !u.can_squ_id && u.persone.includes(t.id)));
  const righe: Riga[] = [
    ...attive.map((s) => ({
      id: s.id,
      nome: s.nome,
      sotto: s.membri.map((m) => `${nomi[m] ?? "…"}${m === s.caposquadra_id ? " (capo)" : ""}`).join(", "),
      colore: "",
      tipo: "squadra" as const,
      uscite: uscite.filter((u) => u.can_squ_id === s.id),
      appuntamenti: [],
      iniziale: { can_squ_id: s.id },
    })),
    ...singoli.map((t) => ({
      id: t.id,
      nome: nomi[t.id] ?? "…",
      sotto: "tecnico singolo",
      colore: "",
      tipo: "tecnico" as const,
      uscite: uscite.filter((u) => !u.can_squ_id && u.persone.includes(t.id)),
      appuntamenti: [],
      iniziale: { tecnici: [t.id] },
    })),
  ];
  righe.forEach((r, i) => (r.colore = COLORI[i % COLORI.length]));
  return righe;
}

/** Mette gli appuntamenti normali sulla riga di chi partecipa: tecnico → la sua squadra; ufficio e agenti → riga propria. */
export function aggiungiAppuntamenti(
  righe: Riga[],
  squadre: Squadra[],
  appuntamenti: AppuntamentoRiga[],
  persone: { id: string; nome: string; ruolo: string }[],
  nomi: Record<string, string>,
): Riga[] {
  const perId = Object.fromEntries(righe.map((r) => [r.id, r]));
  const squadraDi: Record<string, string> = {};
  for (const s of squadre.filter((x) => x.stato !== "sciolta")) for (const m of s.membri) squadraDi[m] ??= s.id;
  const altri: Riga[] = [];
  const rigaPersona = (p: { id: string; nome: string; ruolo: string }) => {
    let r = perId[p.id];
    if (!r) {
      r = { id: p.id, nome: p.nome, sotto: p.ruolo, colore: "gray", tipo: "persona", uscite: [], appuntamenti: [] };
      perId[p.id] = r;
      altri.push(r);
    }
    return r;
  };
  for (const p of persone.filter((x) => x.ruolo !== "cantiere")) rigaPersona(p);
  const senzaPersona: Riga = { id: "altri", nome: "Altri", sotto: "appuntamenti senza persona", colore: "gray", tipo: "altri", uscite: [], appuntamenti: [] };
  for (const a of appuntamenti) {
    const chi = a.partecipanti.length ? a.partecipanti : a.organizzatore_id ? [a.organizzatore_id] : [];
    const messe = new Set<string>();
    for (const id of chi) {
      const riga = perId[squadraDi[id]] ?? perId[id] ?? (nomi[id] ? rigaPersona({ id, nome: nomi[id], ruolo: "" }) : undefined);
      if (!riga || messe.has(riga.id)) continue;
      messe.add(riga.id);
      riga.appuntamenti.push({ a, chi: riga.tipo === "squadra" ? nomi[id] ?? null : null });
    }
    if (!messe.size) senzaPersona.appuntamenti.push({ a, chi: null });
  }
  return [...righe, ...altri.sort((x, y) => x.nome.localeCompare(y.nome)), senzaPersona];
}

/** Griglia squadre × giorni (Mattia, 29/12/2026): giorni liberi, un colore per riga, uscite da trascinare. */
export function GrigliaSquadre({
  giorni,
  righe,
  nomi,
  presenze,
  modificabile,
  onApriUscita,
  onNuova,
  onApriAppuntamento,
  onSpostata,
}: {
  giorni: Date[];
  righe: Riga[];
  nomi: Record<string, string>;
  presenze: Presenza[];
  modificabile: boolean;
  onApriUscita: (u: Uscita) => void;
  onNuova?: (g: string, iniziale?: Partial<Uscita>) => void;
  onApriAppuntamento?: (id: string) => void;
  onSpostata?: () => void;
}) {
  const coda = useQueryClient();
  const [sopra, setSopra] = useState<string | null>(null);
  const oggi = giorno(new Date());
  const tutte = righe.flatMap((r) => r.uscite);
  const sposta = useMutation({
    mutationFn: ({ u, giorniDopo, riga }: { u: Uscita; giorniDopo: number; riga: Riga }) =>
      modificaUscita(u.id, {
        dal: spostaData(u.dal, giorniDopo),
        al: spostaData(u.al, giorniDopo),
        ...(riga.tipo === "squadra" ? { can_squ_id: riga.id, tecnici: [] } : riga.tipo === "tecnico" ? { can_squ_id: null, tecnici: [riga.id] } : {}),
      }),
    onSuccess: () => {
      avvisaOk("Uscita spostata");
      coda.invalidateQueries({ queryKey: ["cantieri"] });
      onSpostata?.();
    },
    onError: avvisaErrore,
  });
  const lascia = (e: React.DragEvent, riga: Riga, g: string) => {
    e.preventDefault();
    setSopra(null);
    if (!modificabile || (riga.tipo !== "squadra" && riga.tipo !== "tecnico")) return;
    try {
      const { id, da } = JSON.parse(e.dataTransfer.getData("text/plain"));
      const u = tutte.find((x) => x.id === id);
      if (!u) return;
      const giorniDopo = differenzaGiorni(da, g);
      const stessaRiga = riga.uscite.some((x) => x.id === id);
      if (giorniDopo === 0 && stessaRiga) return;
      sposta.mutate({ u, giorniDopo, riga });
    } catch {
      /* trascinato qualcosa che non è un'uscita */
    }
  };
  const primaPersona = righe.findIndex((r) => r.tipo === "persona" || r.tipo === "altri");

  return (
    <table className={classi.griglia} style={{ tableLayout: "fixed" }}>
      <thead>
        <tr>
          <th style={{ width: 170 }}>Squadra / tecnico</th>
          {giorni.map((d) => (
            <th key={giorno(d)} className={giorno(d) === oggi ? classi.oggi : d.getDay() % 6 === 0 ? classi.festivo : undefined}>
              {GIORNI[d.getDay()]} {d.getDate()}/{d.getMonth() + 1}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {righe.map((r, i) => (
          <Fragment key={r.id}>
            {i === primaPersona && (
              <tr className={classi.sezione}>
                <td colSpan={giorni.length + 1}>Ufficio e agenti · appuntamenti normali</td>
              </tr>
            )}
            <tr>
              <td>
                <Group gap={6} wrap="nowrap" align="flex-start">
                  <span style={{ width: 10, height: 10, marginTop: 3, borderRadius: 2, flex: "none", background: `var(--mantine-color-${r.colore}-6)` }} />
                  <div>
                    <b>{r.nome}</b>
                    <Text size="xs" c="dimmed">
                      {r.sotto}
                    </Text>
                  </div>
                </Group>
              </td>
              {giorni.map((d) => {
                const g = giorno(d);
                const festivo = d.getDay() % 6 === 0;
                const usciteGiorno = r.uscite.filter((u) => nelGiorno(u, g));
                const appGiorno = r.appuntamenti.filter(({ a }) => nelGiorno({ dal: giornoItaliano(a.inizio), al: giornoItaliano(a.fine) }, g));
                const lavoro = r.tipo === "squadra" || r.tipo === "tecnico";
                const chiave = `${r.id}|${g}`;
                return (
                  <td
                    key={g}
                    className={`${classi.cella} ${festivo ? classi.festivo : ""} ${sopra === chiave ? classi.bersaglio : ""}`}
                    onClick={() => modificabile && lavoro && onNuova?.(g, r.iniziale)}
                    onDragOver={(e) => {
                      if (!modificabile || !lavoro) return;
                      e.preventDefault();
                      setSopra(chiave);
                    }}
                    onDragLeave={() => setSopra((s) => (s === chiave ? null : s))}
                    onDrop={(e) => lascia(e, r, g)}
                  >
                    {usciteGiorno.map((u) => (
                      <SchedaUscita key={u.id} u={u} g={g} nomi={nomi} presenze={presenze} colore={r.colore} trascinabile={modificabile} onApri={() => onApriUscita(u)} />
                    ))}
                    {appGiorno.map(({ a, chi }) => (
                      <div
                        key={a.id}
                        className={classi.appuntamento}
                        onClick={(e) => {
                          e.stopPropagation();
                          onApriAppuntamento?.(a.id);
                        }}
                      >
                        <Text size="xs" fw={700}>
                          {a.titolo}
                        </Text>
                        {chi && <Text size="xs">{chi}</Text>}
                        <Text size="xs" c="dimmed">
                          {formattaOra(a.inizio)}–{formattaOra(a.fine)}
                        </Text>
                      </div>
                    ))}
                    {lavoro && !festivo && !usciteGiorno.length && !appGiorno.length && <span className={classi.libero}>● libero</span>}
                  </td>
                );
              })}
            </tr>
          </Fragment>
        ))}
      </tbody>
    </table>
  );
}
