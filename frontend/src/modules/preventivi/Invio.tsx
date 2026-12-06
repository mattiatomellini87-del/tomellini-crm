import { useState } from "react";
import { Alert, Button, Checkbox, Group, Modal, Select, Stack, Text, TextInput, Textarea } from "@mantine/core";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { formattaTelefono } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { inviaVersione, type Cliente, type Destinatario, type Versione } from "./api";
import { vuotoANull } from "./etichette";

/** Invio della versione al cliente (spec 04 §4.5) con richiesta di firma via WhatsApp (§4.6). */
export function Invio({ versione, cliente, aperto, onChiudi }: { versione: Versione; cliente: Cliente; aperto: boolean; onChiudi: () => void }) {
  const qc = useQueryClient();
  const email = cliente.recapiti.filter((r) => r.tipo === "email");
  const cellulari = cliente.recapiti.filter((r) => r.tipo !== "email");
  const principale = <T extends { principale: boolean }>(l: T[]) => l.find((r) => r.principale) ?? l[0];

  const [conEmail, setConEmail] = useState(email.length > 0);
  const [emailId, setEmailId] = useState<string | null>(principale(email)?.id ?? null);
  const [conWhatsapp, setConWhatsapp] = useState(cellulari.some((r) => r.whatsapp));
  const [cellId, setCellId] = useState<string | null>((cellulari.find((r) => r.whatsapp) ?? principale(cellulari))?.id ?? null);
  const [aMano, setAMano] = useState(false);
  const [messaggio, setMessaggio] = useState("");
  const [firma, setFirma] = useState(true);
  const [firmatario, setFirmatario] = useState(cliente.denominazione);

  const cell = cellulari.find((r) => r.id === cellId);

  const invia = useMutation({
    mutationFn: () => {
      const destinatari: Destinatario[] = [];
      if (aMano) destinatari.push({ canale: "a_mano", destinatario: null, recapito_id: null });
      else {
        const e = email.find((r) => r.id === emailId);
        if (conEmail && e) destinatari.push({ canale: "email", destinatario: e.valore, recapito_id: e.id });
        if (conWhatsapp && cell) destinatari.push({ canale: "whatsapp", destinatario: cell.valore, recapito_id: cell.id });
      }
      const conFirma = !aMano && firma && cell;
      return inviaVersione(versione.id, {
        destinatari,
        messaggio: vuotoANull(messaggio),
        firmatario_nome: conFirma ? vuotoANull(firmatario) : null,
        firmatario_cellulare: conFirma ? cell.valore : null,
      });
    },
    onSuccess: () => {
      avvisaOk(aMano ? "Consegna a mano registrata" : "Preventivo inviato");
      onChiudi();
      qc.invalidateQueries({ queryKey: ["preventivi"] });
    },
    onError: avvisaErrore,
  });

  const nessunCanale = !aMano && !(conEmail && emailId) && !(conWhatsapp && cellId);

  return (
    <Modal opened={aperto} onClose={onChiudi} title={`Invia la versione ${versione.numero}`} size="lg">
      <Stack>
        <Checkbox label="Consegnato a mano (non si spedisce nulla)" checked={aMano} onChange={(e) => setAMano(e.currentTarget.checked)} />
        {!aMano && (
          <>
            <Group align="flex-end">
              <Checkbox label="Email" checked={conEmail} disabled={!email.length} onChange={(e) => setConEmail(e.currentTarget.checked)} w={110} />
              <Select
                style={{ flex: 1 }}
                disabled={!conEmail}
                placeholder={email.length ? undefined : "Il cliente non ha email"}
                data={email.map((r) => ({ value: r.id, label: r.valore }))}
                value={emailId}
                onChange={setEmailId}
              />
            </Group>
            <Group align="flex-end">
              <Checkbox label="WhatsApp" checked={conWhatsapp} disabled={!cellulari.length} onChange={(e) => setConWhatsapp(e.currentTarget.checked)} w={110} />
              <Select
                style={{ flex: 1 }}
                disabled={!conWhatsapp}
                placeholder={cellulari.length ? undefined : "Il cliente non ha numeri"}
                data={cellulari.map((r) => ({ value: r.id, label: `${formattaTelefono(r.valore)}${r.whatsapp ? " (WhatsApp)" : ""}` }))}
                value={cellId}
                onChange={setCellId}
              />
            </Group>
            <Textarea
              label="Messaggio"
              description="Se lo lasci vuoto si usa il testo modello predefinito"
              autosize
              minRows={2}
              value={messaggio}
              onChange={(e) => setMessaggio(e.currentTarget.value)}
            />
            <Checkbox
              label="Chiedi la firma con codice WhatsApp"
              checked={firma && !!cell}
              disabled={!cell}
              onChange={(e) => setFirma(e.currentTarget.checked)}
            />
            {firma && cell && (
              <TextInput
                label="Nome del firmatario"
                description={`Il codice arriva su WhatsApp al ${formattaTelefono(cell.valore)}`}
                value={firmatario}
                onChange={(e) => setFirmatario(e.currentTarget.value)}
              />
            )}
          </>
        )}
        <Alert color="yellow" variant="light">
          Dopo l'invio questa versione non si potrà più modificare: per cambiarla si crea una nuova versione.
        </Alert>
        {nessunCanale && (
          <Text size="sm" c="red">
            Scegli almeno un canale.
          </Text>
        )}
        <Group justify="flex-end">
          <Button variant="default" onClick={onChiudi}>
            Annulla
          </Button>
          <Button disabled={nessunCanale} loading={invia.isPending} onClick={() => invia.mutate()}>
            {aMano ? "Registra consegna" : "Invia"}
          </Button>
        </Group>
      </Stack>
    </Modal>
  );
}
