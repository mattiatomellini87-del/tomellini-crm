import { Button, Group, SegmentedControl, Text } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useUtente } from "../../core/autenticazione";
import { formattaEuro } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import { leggiPrezzi, prezzoAMano, scegliPrezzi, vedeCosti, type BasePrezzo, type Versione } from "./api";
import { numero } from "./etichette";
import classi from "./preventivo.module.css";

const euro = (v: string | null) => (v === null ? "" : formattaEuro(numero(v) ?? 0));

/** Listino o consigliato (spec 04 §4.2-terdecies): solo Amministratore e Ufficio. */
export function usePrezzi(versione: Versione) {
  const attivo = vedeCosti(useUtente().ruolo) && versione.righe.some((r) => r.tipo === "prodotto_configurato");
  return useQuery({
    queryKey: ["preventivi", "prezzi", versione.id],
    queryFn: () => leggiPrezzi(versione.id),
    enabled: attivo,
  }).data;
}

function useScelta(versione: Versione) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (d: { base: BasePrezzo; configurazione_id?: string }) => scegliPrezzi(versione.id, d),
    onSuccess: (dopo, d) => {
      const toccate = dopo.righe.filter((r) => r.configurazione_id && (!d.configurazione_id || r.configurazione_id === d.configurazione_id));
      const aMano = toccate.filter(prezzoAMano).length;
      const ferme = toccate.filter((r) => r.tipo === "prodotto_configurato" && r.base_prezzo !== d.base).length;
      avvisaOk(
        [
          `Imponibile da ${euro(versione.totale_imponibile)} a ${euro(dopo.totale_imponibile)}.`,
          aMano && `${aMano === 1 ? "Una voce resta" : `${aMano} voci restano`} al prezzo scritto a mano.`,
          ferme && `${ferme === 1 ? "Una posizione resta" : `${ferme} posizioni restano`} com'era: manca il consigliato o va aggiornata con Modifica.`,
          toccate.some((r) => r.bene_significativo) && "Controlla il valore del bene significativo.",
        ]
          .filter(Boolean)
          .join(" "),
      );
      return qc.invalidateQueries({ queryKey: ["preventivi"] });
    },
    onError: avvisaErrore,
  });
}

/** Tasto per tutto il preventivo, con l'imponibile che si avrebbe. Posizioni miste: nessuno dei due è acceso. */
export function TastoPrezzi({ versione, modificabile }: { versione: Versione; modificabile: boolean }) {
  const prezzi = usePrezzi(versione);
  const scelta = useScelta(versione);
  if (!prezzi) return null;
  const voce = (nome: string, imponibile: string | null) => (
    <span>
      {nome} {modificabile && <b>{euro(imponibile)}</b>}
    </span>
  );
  return (
    <Group gap={4} wrap="nowrap">
      <Text size="xs" fw={600}>
        Prezzi
      </Text>
      <SegmentedControl
        size="xs"
        color="blue"
        aria-label="Prezzi del preventivo"
        disabled={!modificabile || scelta.isPending}
        value={prezzi.base ?? ""}
        onChange={(base) => scelta.mutate({ base: base as BasePrezzo })}
        data={[
          { value: "listino", label: voce("Listino", prezzi.imponibile_listino) },
          { value: "consigliato", label: voce("Consigliato", prezzi.imponibile_consigliato) },
        ]}
      />
    </Group>
  );
}

export function SceltaPosizione({ versione, configurazioneId, modificabile }: { versione: Versione; configurazioneId: string; modificabile: boolean }) {
  const posizione = usePrezzi(versione)?.posizioni.find((p) => p.configurazione_id === configurazioneId);
  const scelta = useScelta(versione);
  if (!posizione) return null;
  if (!modificabile) return <Text size="xs">{posizione.base === "listino" ? "Listino" : "Consigliato"}</Text>;
  const note = [
    !posizione.ha_consigliato && "Nessuna voce ha un prezzo consigliato",
    posizione.ha_consigliato && posizione.senza_consigliato && `Voci senza consigliato, a listino: ${posizione.senza_consigliato}`,
    posizione.a_mano && `Voci con il prezzo scritto a mano: ${posizione.a_mano}`,
    numero(posizione.montaggio) && `Montaggio compreso: ${euro(posizione.montaggio)}`,
  ].filter(Boolean);
  return (
    <SegmentedControl
      size="xs"
      color="blue"
      className={classi.sceltaPrezzo}
      aria-label="Prezzo della posizione"
      title={note.join("\n") || undefined}
      disabled={scelta.isPending || !posizione.ha_consigliato}
      value={posizione.base}
      onChange={(base) => scelta.mutate({ base: base as BasePrezzo, configurazione_id: configurazioneId })}
      data={[
        { value: "listino", label: "Listino" },
        { value: "consigliato", label: "Consigliato" },
      ]}
    />
  );
}

/** Consigliati cambiati dopo l'ultima modifica e sconti che superano l'utile. */
export function AvvisiPrezzi({ versione, modificabile }: { versione: Versione; modificabile: boolean }) {
  const prezzi = usePrezzi(versione);
  const qc = useQueryClient();
  const aggiorna = useMutation({
    mutationFn: async () => {
      for (const p of prezzi?.posizioni ?? [])
        if (p.base === "consigliato") return scegliPrezzi(versione.id, { base: p.base, configurazione_id: p.configurazione_id });
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["preventivi"] }),
    onError: avvisaErrore,
  });
  if (!prezzi || !modificabile || (!prezzi.imponibile_aggiornato && !prezzi.sconto_sotto_i_costi)) return null;
  return (
    <div className={classi.avvisoPrezzi}>
      {prezzi.imponibile_aggiornato && (
        <Group justify="space-between" gap={6} wrap="nowrap">
          <Text size="xs">
            Consigliati cambiati: alla prossima modifica l'imponibile passa a <b>{euro(prezzi.imponibile_aggiornato)}</b>
          </Text>
          <Button size="compact-xs" variant="default" loading={aggiorna.isPending} onClick={() => aggiorna.mutate()}>
            Aggiorna
          </Button>
        </Group>
      )}
      {prezzi.sconto_sotto_i_costi && <Text size="xs">Sconto oltre il 16,7% sul consigliato: si vende sotto i costi.</Text>}
    </div>
  );
}
