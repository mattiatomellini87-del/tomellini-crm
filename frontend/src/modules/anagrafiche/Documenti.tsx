import { Anchor, Badge, FileButton, Button, Table, Text, Title } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apriDocumento, scaricaDocumento } from "../../core/api";
import { formattaData } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { caricaDocumento, documentiSoggetto } from "./api";
import { dimensioneLeggibile } from "./etichette";
import { InAlto } from "./InAlto";
import classi from "./anagrafiche.module.css";

/** Tutti i file del soggetto (spec 01 §6). I PDF convertiti (es. da DWG) si aprono accanto all'originale. */
export function Documenti({ soggettoId, modificabile, barra }: { soggettoId: string; modificabile: boolean; barra: HTMLElement | null }) {
  const qc = useQueryClient();
  const { data: documenti = [] } = useQuery({
    queryKey: ["anagrafiche", "documenti", soggettoId],
    queryFn: () => documentiSoggetto(soggettoId),
  });
  const carica = useMutation({
    mutationFn: (f: File) => caricaDocumento(soggettoId, f),
    onSuccess: () => {
      avvisaOk("File caricato");
      qc.invalidateQueries({ queryKey: ["anagrafiche", "documenti", soggettoId] });
    },
    onError: avvisaErrore,
  });

  // Gli originali in elenco; i PDF convertiti compaiono come "apri PDF" accanto al loro originale.
  const originali = documenti.filter((d) => !d.origine_id).sort((a, b) => b.creato_il.localeCompare(a.creato_il));
  const pdfDi = (id: string) => documenti.find((d) => d.origine_id === id);

  return (
    <div className={classi.riquadro}>
      {modificabile && (
        <InAlto barra={barra}>
          <FileButton onChange={(f) => f && carica.mutate(f)}>
            {(props) => (
              <Button variant="default" loading={carica.isPending} {...props}>
                Carica file
              </Button>
            )}
          </FileButton>
        </InAlto>
      )}
      <Title order={4}>Documenti</Title>
      {!originali.length && (
        <Text size="sm" c="dimmed">
          Nessun documento.
        </Text>
      )}
      <Table>
        <Table.Tbody>
          {originali.map((d) => {
            const pdf = pdfDi(d.id);
            return (
              <Table.Tr key={d.id}>
                <Table.Td>
                  <Anchor size="xs" onClick={() => scaricaDocumento(d.id, d.nome_originale).catch(avvisaErrore)}>
                    {d.nome_originale}
                  </Anchor>
                </Table.Td>
                <Table.Td>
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
                </Table.Td>
                <Table.Td c="dimmed" w={80}>
                  {dimensioneLeggibile(d.dimensione)}
                </Table.Td>
                <Table.Td c="dimmed" w={100}>
                  {formattaData(d.creato_il)}
                </Table.Td>
              </Table.Tr>
            );
          })}
        </Table.Tbody>
      </Table>
    </div>
  );
}
