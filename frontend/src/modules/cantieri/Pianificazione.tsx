import { useState } from "react";
import { Button, Group, Modal, SegmentedControl, Text, Title } from "@mantine/core";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { useUtente } from "../../core/autenticazione";
import { SchedaElenco, useTelefono } from "../../core/Telefono";
import { Pagina, Scorre } from "../../core/Pagina";
import { elencoPresenze, elencoSquadre, elencoUscite, useUtenti, type Uscita } from "./api";
import { GrigliaSquadre, SchedaUscita, righeSquadre } from "./RigheSquadre";
import { useTrascinaUscite } from "./TrascinaUscite";
import { DaGestire } from "./GiornoMontaggio";
import { DialogoPianifica } from "./DialogoPianifica";
import { GIORNI, giorno } from "./etichette";
import classi from "./cantieri.module.css";

type Vista = "griglia" | "calendario";
type Periodo = "mese" | "settimana" | "giorno";

const aggiungi = (d: Date, n: number) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
const lunedi = (d: Date) => aggiungi(d, -((d.getDay() + 6) % 7));
const nelGiorno = (u: Uscita, g: string) => u.dal <= g && g <= u.al;

/** Squadre × giorni, con in alternativa la vista calendario delle sole uscite (Mattia, 26/12/2026). */
export function Pianificazione() {
  const telefono = useTelefono();
  const [vista, setVista] = useState<Vista>("griglia");
  const [periodo, setPeriodo] = useState<Periodo>("settimana");
  const [riferimento, setRiferimento] = useState(() => lunedi(new Date()));
  const [dialogo, setDialogo] = useState<{ id?: string; iniziale?: Partial<Uscita> } | null>(null);
  const { nomi, tecnici } = useUtenti();
  const { ruolo } = useUtente();

  let inizio: Date;
  let numero: number;
  if (vista === "griglia") {
    inizio = lunedi(riferimento);
    numero = telefono ? 7 : 14;
  } else if (periodo === "mese") {
    inizio = lunedi(new Date(riferimento.getFullYear(), riferimento.getMonth(), 1));
    numero = 42;
  } else if (periodo === "settimana") {
    inizio = lunedi(riferimento);
    numero = 7;
  } else {
    inizio = riferimento;
    numero = 1;
  }
  const giorni = Array.from({ length: numero }, (_, i) => aggiungi(inizio, i));
  const dal = giorno(giorni[0]);
  const al = giorno(giorni[giorni.length - 1]);
  const oggi = giorno(new Date());

  const { data: squadre = [] } = useQuery({ queryKey: ["cantieri", "squadre"], queryFn: elencoSquadre });
  const { data: uscite = [] } = useQuery({ queryKey: ["cantieri", "uscite", dal, al], queryFn: () => elencoUscite({ dal, al }) });
  const { data: presenze = [] } = useQuery({ queryKey: ["cantieri", "presenze", "periodo", dal, al], queryFn: () => elencoPresenze({ dal, al }) });

  const righe = righeSquadre(squadre, tecnici, uscite, nomi);
  const modificabile = ruolo === "amministratore" || ruolo === "ufficio";
  const trascina = useTrascinaUscite({ attivo: vista === "calendario" && modificabile, uscite });
  const passo = vista === "griglia" ? 7 : periodo === "mese" ? 0 : periodo === "settimana" ? 7 : 1;
  const sposta = (verso: number) =>
    setRiferimento((r) => (passo ? aggiungi(r, verso * passo) : new Date(r.getFullYear(), r.getMonth() + verso, 1)));
  const apri = (u: Uscita) => setDialogo({ id: u.id });
  const nuovaIl = (g: string, extra: Partial<Uscita> = {}) => setDialogo({ iniziale: { dal: g, al: g, ...extra } });

  const titoloPeriodo =
    vista === "calendario" && periodo === "mese"
      ? riferimento.toLocaleDateString("it-IT", { month: "long", year: "numeric" })
      : `${giorni[0].toLocaleDateString("it-IT")} – ${giorni[giorni.length - 1].toLocaleDateString("it-IT")}`;

  return (
    <Pagina
      principale={<Button onClick={() => setDialogo({ iniziale: { dal: oggi, al: oggi } })}>+ Uscita</Button>}
      titolo={<Title order={2}>Pianificazione</Title>}
      azioni={
        <>
          <Button variant="default" component={Link} to="/commesse/squadre">
            Squadre e tecnici
          </Button>
          <Button visibleFrom="sm" onClick={() => setDialogo({ iniziale: { dal: oggi, al: oggi } })}>Pianifica uscita</Button>
        </>
      }
    >
      <Group justify="space-between">
        <Group gap="xs">
          <Button variant="default" size="xs" onClick={() => sposta(-1)}>
            ‹
          </Button>
          <Button variant="default" size="xs" onClick={() => setRiferimento(vista === "griglia" || periodo !== "giorno" ? lunedi(new Date()) : new Date())}>
            Oggi
          </Button>
          <Button variant="default" size="xs" onClick={() => sposta(1)}>
            ›
          </Button>
          <Text fw={600}>{titoloPeriodo}</Text>
        </Group>
        <Group gap="xs" display={telefono ? "none" : undefined}>
          {vista === "calendario" && (
            <SegmentedControl
              size="xs"
              value={periodo}
              onChange={(v) => {
                setPeriodo(v as Periodo);
                setRiferimento(v === "giorno" ? new Date() : lunedi(new Date()));
              }}
              data={[
                { value: "mese", label: "Mese" },
                { value: "settimana", label: "Settimana" },
                { value: "giorno", label: "Giorno" },
              ]}
            />
          )}
          <SegmentedControl
            size="xs"
            value={vista}
            onChange={(v) => setVista(v as Vista)}
            data={[
              { value: "griglia", label: "Squadre" },
              { value: "calendario", label: "Calendario" },
            ]}
          />
        </Group>
      </Group>

      <DaGestire />
      <Scorre>
        {telefono ? (
          giorni.map((d) => {
            const g = giorno(d);
            const conUscite = righe.filter((r) => r.uscite.some((u) => nelGiorno(u, g)));
            const libere = righe.filter((r) => !r.uscite.some((u) => nelGiorno(u, g)));
            const festivo = d.getDay() % 6 === 0;
            if (festivo && !conUscite.length) return null;
            return (
              <div key={g} className={classi.giornoTelefono} data-oggi={g === oggi || undefined}>
                <Text fz={15} fw={700} tt="capitalize" mb={6}>
                  {g === oggi ? "Oggi · " : ""}
                  {d.toLocaleDateString("it-IT", { weekday: "long", day: "numeric", month: "long" })}
                </Text>
                {conUscite.flatMap((r) =>
                  r.uscite
                    .filter((u) => nelGiorno(u, g))
                    .map((u) => (
                      <SchedaElenco
                        key={`${r.id}-${u.id}`}
                        colore={r.colore}
                        titolo={u.cantiere_nome}
                        destra={<Text fz={13}>{u.ora_inizio.slice(0, 5)}–{u.ora_fine.slice(0, 5)}</Text>}
                        sotto={`${r.nome} · ${u.persone.map((x) => nomi[x] ?? "…").join(", ")}`}
                        etichette={u.nota_evidenza && <Text fz={13} className={classi.nota}>⚠ {u.nota_evidenza}</Text>}
                        onClick={() => apri(u)}
                      />
                    )),
                )}
                {modificabile && !festivo && libere.length > 0 && (
                  <Group gap={6}>
                    {libere.map((r) => (
                      <Button key={r.id} variant="light" color="green" onClick={() => nuovaIl(g, r.iniziale)}>
                        + {r.nome} libera
                      </Button>
                    ))}
                  </Group>
                )}
              </div>
            );
          })
        ) : vista === "griglia" ? (
          <GrigliaSquadre giorni={giorni} righe={righe} nomi={nomi} presenze={presenze} modificabile={modificabile} onApriUscita={apri} onNuova={nuovaIl} />
        ) : (
          <>
          {trascina.avviso}
          <table className={classi.griglia}>
            {periodo !== "giorno" && (
              <thead>
                <tr>
                  {giorni.slice(0, 7).map((d) => (
                    <th key={d.getDay()}>{GIORNI[d.getDay()]}</th>
                  ))}
                </tr>
              </thead>
            )}
            <tbody>
              {Array.from({ length: Math.ceil(giorni.length / 7) }, (_, settimana) => (
                <tr key={settimana}>
                  {giorni.slice(settimana * 7, settimana * 7 + 7).map((d) => {
                    const g = giorno(d);
                    const fuori = periodo === "mese" && d.getMonth() !== riferimento.getMonth();
                    const { className, ...bersaglio } = trascina.cella(g);
                    return (
                      <td
                        key={g}
                        className={`${classi.cella} ${g === oggi ? classi.oggi : ""} ${className}`}
                        style={{ height: periodo === "mese" ? 110 : 420, opacity: fuori ? 0.5 : 1 }}
                        onClick={() => nuovaIl(g)}
                        {...bersaglio}
                      >
                        {trascina.copiata && (
                          <Button
                            size="compact-xs"
                            variant="subtle"
                            className={classi.incolla}
                            onClick={(e) => {
                              e.stopPropagation();
                              trascina.incolla(g);
                            }}
                          >
                            Incolla
                          </Button>
                        )}
                        <Text size="xs" fw={700} mb={2}>
                          {periodo === "giorno" ? d.toLocaleDateString("it-IT", { weekday: "long", day: "numeric", month: "long" }) : d.getDate()}
                        </Text>
                        {uscite
                          .filter((u) => nelGiorno(u, g))
                          .map((u) => (
                            <SchedaUscita key={u.id} u={u} g={g} nomi={nomi} presenze={presenze} colore={righe.find((r) => r.uscite.includes(u))?.colore} onApri={() => apri(u)} {...trascina.scheda(u, g)} />
                          ))}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
          </>
        )}
        {righe.length === 0 && vista === "griglia" && (
          <Text c="dimmed" ta="center" mt="md">
            Nessuna squadra: creale da "Squadre e tecnici", oppure pianifica tecnici singoli.
          </Text>
        )}
      </Scorre>

      <Modal opened={!!dialogo} onClose={() => setDialogo(null)} title={dialogo?.id ? "Uscita in cantiere" : "Pianifica uscita"} size={720}>
        {dialogo && <DialogoPianifica uscitaId={dialogo.id} iniziale={dialogo.iniziale} onFatto={() => setDialogo(null)} />}
      </Modal>
    </Pagina>
  );
}
