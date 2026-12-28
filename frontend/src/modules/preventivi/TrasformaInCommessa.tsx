import { useState } from "react";
import { Alert, Button, Group, Modal, Stack, Text } from "@mantine/core";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { ErroreApi } from "../../core/api";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { trasformaInCommessa, type Versione } from "./api";

/** "Trasforma in commessa" senza firma né file (Mattia, 28/12/2026): nascono la commessa e il suo cantiere. */
export function TrasformaInCommessa({ versione, preventivoId, aperto, onChiudi }: { versione: Versione; preventivoId: string; aperto: boolean; onChiudi: () => void }) {
  const qc = useQueryClient();
  const naviga = useNavigate();
  const [daConfermare, setDaConfermare] = useState<string | null>(null);
  const trasforma = useMutation({
    mutationFn: () => trasformaInCommessa(versione.id, daConfermare !== null),
    onSuccess: () => {
      avvisaOk("Preventivo accettato: commessa e cantiere in arrivo");
      qc.invalidateQueries({ queryKey: ["preventivi"] });
      onChiudi();
      naviga(`/commesse?preventivo=${preventivoId}`);
    },
    onError: (e) => {
      if (e instanceof ErroreApi && e.stato === 409) setDaConfermare(e.message);
      else avvisaErrore(e);
    },
  });
  return (
    <Modal opened={aperto} onClose={onChiudi} title="Trasformare in commessa?" size={560}>
      <Stack gap="xs">
        <Text size="sm">
          La versione <b>rev.{versione.numero}</b> diventa <b>accettata</b>, con la nota "confermato dall'ufficio", il tuo nome e la data. Non servono né la
          firma né il file: se arrivano dopo, li carichi nei Documenti della commessa.
        </Text>
        {versione.stato === "bozza" && (
          <Text size="sm">Non è ancora stata inviata: si blocca come al primo invio, così il contenuto non cambia più.</Text>
        )}
        <Text size="sm">
          Si crea la <b>commessa</b> e si apre il suo <b>cantiere</b>, da pianificare.
        </Text>
        {daConfermare && (
          <Alert color="orange" p="xs">
            {daConfermare}
          </Alert>
        )}
        <Group justify="flex-end">
          <Button variant="default" onClick={onChiudi}>
            Annulla
          </Button>
          <Button color="green" loading={trasforma.isPending} onClick={() => trasforma.mutate()}>
            {daConfermare ? "Conferma e trasforma" : "Trasforma in commessa"}
          </Button>
        </Group>
      </Stack>
    </Modal>
  );
}
