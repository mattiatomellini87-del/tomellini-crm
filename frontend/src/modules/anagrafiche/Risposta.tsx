import { type ComponentType, createContext, type ReactNode, useContext, useEffect, useRef, useState } from "react";
import { Button, CloseButton, FileButton, Group, Select, Text, Textarea } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useUtente } from "../../core/autenticazione";
import { adessoInItalia, formattaData, formattaOra, formattaTelefono, giornoItaliano } from "../../core/formati";
import { avvisaErrore } from "../../core/notifiche";
import { finestreWhatsApp, rispondiWhatsApp, type FinestraWhatsApp } from "./api";
import { OGNI } from "./etichette";
import classi from "./anagrafiche.module.css";

/** Parti di altri moduli mostrate nella casella. Le collega App.tsx: un modulo non importa da un altro (spec 09 §4.7). */
export interface InsertiRisposta {
  /** Agenti IA: chiede la bozza e la passa con `onBozza` (`sostituisci`: l'ha chiesta l'operatore). */
  Bozza: ComponentType<{
    soggettoId: string | null;
    numero: string;
    ultimoId: string;
    daRispondere: boolean;
    testo: string;
    onBozza: (testo: string, sostituisci: boolean) => void;
  }>;
  /** Integrazioni: messaggi in attesa, consegnati o non riusciti. */
  Stato: ComponentType<{ numero: string }>;
  /** Agenti IA: a che punto è la richiesta di un cliente nuovo. */
  Richiesta: ComponentType<{ numero: string }>;
  /** Agenti IA: scheda già compilata di chi ha scritto, in "da abbinare". */
  Scheda: ComponentType<{ mittente: string; suggerito: boolean }>;
}
export const Inserti = createContext<InsertiRisposta | null>(null);

const SPAZIO = /\[[^[\]\n]+\]/g;
const MASSIMO = 4096;

export const usaFinestre = (soggettoId: string | null, numero: string | null) =>
  useQuery({
    queryKey: ["anagrafiche", "finestre-whatsapp", soggettoId, numero],
    queryFn: () => finestreWhatsApp(soggettoId ? { soggetto_id: soggettoId } : { numero }),
    enabled: Boolean(soggettoId || numero?.startsWith("+")),
    refetchInterval: OGNI,
  });

// Come le note: ciò che non è ancora inviato resta finché il gestionale è aperto. `ia` = l'ultima bozza dell'IA inserita.
interface InSospeso {
  testo: string;
  ia: string | null;
}
const inSospeso = new Map<string, InSospeso>();
// Messaggi del cliente a cui si è appena risposto: la bozza non deve ricomparire mentre la risposta è in partenza.
const giaRisposti = new Set<string>();

function finoA(d: string) {
  const oggi = adessoInItalia();
  const g = giornoItaliano(d);
  if (g === oggi.format("YYYY-MM-DD")) return `oggi ${formattaOra(d)}`;
  if (g === oggi.add(1, "day").format("YYYY-MM-DD")) return `domani ${formattaOra(d)}`;
  return `${formattaData(d)} ${formattaOra(d)}`;
}

/** Il testo con in giallo le parti da completare, dietro alla casella trasparente. */
function Evidenziato({ testo }: { testo: string }) {
  const pezzi: ReactNode[] = [];
  let fine = 0;
  for (const m of testo.matchAll(SPAZIO)) {
    pezzi.push(testo.slice(fine, m.index), <mark key={m.index}>{m[0]}</mark>);
    fine = m.index + m[0].length;
  }
  return (
    <>
      {pezzi}
      {testo.slice(fine)}{" "}
    </>
  );
}

/** Risposta WhatsApp scritta da una persona, con la bozza dell'IA (spec 01 §5.2). `voci`: le schede Nota e Telefonata. */
export function Risposta({
  soggettoId,
  finestre,
  nome,
  voci,
}: {
  soggettoId: string | null;
  finestre: FinestraWhatsApp[];
  nome?: (f: FinestraWhatsApp) => string;
  voci?: ReactNode;
}) {
  const [scelto, setScelto] = useState<string | null>(null);
  const f = finestre.find((x) => x.numero === scelto) ?? finestre[0];
  const etichetta = (x: FinestraWhatsApp) => [nome?.(x), formattaTelefono(x.numero)].filter(Boolean).join(" · ");
  const aperte = finestre.filter((x) => x.aperta);
  const destinatario =
    aperte.length > 1 ? (
      <Select
        aria-label="A chi rispondi"
        w={260}
        allowDeselect={false}
        data={aperte.map((x) => ({ value: x.numero, label: etichetta(x) }))}
        value={f.numero}
        onChange={setScelto}
      />
    ) : (
      <Text size="xs" c="dimmed" truncate>
        A: {etichetta(f)}
      </Text>
    );
  return <Casella key={f.numero} soggettoId={soggettoId} f={f} voci={voci} destinatario={destinatario} />;
}

function Casella({ soggettoId, f, voci, destinatario }: { soggettoId: string | null; f: FinestraWhatsApp; voci: ReactNode; destinatario: ReactNode }) {
  const utente = useUtente();
  const qc = useQueryClient();
  const inserti = useContext(Inserti);
  const chiaveBozza = `${utente.id}/${soggettoId ?? ""}/${f.numero}`;
  const [stato, setStato] = useState<InSospeso>(inSospeso.get(chiaveBozza) ?? { testo: "", ia: null });
  const [file, setFile] = useState<File | null>(null);
  const [chiave, setChiave] = useState(() => crypto.randomUUID());
  const [, ridisegna] = useState(0);
  const sfondo = useRef<HTMLDivElement>(null);
  const { testo } = stato;
  const attuale = useRef(stato);

  const cambia = (nuovo: InSospeso) => {
    attuale.current = nuovo;
    if (nuovo.testo) inSospeso.set(chiaveBozza, nuovo);
    else inSospeso.delete(chiaveBozza);
    setStato(nuovo);
  };
  // La bozza entra da sola solo se non si è scritto niente, o se c'è ancora quella di prima non toccata.
  const onBozza = (bozza: string, sostituisci: boolean) => {
    if (!sostituisci && giaRisposti.has(f.ultimo_contatto_id)) return;
    const { testo: t, ia } = attuale.current;
    if (sostituisci || !t.trim() || t === ia) cambia({ testo: bozza, ia: bozza });
  };

  // Alla scadenza delle 24 ore la casella si spegne anche se la pagina resta aperta.
  const aperta = f.aperta && new Date(f.scade_il).getTime() > Date.now();
  useEffect(() => {
    const manca = new Date(f.scade_il).getTime() - Date.now();
    if (manca <= 0) return;
    const t = setTimeout(() => ridisegna((n) => n + 1), manca + 500);
    return () => clearTimeout(t);
  }, [f.scade_il]);

  const invia = useMutation({
    mutationFn: () => rispondiWhatsApp({ numero: f.numero, soggetto_id: soggettoId, testo, chiave }, file),
    onSuccess: () => {
      giaRisposti.add(f.ultimo_contatto_id);
      cambia({ testo: "", ia: null });
      setFile(null);
      setChiave(crypto.randomUUID());
      qc.invalidateQueries({ queryKey: ["integrazioni", "risposte", f.numero] });
      qc.invalidateQueries({ queryKey: ["anagrafiche"] });
    },
    onError: avvisaErrore,
  });

  const daCompletare = testo.match(SPAZIO)?.length ?? 0;
  const pronto = aperta && !daCompletare && testo.length <= MASSIMO && (testo.trim() !== "" || file !== null);

  return (
    <>
      {inserti && <inserti.Richiesta numero={f.numero} />}
      {inserti && <inserti.Stato numero={f.numero} />}
      <Group gap={6} wrap="nowrap">
        {voci}
        {destinatario}
        <span style={{ flex: 1 }} />
        {aperta && (
          <>
            <FileButton onChange={setFile}>
              {(props) => (
                <Button variant="default" maw={220} style={{ flex: "none" }} disabled={invia.isPending} {...props}>
                  {file ? file.name : "Allega file"}
                </Button>
              )}
            </FileButton>
            {file && <CloseButton size="xs" aria-label="Togli il file" onClick={() => setFile(null)} />}
            <Button style={{ flex: "none" }} disabled={!pronto} loading={invia.isPending} onClick={() => invia.mutate()}>
              Invia
            </Button>
          </>
        )}
      </Group>
      {!aperta ? (
        <Text size="sm" c="dimmed">
          Sono passate più di 24 ore dall'ultimo messaggio del cliente: telefona, o scrivi dall'app WhatsApp sul telefono.
        </Text>
      ) : (
        <>
          <div className={classi.evidenzia}>
            <div ref={sfondo} className={classi.sfondo} aria-hidden>
              <Evidenziato testo={testo} />
            </div>
            <Textarea
              aria-label="Messaggio WhatsApp"
              placeholder="Scrivi al cliente…"
              autosize
              minRows={2}
              maxRows={6}
              classNames={{ input: classi.campoRisposta }}
              error={testo.length > MASSIMO ? `Troppo lungo: al massimo ${MASSIMO} caratteri` : undefined}
              disabled={invia.isPending}
              value={testo}
              onChange={(e) => cambia({ ...attuale.current, testo: e.currentTarget.value })}
              onScroll={(e) => {
                if (sfondo.current) sfondo.current.scrollTop = e.currentTarget.scrollTop;
              }}
            />
          </div>
          <Group gap={8}>
            {inserti && (
              <inserti.Bozza
                soggettoId={soggettoId}
                numero={f.numero}
                ultimoId={f.ultimo_contatto_id}
                daRispondere={f.da_rispondere}
                testo={testo}
                onBozza={onBozza}
              />
            )}
            <Text size="xs" c={daCompletare ? "orange" : "dimmed"} ml="auto">
              {daCompletare ? "Completa le parti in giallo per inviare" : `Puoi rispondere fino a ${finoA(f.scade_il)}`}
            </Text>
          </Group>
        </>
      )}
    </>
  );
}
