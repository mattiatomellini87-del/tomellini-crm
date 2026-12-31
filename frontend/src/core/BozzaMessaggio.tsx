import { useState, type ReactNode } from "react";
import { Alert, Badge, Button, Group, Paper, Stack, Text, Textarea } from "@mantine/core";
import { formattaTelefono } from "./formati";
import { avvisaOk } from "./notifiche";

const collegamento = (canale: "whatsapp" | "email", destinatario: string, testo: string, oggetto?: string | null) =>
  canale === "whatsapp"
    ? `https://wa.me/${destinatario.replace(/\D/g, "")}?text=${encodeURIComponent(testo)}`
    : `mailto:${destinatario}?subject=${encodeURIComponent(oggetto ?? "")}&body=${encodeURIComponent(testo.replace(/\n/g, "\r\n"))}`;

/** Testo preparato dal CRM e inviato da una persona (Mattia, 31/12/2026): si corregge, si apre WhatsApp o la posta con il
 *  testo già scritto e poi si segna come inviato, perché il CRM non vede cosa succede nell'altra app.
 *  Chi la usa metta il testo nella `key`: se il CRM prepara un testo nuovo, il riquadro riparte da quello. */
export function BozzaMessaggio({
  titolo,
  tipo,
  canale,
  destinatario,
  oggetto,
  testo: iniziale,
  occupato,
  onInviato,
  onSalta,
}: {
  titolo?: ReactNode;
  tipo: string;
  canale: "whatsapp" | "email" | null;
  destinatario: string | null;
  oggetto?: string | null;
  testo: string;
  occupato?: boolean;
  onInviato: (testo: string) => void;
  onSalta: () => void;
}) {
  const [testo, setTesto] = useState(iniziale);
  const [aperto, setAperto] = useState(false);
  const vuoto = !testo.trim();
  const copia = () =>
    navigator.clipboard.writeText(testo).then(() => {
      avvisaOk("Testo copiato");
      setAperto(true);
    });
  return (
    <Paper withBorder p="sm">
      <Stack gap={8}>
        <Group justify="space-between" gap={8}>
          <Group gap={8}>
            {titolo}
            <Badge variant="light" color="orange">
              {tipo}
            </Badge>
          </Group>
          {canale && destinatario && (
            <Text size="xs" c="dimmed">
              {canale === "whatsapp" ? `WhatsApp ${formattaTelefono(destinatario)}` : destinatario}
            </Text>
          )}
        </Group>
        <Textarea aria-label="Testo del messaggio" autosize minRows={3} maxRows={14} maxLength={4000} value={testo} onChange={(e) => setTesto(e.currentTarget.value)} />
        {!(canale && destinatario) && (
          <Alert color="orange" p="xs">
            Il cliente non ha un cellulare né un'email: aggiungili in Anagrafiche, oppure copia il testo.
          </Alert>
        )}
        <Group gap={8}>
          {canale && destinatario && (
            <Button
              component="a"
              href={vuoto ? undefined : collegamento(canale, destinatario, testo, oggetto)}
              target={canale === "whatsapp" ? "_blank" : undefined}
              rel="noreferrer"
              data-disabled={vuoto || undefined}
              variant={aperto ? "default" : "filled"}
              onClick={() => setAperto(!vuoto)}
            >
              {canale === "whatsapp" ? "Apri WhatsApp" : "Apri la posta"}
            </Button>
          )}
          <Button variant="default" disabled={vuoto} onClick={copia}>
            Copia il testo
          </Button>
          <Button variant={aperto ? "filled" : "default"} color={aperto ? "green" : undefined} disabled={vuoto} loading={occupato} onClick={() => onInviato(testo)}>
            L'ho inviato
          </Button>
          <Button variant="subtle" color="gray" disabled={occupato} onClick={onSalta}>
            Salta
          </Button>
        </Group>
      </Stack>
    </Paper>
  );
}
