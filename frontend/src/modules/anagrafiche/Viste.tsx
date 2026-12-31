import { createContext, useContext, type ComponentType } from "react";
import { useQuery } from "@tanstack/react-query";
import { Text, UnstyledButton } from "@mantine/core";
import { Link } from "react-router-dom";
import { conteggiViste, type Canale, type FiltriConversazioni, type RuoloSoggetto } from "./api";
import { CANALI, OGNI } from "./etichette";
import classi from "./anagrafiche.module.css";

export interface Vista {
  chiave: string;
  etichetta: string;
  /** Tabella dei contatti invece delle conversazioni. */
  tabella?: boolean;
  filtri: FiltriConversazioni;
}

const canale = (c: Canale, etichetta: string): Vista => ({ chiave: c, etichetta, filtri: { canale: c } });
const ruolo = (r: RuoloSoggetto, etichetta: string): Vista => ({
  chiave: r,
  etichetta,
  tabella: true,
  filtri: { ruolo: r, stato: "attivo", tutti: true },
});

export const DA_ABBINARE = "da-abbinare";
export const DA_INVIARE = "da-inviare";

/** Messaggi preparati dal CRM, da inviare a mano: li passa App.tsx perché sono di altri moduli (spec 09 §4.7). */
export interface MessaggiDaInviare {
  Elenco: ComponentType;
  Numero: ComponentType;
}
export const DaInviare = createContext<MessaggiDaInviare | null>(null);

const GRUPPI: { titolo: string; viste: Vista[] }[] = [
  {
    titolo: "Conversazioni",
    viste: [
      { chiave: "tutte", etichetta: "Tutte", filtri: {} },
      { chiave: "da-rispondere", etichetta: "Da rispondere", filtri: { da_rispondere: true } },
      { chiave: DA_INVIARE, etichetta: "Da inviare", filtri: {} },
      { chiave: DA_ABBINARE, etichetta: "Da abbinare", filtri: {} },
    ],
  },
  { titolo: "Canale", viste: [canale("whatsapp", "WhatsApp"), canale("email", "Email"), canale("telefono", "Telefonate"), canale("nota", "Note")] },
  {
    titolo: "Contatti",
    viste: [
      { chiave: "contatti", etichetta: "Tutti", tabella: true, filtri: { stato: "attivo", tutti: true } },
      ruolo("cliente", "Clienti"),
      ruolo("potenziale", "Potenziali"),
      ruolo("fornitore", "Fornitori"),
      ruolo("progettista", "Progettisti"),
      { chiave: "archiviati", etichetta: "Archiviati", tabella: true, filtri: { stato: "archiviato", tutti: true } },
    ],
  },
];

const TUTTE = GRUPPI.flatMap((g) => g.viste);
export const trovaVista = (chiave: string | null): Vista => TUTTE.find((v) => v.chiave === chiave) ?? TUTTE[0];

export const percorsoVista = (chiave: string) =>
  chiave === DA_ABBINARE || chiave === DA_INVIARE ? `/anagrafiche/${chiave}` : chiave === "tutte" ? "/anagrafiche" : `/anagrafiche?vista=${chiave}`;

/** Colonna di sinistra: le viste con il numero di elementi (spec 01 §4). */
export function Viste({ attiva }: { attiva: string }) {
  const daInviare = useContext(DaInviare);
  const { data: n } = useQuery({ queryKey: ["anagrafiche", "viste"], queryFn: conteggiViste, refetchInterval: OGNI });
  const numeri: Record<string, number> = n
    ? {
        tutte: n.conversazioni,
        "da-rispondere": n.da_rispondere,
        [DA_ABBINARE]: n.da_abbinare,
        ...n.canali,
        contatti: n.contatti,
        ...n.ruoli,
        archiviati: n.archiviati,
      }
    : {};
  return (
    <nav className={classi.viste} aria-label="Viste">
      {GRUPPI.map((g) => (
        <div key={g.titolo} className={classi.gruppo}>
          <Text size="xs" c="dimmed" fw={600} className={classi.titoloGruppo}>
            {g.titolo}
          </Text>
          {g.viste.map((v) => {
            const c = CANALI[v.chiave as Canale];
            return (
              <UnstyledButton
                key={v.chiave}
                component={Link}
                to={percorsoVista(v.chiave)}
                className={classi.vista}
                aria-current={v.chiave === attiva ? "page" : undefined}
              >
                {c && (
                  <Text span size="sm" c={c.colore} aria-hidden>
                    {c.icona}
                  </Text>
                )}
                <span style={{ flex: 1 }}>{v.etichetta}</span>
                <span className={classi.numero}>{v.chiave === DA_INVIARE ? daInviare && <daInviare.Numero /> : (numeri[v.chiave] ?? "")}</span>
              </UnstyledButton>
            );
          })}
        </div>
      ))}
    </nav>
  );
}
