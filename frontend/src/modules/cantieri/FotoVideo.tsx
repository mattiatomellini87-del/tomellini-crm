import { useRef, useState } from "react";
import { Alert, Badge, Button, Card, Group, Radio, SegmentedControl, Select, Stack, Text, Title } from "@mantine/core";
import { useDebouncedValue } from "@mantine/hooks";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { cercaClienti, elencoCantieri, salvaFoto, type Cantiere } from "./api";
import { nuovoId, numero } from "./etichette";
import { distanza, posizioneAdesso, posizioneNellaFoto, type Punto } from "./posizione";
import classi from "./cantieri.module.css";

type Fase = "prima" | "durante" | "dopo";
const RAGGIO_MINIMO = 300;

function vicini(cantieri: Cantiere[], p: Punto | null) {
  if (!p) return [];
  return cantieri
    .filter((c) => c.lat !== null && c.lng !== null)
    .map((c) => ({ c, metri: Math.round(distanza(p, { lat: Number(c.lat), lng: Number(c.lng) })) }))
    .filter((x) => x.metri <= Math.max(x.c.raggio_m, RAGGIO_MINIMO))
    .sort((a, b) => a.metri - b.metri);
}

/** Foto e video dal telefono (ufficio e amministratore). La posizione resta sul telefono: al server va solo la scelta. */
export function FotoVideo() {
  const coda = useQueryClient();
  const scatta = useRef<HTMLInputElement>(null);
  const video = useRef<HTMLInputElement>(null);
  const galleria = useRef<HTMLInputElement>(null);
  const attesa = useRef<Promise<Punto | null> | null>(null);
  const [file, setFile] = useState<File[]>([]);
  const [punto, setPunto] = useState<Punto | null | undefined>(undefined);
  const [scelta, setScelta] = useState<string | null>(null);
  const [cliente, setCliente] = useState<string | null>(null);
  const [fase, setFase] = useState<Fase>("durante");
  const [testo, setTesto] = useState("");
  const [cercato] = useDebouncedValue(testo.trim(), 300);
  const [invio, setInvio] = useState(false);
  const { data: cantieri = [] } = useQuery({ queryKey: ["cantieri", "elenco", "aperto"], queryFn: () => elencoCantieri({ stato: "aperto" }) });
  const { data: clienti = [] } = useQuery({ queryKey: ["cantieri", "clienti", cercato], queryFn: () => cercaClienti(cercato), enabled: cercato.length >= 2 });
  const proposti = vicini(cantieri, punto ?? null);

  const apri = (input: HTMLInputElement | null, conPosizione: boolean) => {
    attesa.current = conPosizione ? posizioneAdesso() : null;
    input?.click();
  };
  const scelti = async (lista: FileList | null) => {
    if (!lista?.length) return;
    const elenco = Array.from(lista);
    setFile(elenco);
    setPunto(undefined);
    const p = (await attesa.current) ?? (await posizioneNellaFoto(elenco[0]));
    attesa.current = null;
    setPunto(p);
    const v = vicini(cantieri, p);
    setScelta(v.length === 1 ? v[0].c.id : null);
    setCliente(null);
  };
  const invia = async (piuTardi = false) => {
    setInvio(true);
    try {
      const scattata = new Date().toISOString();
      for (const f of file)
        await salvaFoto(
          f,
          piuTardi
            ? { id: nuovoId(), piu_tardi: true, scattata_il: scattata, lat: punto ? punto.lat.toFixed(6) : null, lng: punto ? punto.lng.toFixed(6) : null }
            : scelta
              ? { id: nuovoId(), can_can_id: scelta, fase, scattata_il: scattata }
              : { id: nuovoId(), ana_sog_id: cliente, scattata_il: scattata },
        );
      avvisaOk(piuTardi ? "Messa in Da collegare: la sistemi dopo" : file.length > 1 ? `${file.length} file salvati` : "Salvato");
      setFile([]);
      coda.invalidateQueries({ queryKey: ["cantieri", "diario"] });
    } catch (e) {
      avvisaErrore(e);
    } finally {
      setInvio(false);
    }
  };

  return (
    <Stack className={classi.telefono} gap="sm" p="xs">
      <Group justify="space-between">
        <Title order={3}>Foto e video</Title>
        <Button component={Link} to="/commesse/foto-da-collegare" variant="subtle" size="xs">
          Da collegare
        </Button>
      </Group>
      <Text size="xs" c="dimmed">
        Solo per uso interno: il cliente non vede mai foto e video.
      </Text>
      <Group grow>
        <Button size="lg" onClick={() => apri(scatta.current, true)}>
          Scatta
        </Button>
        <Button size="lg" onClick={() => apri(video.current, true)}>
          Video
        </Button>
        <Button size="lg" variant="default" onClick={() => apri(galleria.current, false)}>
          Galleria
        </Button>
      </Group>
      <input ref={scatta} type="file" accept="image/*" capture="environment" hidden onChange={(e) => scelti(e.currentTarget.files)} />
      <input ref={video} type="file" accept="video/*" capture="environment" hidden onChange={(e) => scelti(e.currentTarget.files)} />
      <input ref={galleria} type="file" accept="image/*,video/*" multiple hidden onChange={(e) => scelti(e.currentTarget.files)} />

      {file.length > 0 && (
        <Card withBorder padding="sm">
          <Stack gap="sm">
            <Text fw={600}>
              {file.length === 1 ? file[0].name : `${file.length} file`}{" "}
              {punto === undefined && (
                <Badge variant="light" color="gray">
                  cerco la posizione…
                </Badge>
              )}
            </Text>
            {punto !== undefined && proposti.length > 0 && (
              <Radio.Group label="Cantiere qui vicino" value={scelta} onChange={setScelta}>
                <Stack gap={6} mt={4}>
                  {proposti.map(({ c, metri }) => (
                    <Radio key={c.id} value={c.id} label={`${numero(c)} · ${c.nome} (${metri} m)`} />
                  ))}
                </Stack>
              </Radio.Group>
            )}
            {punto !== undefined && proposti.length === 0 && (
              <Alert color="orange" p="xs">
                {punto ? "Nessun cantiere aperto qui vicino." : "Posizione non disponibile."} Scegli il cantiere o il cliente.
              </Alert>
            )}
            <Select
              label="Altro cantiere"
              searchable
              clearable
              data={cantieri.map((c) => ({ value: c.id, label: `${numero(c)} · ${c.nome}` }))}
              value={proposti.some((x) => x.c.id === scelta) ? null : scelta}
              onChange={(v) => {
                setScelta(v);
                if (v) setCliente(null);
              }}
            />
            {scelta ? (
              <SegmentedControl
                fullWidth
                value={fase}
                onChange={(v) => setFase(v as Fase)}
                data={[
                  { value: "prima", label: "Prima" },
                  { value: "durante", label: "Durante" },
                  { value: "dopo", label: "Dopo" },
                ]}
              />
            ) : (
              <Select
                label="Oppure cliente (va nella sua scheda)"
                searchable
                clearable
                placeholder="Scrivi almeno 2 lettere"
                searchValue={testo}
                onSearchChange={setTesto}
                filter={({ options }) => options}
                data={clienti.map((c) => ({ value: c.id, label: c.denominazione || "(senza nome)" }))}
                value={cliente}
                onChange={setCliente}
              />
            )}
            <Group grow>
              <Button size="lg" variant="default" loading={invio} onClick={() => invia(true)}>
                Più tardi
              </Button>
              <Button size="lg" color="green" disabled={!scelta && !cliente} loading={invio} onClick={() => invia()}>
                Salva
              </Button>
            </Group>
          </Stack>
        </Card>
      )}
    </Stack>
  );
}

/** "Aggiungi foto" del tecnico nel cantiere del giorno: niente posizione, solo la fase. */
export function AggiungiFoto({ cantiereId }: { cantiereId: string }) {
  const input = useRef<HTMLInputElement>(null);
  const [fase, setFase] = useState<Fase>("durante");
  const [invio, setInvio] = useState(false);
  const carica = async (lista: FileList | null) => {
    if (!lista?.length) return;
    setInvio(true);
    try {
      for (const f of Array.from(lista)) await salvaFoto(f, { id: nuovoId(), can_can_id: cantiereId, fase, scattata_il: new Date().toISOString() });
      avvisaOk("Foto inviate all'ufficio");
    } catch (e) {
      avvisaErrore(e);
    } finally {
      setInvio(false);
      if (input.current) input.current.value = "";
    }
  };
  return (
    <Group gap="xs" grow>
      <SegmentedControl
        size="xs"
        value={fase}
        onChange={(v) => setFase(v as Fase)}
        data={[
          { value: "prima", label: "Prima" },
          { value: "durante", label: "Durante" },
          { value: "dopo", label: "Dopo" },
        ]}
      />
      <Button variant="default" loading={invio} onClick={() => input.current?.click()}>
        Aggiungi foto
      </Button>
      <input ref={input} type="file" accept="image/*,video/*" multiple hidden onChange={(e) => carica(e.currentTarget.files)} />
    </Group>
  );
}
