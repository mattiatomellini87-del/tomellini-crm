import { useState } from "react";
import { Anchor, Badge, Button, Checkbox, Group, Modal, Paper, Select, Stack, Text, TextInput, Textarea, Title } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { archiviaTesto, creaTesto, modificaTesto, testiModello, type TestoModello, type TipoTesto } from "./api";
import { TIPI_TESTO, opzioni } from "./etichette";

type Bozza = { id: string | null; nome: string; tipo: TipoTesto; testo: string; predefinito: boolean };

/** Testi modello per introduzione, condizioni, pagamento e messaggi (spec 04 §4.2). Solo Amministratore e Ufficio. */
export function TestiModello() {
  const qc = useQueryClient();
  const { data: testi = [] } = useQuery({ queryKey: ["preventivi", "testi"], queryFn: () => testiModello() });
  const [bozza, setBozza] = useState<Bozza | null>(null);
  const aggiorna = () => qc.invalidateQueries({ queryKey: ["preventivi", "testi"] });

  const salva = useMutation({
    mutationFn: (b: Bozza) =>
      b.id ? modificaTesto(b.id, { nome: b.nome, testo: b.testo, predefinito: b.predefinito }) : creaTesto({ nome: b.nome, tipo: b.tipo, testo: b.testo, predefinito: b.predefinito }),
    onSuccess: () => {
      avvisaOk("Testo salvato");
      setBozza(null);
      aggiorna();
    },
    onError: avvisaErrore,
  });
  const archivia = useMutation({
    mutationFn: archiviaTesto,
    onSuccess: () => {
      avvisaOk("Testo archiviato");
      setBozza(null);
      aggiorna();
    },
    onError: avvisaErrore,
  });

  const attivi = testi.filter((t) => t.stato !== "archiviato");
  const apri = (t: TestoModello) => setBozza({ id: t.id, nome: t.nome, tipo: t.tipo, testo: t.testo, predefinito: t.predefinito });

  return (
    <>
      <Anchor component={Link} to="/preventivi" size="sm">
        ‹ Preventivi
      </Anchor>
      <Group justify="space-between" mt="xs" mb="md">
        <Title order={2}>Testi modello</Title>
        <Button onClick={() => setBozza({ id: null, nome: "", tipo: "condizioni", testo: "", predefinito: false })}>Nuovo testo</Button>
      </Group>
      <Stack>
        {(Object.keys(TIPI_TESTO) as TipoTesto[]).map((tipo) => (
          <Paper key={tipo} withBorder p="md">
            <Title order={4} mb="xs">
              {TIPI_TESTO[tipo]}
            </Title>
            {!attivi.some((t) => t.tipo === tipo) && (
              <Text size="sm" c="dimmed">
                Nessun testo.
              </Text>
            )}
            <Stack gap="xs">
              {attivi
                .filter((t) => t.tipo === tipo)
                .map((t) => (
                  <Paper key={t.id} p="xs" withBorder style={{ cursor: "pointer" }} onClick={() => apri(t)}>
                    <Group gap="xs">
                      <Text fw={600} size="sm">
                        {t.nome}
                      </Text>
                      {t.predefinito && (
                        <Badge size="xs" variant="light">
                          predefinito
                        </Badge>
                      )}
                    </Group>
                    <Text size="sm" c="dimmed" lineClamp={2}>
                      {t.testo}
                    </Text>
                  </Paper>
                ))}
            </Stack>
          </Paper>
        ))}
      </Stack>

      <Modal opened={bozza !== null} onClose={() => setBozza(null)} title={bozza?.id ? "Modifica testo" : "Nuovo testo"} size="lg">
        {bozza && (
          <Stack>
            <TextInput label="Nome" required value={bozza.nome} onChange={(e) => setBozza({ ...bozza, nome: e.currentTarget.value })} />
            <Select
              label="Tipo"
              allowDeselect={false}
              disabled={!!bozza.id}
              data={opzioni(TIPI_TESTO)}
              value={bozza.tipo}
              onChange={(v) => v && setBozza({ ...bozza, tipo: v as TipoTesto })}
            />
            <Textarea label="Testo" required autosize minRows={5} value={bozza.testo} onChange={(e) => setBozza({ ...bozza, testo: e.currentTarget.value })} />
            <Checkbox
              label="Predefinito (proposto nei nuovi preventivi)"
              checked={bozza.predefinito}
              onChange={(e) => setBozza({ ...bozza, predefinito: e.currentTarget.checked })}
            />
            <Group justify="space-between">
              {bozza.id ? (
                <Button variant="subtle" color="gray" loading={archivia.isPending} onClick={() => archivia.mutate(bozza.id!)}>
                  Archivia
                </Button>
              ) : (
                <span />
              )}
              <Button disabled={!bozza.nome.trim() || !bozza.testo.trim()} loading={salva.isPending} onClick={() => salva.mutate(bozza)}>
                Salva
              </Button>
            </Group>
          </Stack>
        )}
      </Modal>
    </>
  );
}
