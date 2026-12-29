import { Badge, Button, Card, Group, Image, Stack, Text, Title } from "@mantine/core";
import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router-dom";
import { apriFile } from "../../core/api";
import { immagineSvg } from "../../core/disegni";
import { avvisaErrore } from "../../core/notifiche";
import { documentiPerTecnico, leggiCantiere, percorsoFileTecnico, percorsoPdfLavoro, schedeLavoro } from "./api";
import { CATEGORIE_DOCUMENTO, indirizzo, linkMaps, numero } from "./etichette";
import classi from "./cantieri.module.css";

interface Voce {
  descrizione: string;
  quantita: string | number | null;
  unita_misura: string | null;
}
interface Elemento {
  tipo: "posizione" | "sezione" | "testo";
  numero: number | null;
  locale: string | null;
  codice: string | null;
  descrizione: string | null;
  quantita: string | number | null;
  unita_misura: string | null;
  larghezza_mm: number | null;
  altezza_mm: number | null;
  disegno: string | null;
  voci: Voce[];
}
interface SchedaLavoro {
  versione_id: string;
  numero: string;
  revisione: number;
  oggetto: string | null;
  referente: string | null;
  telefono: string | null;
  referenti?: { nome: string | null; ruolo: string | null; telefono: string | null }[];
  elementi: Elemento[];
}

const immagine = (d: string) => (d.trimStart().startsWith("<svg") ? immagineSvg(d) : d.startsWith("data:image/") ? d : undefined);
const quantita = (q: string | number | null, u: string | null) => (q === null ? "" : `${Number(q).toLocaleString("it-IT")} ${u ?? ""}`.trim());

function Posizione({ e }: { e: Elemento }) {
  if (e.tipo === "sezione") return <Title order={5}>{e.descrizione}</Title>;
  if (e.tipo === "testo") return <Text size="sm">{e.descrizione}</Text>;
  return (
    <Card withBorder padding="xs">
      <Group align="flex-start" wrap="nowrap">
        {e.disegno && <Image src={immagine(e.disegno)} w={110} h={110} fit="contain" alt="" />}
        <Stack gap={2} style={{ flex: 1 }}>
          <Group gap={6}>
            <Badge variant="light">Pos. {e.numero}</Badge>
            {e.locale && <Text size="sm">{e.locale}</Text>}
            <Text size="sm" fw={700}>
              {quantita(e.quantita, e.unita_misura)}
            </Text>
          </Group>
          <Text size="sm" fw={600}>
            {e.descrizione}
          </Text>
          {e.larghezza_mm && e.altezza_mm && (
            <Text size="sm">
              {e.larghezza_mm} × {e.altezza_mm} mm
            </Text>
          )}
          {e.voci.map((v, i) => (
            <Text key={i} size="xs" c="dimmed">
              • {v.descrizione} {quantita(v.quantita, v.unita_misura)}
            </Text>
          ))}
        </Stack>
      </Group>
    </Card>
  );
}

/** "Vedi lavoro": preventivo firmato senza prezzi e disegni visibili ai tecnici. Solo l'indirizzo del cantiere. */
export function Lavoro() {
  const { id = "" } = useParams();
  const { data: c } = useQuery({ queryKey: ["cantieri", "cantiere", id], queryFn: () => leggiCantiere(id) });
  const { data: schede = [], error } = useQuery({ queryKey: ["cantieri", "lavoro", id], queryFn: () => schedeLavoro(id) as unknown as Promise<SchedaLavoro[]> });
  const { data: documenti = [] } = useQuery({ queryKey: ["cantieri", "app", "documenti", id], queryFn: () => documentiPerTecnico(id) });
  if (!c) return <Text>Caricamento…</Text>;
  return (
    <Stack className={classi.telefono} gap="sm" p="xs">
      <Title order={3}>
        {numero(c)} · {c.nome}
      </Title>
      <Text size="sm">{indirizzo(c)}</Text>
      {c.istruzioni_accesso && <Text size="sm">Come si entra: {c.istruzioni_accesso}</Text>}
      <Group grow>
        <Button component="a" href={linkMaps(c)} target="_blank" rel="noreferrer" variant="light">
          Apri in Google Maps
        </Button>
        <Button variant="default" onClick={() => apriFile(percorsoPdfLavoro(id)).catch(avvisaErrore)}>
          PDF
        </Button>
      </Group>
      {documenti.length > 0 && (
        <Stack gap={4}>
          <Title order={5}>Disegni e documenti</Title>
          {documenti.map((d) => (
            <Button key={d.id} variant="default" justify="space-between" onClick={() => apriFile(percorsoFileTecnico(id, d.documento_id)).catch(avvisaErrore)}>
              {d.nome_originale ?? "documento"} · {CATEGORIE_DOCUMENTO[d.categoria] ?? d.categoria}
            </Button>
          ))}
        </Stack>
      )}
      {error && <Text c="dimmed">{(error as Error).message}</Text>}
      {schede.map((s) => (
        <Stack key={s.versione_id} gap="xs">
          <Title order={4}>
            Preventivo {s.numero}
            {s.revisione > 1 ? ` rev.${s.revisione}` : ""} {s.oggetto ? `· ${s.oggetto}` : ""}
          </Title>
          {(s.referenti?.length ? s.referenti : [{ nome: s.referente, ruolo: null, telefono: s.telefono }])
            .filter((r) => r.nome || r.telefono)
            .map((r, i) => (
              <Text key={i} size="sm">
                Referente: {r.nome}
                {r.ruolo ? ` (${r.ruolo})` : ""} {r.telefono && <a href={`tel:${r.telefono}`}>{r.telefono}</a>}
              </Text>
            ))}
          {s.elementi.map((e, i) => (
            <Posizione key={i} e={e} />
          ))}
        </Stack>
      ))}
    </Stack>
  );
}
