import { useState } from "react";
import { Alert, Button, FileInput, Group, Modal, SegmentedControl, Select, SimpleGrid, Stack, Text, TextInput } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ErroreApi } from "../../core/api";
import { formattaDataOra } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { registraAccettazione, timelineCliente, type MetodoFirma, type Versione } from "./api";
import { vuotoANull } from "./etichette";

/** "Registra accettazione" per email del cliente o PDF firmato dal cliente (spec 04 §4.6). */
export function Accettazione(props: { versione: Versione; soggettoId: string; aperto: boolean; onChiudi: () => void }) {
  const qc = useQueryClient();
  const [metodo, setMetodo] = useState<MetodoFirma>("pdf_firmato_cliente");
  const [nome, setNome] = useState("");
  const [cognome, setCognome] = useState("");
  const [recapito, setRecapito] = useState("");
  const [contattoId, setContattoId] = useState<string | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [daConfermare, setDaConfermare] = useState<string | null>(null);

  const { data: contatti = [] } = useQuery({
    queryKey: ["preventivi", "timeline-cliente", props.soggettoId],
    queryFn: () => timelineCliente(props.soggettoId),
    enabled: props.aperto,
  });
  const messaggi = contatti.filter((c) => (c.canale === "email" || c.canale === "whatsapp") && c.direzione !== "uscita");

  const registra = useMutation({
    mutationFn: (conferma: boolean) =>
      registraAccettazione(
        props.versione.id,
        {
          metodo,
          firmatario_nome: vuotoANull(nome),
          firmatario_cognome: vuotoANull(cognome),
          firmatario_recapito: vuotoANull(recapito),
          contatto_id: contattoId,
          conferma_fuori_validita: conferma,
        },
        file,
      ),
    onSuccess: () => {
      avvisaOk("Accettazione registrata: preventivo firmato");
      setDaConfermare(null);
      props.onChiudi();
      qc.invalidateQueries({ queryKey: ["preventivi"] });
    },
    onError: (e) => {
      // Versione superata o scaduta: il backend chiede conferma (409).
      if (e instanceof ErroreApi && e.stato === 409) setDaConfermare(e.message);
      else avvisaErrore(e);
    },
  });

  const manca = !file && !contattoId;

  return (
    <Modal opened={props.aperto} onClose={props.onChiudi} title="Registra accettazione del cliente" size="lg">
      <Stack>
        <SegmentedControl
          value={metodo}
          onChange={(v) => setMetodo(v as MetodoFirma)}
          data={[
            { value: "pdf_firmato_cliente", label: "PDF firmato dal cliente" },
            { value: "email_cliente", label: "Email del cliente" },
          ]}
        />
        <SimpleGrid cols={3}>
          <TextInput label="Nome di chi firma" value={nome} onChange={(e) => setNome(e.currentTarget.value)} />
          <TextInput label="Cognome" value={cognome} onChange={(e) => setCognome(e.currentTarget.value)} />
          <TextInput label="Email o telefono" value={recapito} onChange={(e) => setRecapito(e.currentTarget.value)} />
        </SimpleGrid>
        <Select
          label="Messaggio ricevuto (dalla timeline del cliente)"
          clearable
          placeholder={messaggi.length ? "Scegli il messaggio" : "Nessuna email o WhatsApp ricevuto"}
          data={messaggi.map((c) => ({ value: c.id, label: `${formattaDataOra(c.data_ora)} · ${c.oggetto || c.testo?.slice(0, 60) || c.canale}` }))}
          value={contattoId}
          onChange={setContattoId}
        />
        <FileInput
          label={metodo === "pdf_firmato_cliente" ? "PDF firmato (scansione o foto)" : "Email salvata (.eml) o altro file"}
          placeholder="Nessun file"
          clearable
          value={file}
          onChange={setFile}
        />
        <Text size="xs" c="dimmed">
          Serve almeno il messaggio ricevuto o il file. Il file del cliente si conserva così com'è.
        </Text>
        {daConfermare && (
          <Alert color="orange" title="Serve una conferma">
            {daConfermare}
            <Group mt="sm">
              <Button size="xs" color="orange" loading={registra.isPending} onClick={() => registra.mutate(true)}>
                Registra comunque
              </Button>
            </Group>
          </Alert>
        )}
        <Group justify="flex-end">
          <Button variant="default" onClick={props.onChiudi}>
            Annulla
          </Button>
          <Button disabled={manca} loading={registra.isPending && !daConfermare} onClick={() => registra.mutate(false)}>
            Registra accettazione
          </Button>
        </Group>
      </Stack>
    </Modal>
  );
}
