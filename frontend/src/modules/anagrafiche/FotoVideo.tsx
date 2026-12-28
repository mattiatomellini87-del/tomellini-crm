// Foto e video del cliente nella sua scheda, con la provenienza (spec 01 §5.6, 26/12/2026).
// Uso interno: il cliente non le vede mai.
import { Badge, Group, Paper, SimpleGrid, Text, Title } from "@mantine/core";
import { useQuery } from "@tanstack/react-query";
import { scaricaDocumento } from "../../core/api";
import { avvisaErrore } from "../../core/notifiche";
import { fotoEVideo } from "./api";
import { Miniatura } from "./Cantiere";
import classi from "./anagrafiche.module.css";

export function FotoVideo({ soggettoId }: { soggettoId: string }) {
  const { data: foto = [] } = useQuery({ queryKey: ["anagrafiche", "foto", soggettoId], queryFn: () => fotoEVideo(soggettoId) });
  return (
    <div className={classi.riquadro}>
      <Group justify="space-between">
        <Title order={4}>Foto e video</Title>
        {foto.length > 0 && (
          <Text size="xs" c="dimmed">
            {foto.length}
          </Text>
        )}
      </Group>
      {!foto.length && (
        <Text size="sm" c="dimmed">
          Nessuna foto.
        </Text>
      )}
      <SimpleGrid cols={2} spacing={6}>
        {foto.map((f) => (
          <div key={f.documento.id}>
            {f.tipo === "foto" ? (
              <Miniatura foto={f.documento} />
            ) : (
              // I video si scaricano: il browser non li apre in sicurezza da un file arrivato da fuori.
              <Paper
                withBorder
                p={4}
                h={146}
                style={{ cursor: "pointer", display: "flex", flexDirection: "column", justifyContent: "center", alignItems: "center" }}
                onClick={() => scaricaDocumento(f.documento.id, f.documento.nome_originale).catch(avvisaErrore)}
                title="Scarica il video"
              >
                <Text size="xl">▶</Text>
                <Text size="xs" c="dimmed" truncate maw="100%">
                  {f.documento.nome_originale}
                </Text>
              </Paper>
            )}
            <Badge size="xs" variant="light" color={f.provenienza.startsWith("Cantiere") ? "orange" : "gray"} mt={2} maw="100%">
              {f.provenienza}
            </Badge>
          </div>
        ))}
      </SimpleGrid>
    </div>
  );
}
