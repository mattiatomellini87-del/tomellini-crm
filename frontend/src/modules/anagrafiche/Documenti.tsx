import { Anchor, Badge, Group, Text, Title } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apriDocumento, scaricaDocumento } from "../../core/api";
import { formattaData } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { caricaDocumento, documentiSoggetto } from "./api";
import { dimensioneLeggibile } from "./etichette";
import classi from "./anagrafiche.module.css";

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
            <Anchor size="xs" truncate flex={1} title={d.nome_originale} onClick={() => scaricaDocumento(d.id, d.nome_originale).catch(avvisaErrore)}>
              {d.nome_originale}
            </Anchor>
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
