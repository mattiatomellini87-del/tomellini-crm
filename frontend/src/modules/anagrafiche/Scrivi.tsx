import { useState, type ReactNode } from "react";
import { Alert, Button, CloseButton, FileButton, Group, SegmentedControl, Select, Text, TextInput, Textarea } from "@mantine/core";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { formattaTelefono } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { rispondiWhatsApp, scriviEmail, whatsappDaApp, type FinestraWhatsApp, type SoggettoDettaglio } from "./api";

type CanaleScrivi = "email" | "whatsapp";

const linkWhatsApp = (numero: string, testo: string) => `https://wa.me/${numero.replace(/\D/g, "")}?text=${encodeURIComponent(testo)}`;

/** Scrivi al cliente quando vuoi (spec 01 §5.10): email dal CRM; WhatsApp dal CRM entro 24 ore, altrimenti dall'app. */
export function Scrivi({ s, finestre, voci }: { s: SoggettoDettaglio; finestre: FinestraWhatsApp[]; voci: ReactNode }) {
  const qc = useQueryClient();
  const nomeReferente = (id: string | null) => {
    const r = s.referenti.find((x) => x.id === id);
    return r ? `${r.nome ?? ""} ${r.cognome ?? ""}`.trim() : "";
  };
  const opzioni = (canale: CanaleScrivi) => {
    const righe = s.recapiti
      .filter((r) => (canale === "email" ? r.tipo === "email" : r.tipo === "cellulare" || r.whatsapp))
      .map((r) => ({ value: r.valore, label: [nomeReferente(r.referente_id), canale === "email" ? r.valore : formattaTelefono(r.valore)].filter(Boolean).join(" · ") }));
    if (canale === "email" && s.pec && !righe.some((v) => v.value === s.pec)) righe.push({ value: s.pec, label: `PEC · ${s.pec}` });
    return righe;
  };
  const [canale, setCanaleStato] = useState<CanaleScrivi>(opzioni("email").length || !opzioni("whatsapp").length ? "email" : "whatsapp");
  const [scelto, setScelto] = useState<string | null>(null);
  const [oggetto, setOggetto] = useState("");
  const [testo, setTesto] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [chiave, setChiave] = useState(() => crypto.randomUUID());
  const [aperto, setAperto] = useState(false);

  const elenco = opzioni(canale);
  const destinatario = elenco.find((o) => o.value === scelto)?.value ?? elenco[0]?.value ?? null;
  const finestraAperta = canale === "whatsapp" && finestre.some((f) => f.numero === destinatario && f.aperta);
  const daApp = canale === "whatsapp" && !finestraAperta;
  const vuoto = !testo.trim();

  const setCanale = (c: CanaleScrivi) => {
    setCanaleStato(c);
    setScelto(null);
    setAperto(false);
  };
  const fatto = (messaggio: string) => {
    avvisaOk(messaggio);
    setTesto("");
    setOggetto("");
    setFile(null);
    setAperto(false);
    setChiave(crypto.randomUUID());
    qc.invalidateQueries({ queryKey: ["anagrafiche"] });
  };
  const invia = useMutation({
    mutationFn: async () => {
      if (!destinatario) return;
      if (canale === "email") await scriviEmail({ soggetto_id: s.id, destinatario, oggetto, testo, chiave }, file);
      else if (finestraAperta) await rispondiWhatsApp({ numero: destinatario, soggetto_id: s.id, testo, chiave }, file);
      else await whatsappDaApp(s.id, { numero: destinatario, testo, chiave });
    },
    onSuccess: () => fatto(daApp ? "Salvato nella conversazione" : "Messaggio in partenza"),
    onError: avvisaErrore,
  });

  return (
    <>
      <Group gap={6}>
        {voci}
        <span style={{ flex: 1 }} />
        <SegmentedControl
          size="xs"
          value={canale}
          onChange={(v) => setCanale(v as CanaleScrivi)}
          data={[
            { value: "email", label: "Email" },
            { value: "whatsapp", label: "WhatsApp" },
          ]}
        />
      </Group>
      {!destinatario ? (
        <Alert color="orange" p="xs" mt={6}>
          {canale === "email" ? "Il cliente non ha un'email" : "Il cliente non ha un cellulare"}: aggiungilo nei recapiti della scheda.
        </Alert>
      ) : (
        <>
          <Group gap={6} mt={6} wrap="wrap">
            {elenco.length > 1 ? (
              <Select aria-label="A chi scrivi" size="xs" w={260} allowDeselect={false} data={elenco} value={destinatario} onChange={setScelto} />
            ) : (
              <Text size="xs" c="dimmed" truncate>
                A: {elenco[0].label}
              </Text>
            )}
            {canale === "email" && (
              <TextInput aria-label="Oggetto" size="xs" placeholder="Oggetto" style={{ flex: 1, minWidth: 160 }} value={oggetto} onChange={(e) => setOggetto(e.currentTarget.value)} />
            )}
          </Group>
          {daApp && (
            <Text size="xs" c="dimmed" mt={4}>
              Il cliente non ha scritto su WhatsApp nelle ultime 24 ore: WhatsApp si apre con il testo pronto, lo mandi tu e poi premi "L'ho inviato".
            </Text>
          )}
          <Textarea
            aria-label="Testo del messaggio"
            placeholder={canale === "email" ? "Scrivi l'email…" : "Scrivi il messaggio…"}
            autosize
            minRows={2}
            maxRows={10}
            maxLength={4000}
            mt={6}
            value={testo}
            onChange={(e) => setTesto(e.currentTarget.value)}
          />
          <Group gap={6} mt={6} justify="flex-end">
            {!daApp && (
              <>
                <FileButton onChange={setFile}>
                  {(props) => (
                    <Button variant="default" maw={200} {...props}>
                      {file ? file.name : "Allega file"}
                    </Button>
                  )}
                </FileButton>
                {file && <CloseButton size="xs" aria-label="Togli il file" onClick={() => setFile(null)} />}
                <Button disabled={vuoto} loading={invia.isPending} onClick={() => invia.mutate()}>
                  Invia
                </Button>
              </>
            )}
            {daApp && (
              <>
                <Button
                  component="a"
                  href={vuoto ? undefined : linkWhatsApp(destinatario, testo)}
                  target="_blank"
                  rel="noreferrer"
                  data-disabled={vuoto || undefined}
                  variant={aperto ? "default" : "filled"}
                  onClick={() => setAperto(!vuoto)}
                >
                  Apri WhatsApp
                </Button>
                <Button
                  variant={aperto ? "filled" : "default"}
                  color={aperto ? "green" : undefined}
                  disabled={vuoto}
                  loading={invia.isPending}
                  onClick={() => invia.mutate()}
                >
                  L'ho inviato
                </Button>
              </>
            )}
          </Group>
        </>
      )}
    </>
  );
}
