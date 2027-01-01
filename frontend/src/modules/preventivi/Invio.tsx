import { useState } from "react";
import { Alert, Button, Checkbox, Group, Modal, Select, Stack, Text, Textarea } from "@mantine/core";
import { DateInput } from "@mantine/dates";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { adessoInItalia, formattaDataOra, formattaTelefono } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { inviaVersione, type Cliente, type Destinatario, type Versione } from "./api";
import { vuotoANull } from "./etichette";

/** Primo invio della versione al cliente, o reinvio della stessa (spec 04 §4.5). */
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
  const [data, setData] = useState<string | null>(null);

  const reinvio = versione.stato === "inviata";
  const dataBase = versione.data_emissione ?? adessoInItalia().format("YYYY-MM-DD");
  const dataCambiata = reinvio && data !== null && data !== dataBase;
  const inCoda = versione.invii.find((i) => i.tipo === "preventivo" && i.stato === "in_coda");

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
      return inviaVersione(versione.id, {
        destinatari,
        messaggio: vuotoANull(messaggio),
        data_emissione: data,
      });
    },
    onSuccess: () => {
      avvisaOk(aMano ? "Consegna a mano registrata" : reinvio ? "Preventivo inviato di nuovo" : "Preventivo inviato");
      onChiudi();
      qc.invalidateQueries({ queryKey: ["preventivi"] });
    },
    onError: avvisaErrore,
  });

  const nessunCanale = !aMano && !(conEmail && emailId) && !(conWhatsapp && cellId);

  return (
    <Modal opened={aperto} onClose={onChiudi} title={`Invia ${reinvio ? "di nuovo " : ""}la versione ${versione.numero}`} size="lg">
      <Stack>
        {inCoda && (
          <Alert color="orange" variant="light">
            L'invio del {formattaDataOra(inCoda.data_ora)} a {inCoda.destinatario} è ancora in coda e il CRM sta già riprovando da solo: se invii di
            nuovo, il cliente potrebbe riceverlo due volte.
          </Alert>
        )}
        <DateInput
          label="Data del preventivo"
          description="La scadenza è a 30 giorni da questa data, se non l'hai messa a mano"
          valueFormat="DD/MM/YYYY"
          value={data ?? dataBase}
          onChange={setData}
        />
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
              description="Se lo lasci vuoto si usa il testo modello predefinito, altrimenti quello del layout scelto"
              autosize
              minRows={2}
              value={messaggio}
              onChange={(e) => setMessaggio(e.currentTarget.value)}
            />
          </>
        )}
        <Alert color="yellow" variant="light">
          {!reinvio
            ? "Dopo l'invio questa versione non si potrà più modificare: per cambiarla si crea una nuova versione."
            : dataCambiata
              ? "Si crea un PDF nuovo con la data scelta e gli stessi prezzi. Quello di prima resta salvato."
              : "Parte lo stesso PDF, con la stessa data e la stessa scadenza."}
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
            {aMano ? "Registra consegna" : reinvio ? "Invia di nuovo" : "Invia"}
          </Button>
        </Group>
      </Stack>
    </Modal>
  );
}
