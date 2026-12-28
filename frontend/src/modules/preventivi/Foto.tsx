import { useEffect, useState } from "react";
import { Anchor, Button, Checkbox, FileButton, Group, Paper, SimpleGrid, Text, Tooltip } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { createPortal } from "react-dom";
import { leggiToken, scaricaDocumento } from "../../core/api";
import { formattaDataOra } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { caricaFoto, fotoPreventivo, miniaturaFoto, spuntaFoto, type Foto as FotoPreventivo } from "./api";

// Il tipo si decide dall'estensione, non da quello dichiarato: un file travestito da foto non deve aprirsi come pagina.
const APRIBILI: Record<string, string> = {
  jpg: "image/jpeg",
  jpeg: "image/jpeg",
  png: "image/png",
  webp: "image/webp",
  gif: "image/gif",
  mp4: "video/mp4",
  m4v: "video/mp4",
  mov: "video/quicktime",
  webm: "video/webm",
};

async function leggiFile(percorso: string, tipo: string): Promise<string> {
  const r = await fetch(percorso, { headers: { Authorization: `Bearer ${leggiToken() ?? ""}` } });
  if (!r.ok) throw new Error("File non disponibile");
  return URL.createObjectURL(new Blob([await r.arrayBuffer()], { type: tipo }));
}

async function apri(f: FotoPreventivo): Promise<void> {
  const tipo = APRIBILI[f.nome.split(".").pop()!.toLowerCase()];
  const finestra = tipo ? window.open("", "_blank") : null; // subito, altrimenti il browser la blocca
  if (!finestra) return scaricaDocumento(f.documento_id, f.nome);
  try {
    finestra.location.href = await leggiFile(`/api/core/documenti/${f.documento_id}/file`, tipo);
  } catch (e) {
    finestra.close();
    throw e;
  }
}

function Miniatura({ preventivoId, foto }: { preventivoId: string; foto: FotoPreventivo }) {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    if (foto.video) return;
    let creato: string | null = null;
    let smontata = false;
    leggiFile(miniaturaFoto(preventivoId, foto.documento_id), "image/jpeg")
      .then((u) => {
        creato = u;
        if (smontata) URL.revokeObjectURL(u);
        else setUrl(u);
      })
      .catch(() => {}); // senza anteprima (es. HEIC) resta il riquadro con il nome
    return () => {
      smontata = true;
      if (creato) URL.revokeObjectURL(creato);
    };
  }, [preventivoId, foto.documento_id, foto.video]);
  return url ? (
    <img src={url} alt={foto.nome} style={{ width: "100%", height: 150, objectFit: "cover", display: "block" }} />
  ) : (
    <Group justify="center" h={150} bg="gray.1">
      <Text c="dimmed">{foto.video ? "▶ Video" : "Foto"}</Text>
    </Group>
  );
}

/** Foto e video del lavoro (spec 04 §4.2-nonies): solo per l'ufficio, il cliente non li riceve mai. */
export function Foto({ preventivoId, barra }: { preventivoId: string; barra: HTMLElement | null }) {
  const qc = useQueryClient();
  const chiave = ["preventivi", "foto", preventivoId];
  const { data, error } = useQuery({ queryKey: chiave, queryFn: () => fotoPreventivo(preventivoId) });
  const spunta = useMutation({
    mutationFn: (d: { documento: string; spuntata: boolean }) => spuntaFoto(preventivoId, d.documento, d.spuntata),
    onSuccess: (r) => qc.setQueryData(chiave, r),
    onError: avvisaErrore,
  });
  const carica = useMutation({
    mutationFn: async (file: File[]) => {
      for (const f of file) await caricaFoto(preventivoId, f);
    },
    onSuccess: () => avvisaOk("Foto caricate"),
    onError: avvisaErrore,
    onSettled: () => qc.invalidateQueries({ queryKey: chiave }),
  });

  return (
    <>
      {barra &&
        createPortal(
          <FileButton multiple accept="image/*,video/*" onChange={(f) => f.length && carica.mutate(f)}>
            {(p) => (
              <Button {...p} loading={carica.isPending}>
                Aggiungi foto o video
              </Button>
            )}
          </FileButton>,
          barra,
        )}
      <Text size="xs" c="dimmed">
        Solo uso interno: il cliente non le riceve mai.
        {data && !data.unico && " Il cliente ha più preventivi: spunta le foto di questo."}
      </Text>
      {error && <Text c="red">{error.message}</Text>}
      {data && !data.foto.length && <Text c="dimmed">Nessuna foto.</Text>}
      <SimpleGrid cols={{ base: 2, sm: 4, lg: 7 }} spacing="xs">
        {data?.foto.map((f) => (
          <Paper key={f.documento_id} withBorder style={{ overflow: "hidden" }}>
            <Anchor component="button" type="button" w="100%" display="block" title="Apri" onClick={() => apri(f).catch(avvisaErrore)}>
              <Miniatura preventivoId={preventivoId} foto={f} />
            </Anchor>
            <div style={{ padding: 6 }}>
              {data.unico ? (
                <Text size="xs" truncate title={f.nome}>
                  {f.nome}
                </Text>
              ) : (
                <Tooltip label={f.nome}>
                  <Checkbox
                    size="xs"
                    label="Di questo preventivo"
                    checked={f.spuntata}
                    disabled={spunta.isPending}
                    onChange={(e) => spunta.mutate({ documento: f.documento_id, spuntata: e.currentTarget.checked })}
                  />
                </Tooltip>
              )}
              <Text size="xs" c="dimmed">
                {formattaDataOra(f.creato_il)}
              </Text>
              {f.provenienza && <Text size="xs">{f.provenienza}</Text>}
            </div>
          </Paper>
        ))}
      </SimpleGrid>
    </>
  );
}
