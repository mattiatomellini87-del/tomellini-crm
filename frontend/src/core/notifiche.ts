import { notifications } from "@mantine/notifications";

export const avvisaOk = (messaggio: string) => notifications.show({ color: "green", message: messaggio });

export const avvisaErrore = (e: unknown) =>
  notifications.show({ color: "red", title: "Operazione non riuscita", message: e instanceof Error ? e.message : String(e) });
