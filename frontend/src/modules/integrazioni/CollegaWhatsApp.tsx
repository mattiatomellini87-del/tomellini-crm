import { useEffect, useRef, useState } from "react";
import { Alert, Button, Code, List, Loader, Text, Title } from "@mantine/core";
import { useMutation, useQuery } from "@tanstack/react-query";
import { avvisaErrore } from "../../core/notifiche";
import { Pagina } from "../../core/Pagina";
import { completaCollegamento, statoCollegamento, type EsitoCollegamento } from "./api";

// SDK JavaScript di Meta, caricato solo in questa pagina.
interface RispostaLogin {
  authResponse?: { code?: string } | null;
}
interface SdkMeta {
  init: (opzioni: Record<string, unknown>) => void;
  login: (cb: (r: RispostaLogin) => void, opzioni: Record<string, unknown>) => void;
}
declare global {
  interface Window {
    FB?: SdkMeta;
    fbAsyncInit?: () => void;
  }
}

function caricaSdk(appId: string, versione: string): Promise<SdkMeta> {
  return new Promise((risolvi, rifiuta) => {
    if (window.FB) {
      window.FB.init({ appId, autoLogAppEvents: true, xfbml: false, version: versione });
      return risolvi(window.FB);
    }
    window.fbAsyncInit = () => {
      window.FB!.init({ appId, autoLogAppEvents: true, xfbml: false, version: versione });
      risolvi(window.FB!);
    };
    const s = document.createElement("script");
    s.src = "https://connect.facebook.net/it_IT/sdk.js";
    s.async = true;
    s.crossOrigin = "anonymous";
    s.onerror = () => rifiuta(new Error("Impossibile caricare la procedura di Meta"));
    document.body.appendChild(s);
  });
}

/** Collegamento del numero WhatsApp dell'app al CRM (coexistence). Solo Amministratore, specifica 07 §4.3. */
export function CollegaWhatsApp() {
  const { data: stato, isLoading } = useQuery({ queryKey: ["integrazioni", "collegamento"], queryFn: statoCollegamento });
  const [esito, setEsito] = useState<EsitoCollegamento | null>(null);
  const [inCorso, setInCorso] = useState(false);
  const ids = useRef<{ waba_id?: string; numero_id?: string }>({});

  // Meta comunica gli id dell'account e del numero con un messaggio della finestra della procedura.
  useEffect(() => {
    const ascolta = (e: MessageEvent) => {
      if (!e.origin.endsWith("facebook.com")) return;
      try {
        const dati = typeof e.data === "string" ? JSON.parse(e.data) : e.data;
        if (dati?.type === "WA_EMBEDDED_SIGNUP" && dati.data) {
          ids.current = { waba_id: dati.data.waba_id, numero_id: dati.data.phone_number_id };
        }
      } catch {
        // messaggi di Meta non legati alla procedura
      }
    };
    window.addEventListener("message", ascolta);
    return () => window.removeEventListener("message", ascolta);
  }, []);

  const completa = useMutation({
    mutationFn: completaCollegamento,
    onSuccess: setEsito,
    onError: avvisaErrore,
    onSettled: () => setInCorso(false),
  });

  const avvia = async () => {
    if (!stato?.app_id || !stato.config_id) return;
    setInCorso(true);
    setEsito(null);
    try {
      const fb = await caricaSdk(stato.app_id, stato.versione_api);
      fb.login(
        (r) => {
          const codice = r.authResponse?.code;
          const { waba_id, numero_id } = ids.current;
          if (!codice || !waba_id || !numero_id) {
            setInCorso(false);
            avvisaErrore(new Error("Procedura di Meta interrotta o non completata"));
            return;
          }
          completa.mutate({ codice, waba_id, numero_id });
        },
        {
          config_id: stato.config_id,
          response_type: "code",
          override_default_response_type: true,
          // Embedded Signup v4: prodotti e permessi stanno nella configurazione su Meta (config_id).
          extras: { setup: {}, featureType: "whatsapp_business_app_onboarding" },
        },
      );
    } catch (e) {
      setInCorso(false);
      avvisaErrore(e);
    }
  };

  if (isLoading || !stato) return <Loader />;

  return (
    <Pagina
      titolo={<Title order={2}>Collega WhatsApp</Title>}
      azioni={
        stato.pronto_per_collegare && (
          <Button onClick={avvia} loading={inCorso}>
            Avvia la procedura di Meta
          </Button>
        )
      }
    >
      <Text size="sm">
        Il numero resta anche sull'app WhatsApp Business del telefono. Tieni il telefono a portata di mano: Meta chiede di confermare
        dall'app.
      </Text>

      {stato.attivo ? (
        <Alert color="green" title="WhatsApp attivo nel CRM">
          Numero collegato: <Code>{stato.numero_id}</Code>
        </Alert>
      ) : (
        <Alert color="gray" title="WhatsApp non ancora attivo nel CRM">
          Dopo il collegamento copia su Railway l'id del numero in <Code>INT_WA_NUMERO_ID</Code> e il token permanente in{" "}
          <Code>INT_WA_TOKEN</Code>.
        </Alert>
      )}

      {!stato.pronto_per_collegare && (
        <Alert color="yellow" title="Mancano le impostazioni su Railway">
          Servono <Code>INT_WA_APP_ID</Code>, <Code>INT_WA_CONFIG_ID</Code> e <Code>INT_WA_APP_SECRET</Code>.
        </Alert>
      )}

      {esito && (
        <Alert color={esito.errori.length ? "yellow" : "green"} title="Collegamento completato">
          <List size="sm">
            <List.Item>
              Id del numero (da copiare in <Code>INT_WA_NUMERO_ID</Code>): <Code>{esito.numero_id}</Code>
            </List.Item>
            <List.Item>
              Id dell'account WhatsApp: <Code>{esito.waba_id}</Code>
            </List.Item>
            <List.Item>Iscrizione ai messaggi: {esito.iscrizione ? "fatta" : "non riuscita"}</List.Item>
            <List.Item>Sincronizzazione dei contatti dell'app: {esito.sincronizzazione_contatti ? "avviata" : "non riuscita"}</List.Item>
            {esito.errori.map((e) => (
              <List.Item key={e}>{e}</List.Item>
            ))}
          </List>
        </Alert>
      )}
    </Pagina>
  );
}
