import { useState } from "react";
import { Badge, Button, Group, SegmentedControl, Select, SimpleGrid, Stack, Text, TextInput } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { confermaScheda, rifiutaScheda, schedaProposta, type DatiScheda, type SchedaProposta as Proposta } from "./api";

const RUOLI = [
  { value: "potenziale", label: "Potenziale" },
  { value: "cliente", label: "Cliente" },
  { value: "fornitore", label: "Fornitore" },
  { value: "progettista", label: "Progettista" },
  { value: "altro", label: "Altro" },
];
const CAMPI: [keyof DatiScheda, string][] = [
  ["ditta", "Ditta"],
  ["nome", "Nome"],
  ["cognome", "Cognome"],
  ["telefono", "Telefono"],
  ["email", "Email"],
];

/** Scheda di chi ha scritto, già compilata dall'IA e da confermare (spec 08 §4.5). Sta in "da abbinare". */
export function SchedaProposta({ mittente, suggerito }: { mittente: string; suggerito: boolean }) {
  const { data } = useQuery({
    queryKey: ["agenti_ia", "scheda-proposta", mittente],
    queryFn: () => schedaProposta(mittente),
    refetchInterval: 15_000,
    retry: false,
  });
  return data ? <Modulo key={data.esecuzione_id} proposta={data} mittente={mittente} suggerito={suggerito} /> : null;
}

function Modulo({ proposta, mittente, suggerito }: { proposta: Proposta; mittente: string; suggerito: boolean }) {
  const qc = useQueryClient();
  const [dati, setDati] = useState(proposta.dati);
  const [tipo, setTipo] = useState(proposta.dati.ditta ? "azienda" : "privato");
  const [correggi, setCorreggi] = useState(false);
  const [nuova, setNuova] = useState(false);
  const aggiorna = () => {
    qc.invalidateQueries({ queryKey: ["agenti_ia", "scheda-proposta"] });
    qc.invalidateQueries({ queryKey: ["anagrafiche"] });
  };

  const azienda = tipo === "azienda";
  const daWhatsApp = mittente.startsWith("+");
  // Il recapito da cui scrive si salva sempre: nel modulo sta solo l'altro.
  const campi = CAMPI.filter(([c]) => (c !== "ditta" || azienda) && c !== (daWhatsApp ? "telefono" : "email"));
  const completa = azienda ? Boolean(dati.ditta?.trim()) : Boolean(dati.nome?.trim() || dati.cognome?.trim());

  const crea = useMutation({
    mutationFn: () => confermaScheda(proposta.esecuzione_id, { ...dati, ditta: azienda ? dati.ditta : null, persona_nuova: nuova }),
    onSuccess: (e) => {
      if (e.soggetto_id) avvisaOk("Scheda creata");
      aggiorna();
    },
    onError: avvisaErrore,
  });
  const no = useMutation({ mutationFn: () => rifiutaScheda(proposta.esecuzione_id), onSuccess: aggiorna, onError: avvisaErrore });

  if (suggerito && !nuova)
    return (
      <Group px="md" py={6} justify="flex-end">
        <Button variant="default" onClick={() => setNuova(true)}>
          No, è una persona nuova
        </Button>
      </Group>
    );

  const controlla = (c: string) => proposta.da_controllare.includes(c) && dati[c as keyof DatiScheda] === proposta.dati[c as keyof DatiScheda];
  const avviso = (c: string) =>
    controlla(c) ? (
      <Badge component="span" color="orange" variant="light" size="sm" ml={6}>
        Da controllare
      </Badge>
    ) : null;

  return (
    <Stack gap="xs" px="md" py="sm" style={{ borderBottom: "1px solid var(--mantine-color-default-border)" }}>
      <Group justify="space-between" gap="xs">
        <Text fw={600}>Scheda proposta</Text>
        {correggi && (
          <SegmentedControl
            aria-label="Tipo"
            data={[
              { value: "privato", label: "Privato" },
              { value: "azienda", label: "Azienda" },
            ]}
            value={tipo}
            onChange={setTipo}
          />
        )}
      </Group>
      {correggi ? (
        <SimpleGrid cols={{ base: 1, xs: 2 }} spacing="xs">
          {campi.map(([c, etichetta]) => (
            <TextInput
              key={c}
              label={<>{etichetta}{avviso(c)}</>}
              value={dati[c] ?? ""}
              onChange={(e) => {
                const valore = e.currentTarget.value;
                setDati((d) => ({ ...d, [c]: valore || null }));
              }}
            />
          ))}
          <Select
            label={<>Ruolo{avviso("ruolo")}</>}
            clearable
            data={RUOLI}
            value={dati.ruolo}
            onChange={(v) => setDati((d) => ({ ...d, ruolo: v }))}
          />
        </SimpleGrid>
      ) : (
        <Group gap="lg" align="flex-start">
          <Dato nome="Tipo" valore={azienda ? "Azienda" : "Privato"} />
          {campi.map(([c, etichetta]) =>
            dati[c] || controlla(c) ? <Dato key={c} nome={etichetta} valore={dati[c] || "manca"} avviso={avviso(c)} /> : null,
          )}
          {dati.ruolo && <Dato nome="Ruolo" valore={RUOLI.find((r) => r.value === dati.ruolo)?.label ?? dati.ruolo} avviso={avviso("ruolo")} />}
        </Group>
      )}
      <Group gap="xs">
        <Button loading={crea.isPending} disabled={!completa || no.isPending} onClick={() => crea.mutate()}>
          Crea scheda
        </Button>
        {!correggi && (
          <Button variant="default" onClick={() => setCorreggi(true)}>
            Correggi
          </Button>
        )}
        <Button variant="default" loading={no.isPending} disabled={crea.isPending} onClick={() => (suggerito ? setNuova(false) : no.mutate())}>
          {suggerito ? "Annulla" : "No"}
        </Button>
      </Group>
    </Stack>
  );
}

function Dato({ nome, valore, avviso }: { nome: string; valore: string; avviso?: React.ReactNode }) {
  return (
    <div>
      <Text size="xs" c="dimmed">
        {nome}
        {avviso}
      </Text>
      <Text size="sm">{valore}</Text>
    </div>
  );
}
