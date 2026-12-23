import { ActionIcon, Anchor, Badge, Group, Text, Title } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apriDocumento, leggiToken, scaricaDocumento } from "../../core/api";
import { formattaData } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { caricaDocumento, documentiSoggetto } from "./api";
import { dimensioneLeggibile } from "./etichette";
import classi from "./anagrafiche.module.css";

// I tipi che il browser mostra da solo. Il tipo si decide dall'estensione e non da quello dichiarato da chi ha mandato
// il file: una pagina web travestita da PDF o da foto si aprirebbe con l'accesso al CRM di chi clicca.
const APRIBILI: Record<string, string> = {
  pdf: "application/pdf",
  jpg: "image/jpeg",
  jpeg: "image/jpeg",
  png: "image/png",
  webp: "image/webp",
  gif: "image/gif",
};
const tipoApribile = (nome: string): string | undefined => APRIBILI[nome.split(".").pop()!.toLowerCase()];

/** Apre PDF e foto in una nuova scheda; gli altri file si scaricano. */
export async function apriOScarica(id: string, nome: string): Promise<void> {
  const tipo = tipoApribile(nome);
  if (!tipo) return scaricaDocumento(id, nome);
  const finestra = window.open("", "_blank"); // subito, altrimenti il browser la blocca
  if (!finestra) return scaricaDocumento(id, nome);
  try {
    const risposta = await fetch(`/api/core/documenti/${id}/file`, { headers: { Authorization: `Bearer ${leggiToken() ?? ""}` } });
    if (!risposta.ok) throw new Error("File non disponibile");
    finestra.location.href = URL.createObjectURL(new Blob([await risposta.arrayBuffer()], { type: tipo }));
  } catch (e) {
    finestra.close();
    throw e;
  }
}

/** Nome del file da cliccare: apre PDF e foto, con ⤓ per scaricarli; gli altri file si scaricano. */
export function NomeFile({ id, nome }: { id: string; nome: string }) {
  return (
    <Group gap={4} wrap="nowrap" flex={1} miw={0}>
      <Anchor size="xs" truncate title={nome} onClick={() => apriOScarica(id, nome).catch(avvisaErrore)}>
        {nome}
      </Anchor>
      {tipoApribile(nome) && (
        <ActionIcon size="xs" variant="subtle" color="gray" aria-label={`Scarica ${nome}`} title="Scarica" onClick={() => scaricaDocumento(id, nome).catch(avvisaErrore)}>
          ⤓
        </ActionIcon>
      )}
    </Group>
  );
}

/** Carica un file nella scheda del soggetto (voce "File" del menu Aggiungi). */
export function useCaricaFile(soggettoId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (f: File) => caricaDocumento(soggettoId, f),
    onSuccess: () => {
      avvisaOk("File caricato");
      qc.invalidateQueries({ queryKey: ["anagrafiche", "documenti", soggettoId] });
    },
    onError: avvisaErrore,
  });
}

/** Tutti i file del soggetto (spec 01 §6). I PDF convertiti (es. da DWG) si aprono accanto all'originale. */
export function Documenti({ soggettoId }: { soggettoId: string }) {
  const { data: documenti = [] } = useQuery({
    queryKey: ["anagrafiche", "documenti", soggettoId],
    queryFn: () => documentiSoggetto(soggettoId),
  });
  // Gli originali in elenco; i PDF convertiti compaiono come "apri PDF" accanto al loro originale.
  const originali = documenti.filter((d) => !d.origine_id).sort((a, b) => b.creato_il.localeCompare(a.creato_il));
  const pdfDi = (id: string) => documenti.find((d) => d.origine_id === id);

  return (
    <div className={classi.riquadro}>
      <Group justify="space-between">
        <Title order={4}>Documenti</Title>
        <Text size="xs" c="dimmed">{originali.length || ""}</Text>
      </Group>
      {!originali.length && (
        <Text size="sm" c="dimmed">
          Nessun documento.
        </Text>
      )}
      {originali.map((d) => {
        const pdf = pdfDi(d.id);
        return (
          <Group key={d.id} gap={8} wrap="nowrap" py={3}>
            <NomeFile id={d.id} nome={d.nome_originale} />
            {pdf && (
              <Anchor size="xs" onClick={() => apriDocumento(pdf.id).catch(avvisaErrore)}>
                apri PDF
              </Anchor>
            )}
            {d.stato_conversione === "in_corso" && <Badge size="xs" variant="light">conversione in corso</Badge>}
            {d.stato_conversione === "non_riuscita" && (
              <Badge size="xs" variant="light" color="red">
                conversione non riuscita
              </Badge>
            )}
            <Text size="xs" c="dimmed" title={dimensioneLeggibile(d.dimensione)}>
              {formattaData(d.creato_il)}
            </Text>
          </Group>
        );
      })}
    </div>
  );
}
