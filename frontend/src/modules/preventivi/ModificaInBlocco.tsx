// Modifica in blocco (spec 04 §4.2-septies, Mattia 22/12/2026): gruppo, voce e varianti di più posizioni insieme, dal
// Riepilogo e dalle Righe dettagliate. Prima di applicare si vede l'importo di ora e quello nuovo di ogni posizione.
import { useMemo, useState } from "react";
import { ActionIcon, Alert, Button, Group, Loader, Modal, MultiSelect, Select, Stack, Table, Text } from "@mantine/core";
import { keepPreviousData, useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import { formattaEuro } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import {
  anteprimaBlocco,
  articoliPerAllegati,
  leggiArticolo,
  modificaInBlocco,
  type OpzioneArticolo,
  type RichiestaBlocco,
} from "./api";

/** Scelte delle varianti: codice dell'opzione → codici dei valori (elenco vuoto = togli). */
export type SceltaVarianti = Record<string, string[]>;

const TOGLI = "__togli__";
const conValori = (o: OpzioneArticolo) => o.visibile && (o.tipo === "scelta_singola" || o.tipo === "scelta_multipla") && o.valori.length > 0;

/** Opzioni di più articoli messe insieme: una riga per opzione, con tutti i valori. */
function unisci(elenchi: OpzioneArticolo[][]): OpzioneArticolo[] {
  const tutte = new Map<string, OpzioneArticolo>();
  for (const o of elenchi.flat()) {
    if (!conValori(o)) continue;
    const gia = tutte.get(o.codice);
    if (!gia) tutte.set(o.codice, { ...o, valori: [...o.valori] });
    else {
      gia.obbligatoria = gia.obbligatoria || o.obbligatoria;
      for (const v of o.valori) if (!gia.valori.some((x) => x.codice === v.codice)) gia.valori.push(v);
    }
  }
  return [...tutte.values()];
}

export function useOpzioni(articoli: string[]) {
  const letti = useQueries({
    queries: [...new Set(articoli)].map((id) => ({
      queryKey: ["preventivi", "articolo-opzioni", id],
      queryFn: () => leggiArticolo(id),
      staleTime: 5 * 60_000,
    })),
  });
  const pronte = letti.every((q) => q.data);
  const opzioni = unisci(letti.flatMap((q) => (q.data ? [q.data.opzioni] : [])));
  return { opzioni, pronte };
}

/** Menu delle varianti: una riga per ogni opzione mostrata e "Aggiungi variante" per le altre. */
export function CampiVarianti({
  opzioni,
  scelte,
  cambia,
  richieste = [],
  conTogli = false,
}: {
  opzioni: OpzioneArticolo[];
  scelte: SceltaVarianti;
  cambia: (s: SceltaVarianti) => void;
  richieste?: string[]; // opzioni da mostrare sempre: senza, la posizione non ha un prezzo
  conTogli?: boolean; // modifica in blocco: "togli" è una scelta, la × lascia la variante com'è
}) {
  const mostrate = opzioni.filter((o) => o.codice in scelte || richieste.includes(o.codice));
  const altre = opzioni.filter((o) => !mostrate.includes(o));
  const senza = (codice: string) => {
    const { [codice]: _tolta, ...resto } = scelte;
    cambia(resto);
  };
  const dati = (o: OpzioneArticolo) => o.valori.map((v) => ({ value: v.codice, label: v.maggiorazione ? `${v.nome} (${v.maggiorazione.replace(/^\+/, "")})` : v.nome }));
  return (
    <Stack gap={6}>
      {mostrate.map((o) => {
        const valori = scelte[o.codice] ?? [];
        const manca = richieste.includes(o.codice) && !valori.length;
        return (
          <Group key={o.codice} gap="xs" wrap="nowrap" align="flex-end">
            {o.tipo === "scelta_multipla" ? (
              <MultiSelect
                size="xs"
                style={{ flex: 1 }}
                label={o.nome}
                searchable
                data={dati(o)}
                value={valori}
                placeholder={valori.length ? undefined : conTogli && !o.obbligatoria ? "Nessuna scelta: si toglie" : "Scegli"}
                error={manca || (conTogli && o.obbligatoria && !valori.length) ? "Da scegliere" : undefined}
                onChange={(v) => cambia({ ...scelte, [o.codice]: v })}
              />
            ) : (
              <Select
                size="xs"
                style={{ flex: 1 }}
                label={o.nome}
                searchable
                allowDeselect={false}
                data={[...(conTogli && !o.obbligatoria ? [{ value: TOGLI, label: "— Togli questa variante —" }] : []), ...dati(o)]}
                value={valori[0] ?? (conTogli && !o.obbligatoria ? TOGLI : null)}
                placeholder="Scegli"
                error={manca || (conTogli && o.obbligatoria && !valori.length) ? "Da scegliere" : undefined}
                onChange={(v) => v && cambia({ ...scelte, [o.codice]: v === TOGLI ? [] : [v] })}
              />
            )}
            {(conTogli || !o.obbligatoria) && (
              <ActionIcon
                size="md"
                variant="subtle"
                color="red"
                aria-label={conTogli ? `Non cambiare ${o.nome}` : `Togli ${o.nome}`}
                title={conTogli ? "Lascia com'è" : "Togli"}
                onClick={() => senza(o.codice)}
              >
                ×
              </ActionIcon>
            )}
          </Group>
        );
      })}
      <Select
        size="xs"
        aria-label="Aggiungi variante"
        placeholder={conTogli ? "Scegli una variante da cambiare…" : "Aggiungi variante…"}
        searchable
        data={altre.map((o) => ({ value: o.codice, label: o.nome }))}
        value={null}
        onChange={(v) => {
          const o = altre.find((x) => x.codice === v);
          // Nelle varianti con un solo valore (es. Smaltimento) la scelta è già fatta.
          if (o) cambia({ ...scelte, [o.codice]: o.valori.length === 1 ? [o.valori[0].codice] : [] });
        }}
      />
    </Stack>
  );
}

export interface PosizioneScelta {
  configurazione_id: string;
  prodotto_id: string;
}

export function ModificaInBlocco({
  versioneId,
  posizioni,
  chiudi,
  fatto,
}: {
  versioneId: string;
  posizioni: PosizioneScelta[];
  chiudi: () => void;
  fatto: () => void;
}) {
  const qc = useQueryClient();
  const [gruppo, setGruppo] = useState<string | null>(null);
  const [voce, setVoce] = useState<string | null>(null);
  const [varianti, setVarianti] = useState<SceltaVarianti>({});
  const { data: articoli = [] } = useQuery({ queryKey: ["preventivi", "articoli-allegati"], queryFn: articoliPerAllegati, staleTime: 5 * 60_000 });
  const gruppi = useMemo(
    () => [...new Set(articoli.map((a) => a.categoria_nome ?? ""))].filter(Boolean).sort((a, b) => a.localeCompare(b, "it")),
    [articoli],
  );
  const { opzioni, pronte } = useOpzioni(voce ? [voce] : posizioni.map((p) => p.prodotto_id));

  // Una variante obbligatoria appena aggiunta e non ancora scelta non si manda: si aspetta la scelta.
  const scelte = opzioni.filter((o) => o.codice in varianti);
  const incomplete = scelte.some((o) => o.obbligatoria && !varianti[o.codice].length);
  const richiesta: RichiestaBlocco = {
    configurazioni: posizioni.map((p) => p.configurazione_id),
    articolo_id: voce,
    varianti: scelte.map((o) => ({ opzione: o.codice, nome: o.nome, valori: varianti[o.codice] })),
  };
  const completa = pronte && !incomplete && (!gruppo || !!voce) && (!!voce || scelte.length > 0);
  const anteprima = useQuery({
    // Fuori da "preventivi": applicando non si ricalcola con le posizioni di prima.
    queryKey: ["preventivi-blocco", versioneId, richiesta],
    queryFn: () => anteprimaBlocco(versioneId, richiesta),
    enabled: completa,
    placeholderData: keepPreviousData,
    gcTime: 0,
    retry: false,
  });
  const righe = completa ? (anteprima.data?.posizioni ?? []) : [];
  const problemi = righe.some((r) => r.problemi.length);
  const daCambiare = righe.filter((r) => r.cambia).length;
  const applica = useMutation({
    mutationFn: () => modificaInBlocco(versioneId, richiesta),
    onSuccess: () => {
      avvisaOk(daCambiare === 1 ? "1 posizione modificata" : `${daCambiare} posizioni modificate`);
      qc.invalidateQueries({ queryKey: ["preventivi"] });
      fatto();
    },
    onError: avvisaErrore,
  });
  const totale = (campo: "importo" | "importo_nuovo") => righe.reduce((s, r) => s + Number(r[campo] ?? 0), 0);

  return (
    <Modal opened onClose={chiudi} title={`Modifica ${posizioni.length === 1 ? "1 posizione" : `${posizioni.length} posizioni`}`} size="xl">
      <Stack gap="sm">
        <Group grow align="flex-start">
          <Select
            size="xs"
            label="Gruppo"
            placeholder="Lascia com'è"
            searchable
            clearable
            data={gruppi}
            value={gruppo}
            onChange={(v) => (setGruppo(v), setVoce(null))}
          />
          <Select
            size="xs"
            label="Voce"
            placeholder={gruppo ? "Scegli la voce" : "Lascia com'è"}
            searchable
            disabled={!gruppo}
            data={articoli.filter((a) => a.categoria_nome === gruppo).map((a) => ({ value: a.id, label: a.nome }))}
            value={voce}
            onChange={setVoce}
          />
        </Group>
        <Text size="sm" fw={600}>
          Varianti
        </Text>
        {pronte ? <CampiVarianti opzioni={opzioni} scelte={varianti} cambia={setVarianti} conTogli /> : <Loader size="xs" />}
        {completa && anteprima.isFetching && (
          <Group gap="xs">
            <Loader size="xs" />
            <Text size="xs" c="dimmed">
              Calcolo dei prezzi…
            </Text>
          </Group>
        )}
        {completa && anteprima.error && <Alert color="red">{(anteprima.error as Error).message}</Alert>}
        {righe.length > 0 && (
          <Table withTableBorder verticalSpacing={4} fz="xs">
            <Table.Thead>
              <Table.Tr>
                <Table.Th>Posizione</Table.Th>
                <Table.Th ta="right">Ora</Table.Th>
                <Table.Th ta="right">Dopo</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {righe.map((r) => (
                <Table.Tr key={r.configurazione_id}>
                  <Table.Td>
                    {r.articolo_nuovo !== r.articolo ? `${r.articolo} → ${r.articolo_nuovo}` : r.articolo}
                    {!r.cambia && (
                      <Text size="xs" c="dimmed">
                        Resta com'è
                      </Text>
                    )}
                    {r.problemi.map((x) => (
                      <Text key={x} size="xs" c="red">
                        {x}
                      </Text>
                    ))}
                    {r.avvisi.map((x) => (
                      <Text key={x} size="xs" c="orange.8">
                        {x}
                      </Text>
                    ))}
                  </Table.Td>
                  <Table.Td ta="right">{formattaEuro(Number(r.importo))}</Table.Td>
                  <Table.Td ta="right" fw={600}>
                    {r.importo_nuovo === null ? "—" : formattaEuro(Number(r.importo_nuovo))}
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
            {!problemi && (
              <Table.Tfoot>
                <Table.Tr fw={700}>
                  <Table.Td>Totale</Table.Td>
                  <Table.Td ta="right">{formattaEuro(totale("importo"))}</Table.Td>
                  <Table.Td ta="right">{formattaEuro(totale("importo_nuovo"))}</Table.Td>
                </Table.Tr>
              </Table.Tfoot>
            )}
          </Table>
        )}
        <Group justify="flex-end">
          <Button variant="default" onClick={chiudi}>
            Annulla
          </Button>
          <Button
            disabled={!completa || anteprima.isFetching || !!anteprima.error || problemi || !daCambiare}
            loading={applica.isPending}
            onClick={() => applica.mutate()}
          >
            Applica
          </Button>
        </Group>
      </Stack>
    </Modal>
  );
}
