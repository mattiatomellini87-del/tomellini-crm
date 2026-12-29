// Provenienza e composizione dei prezzi consigliati (spec 03, Allegato P.13): da dove viene il prezzo e
// quanto pesano materiale, ore di officina e montaggio, costi generali e utile.
import { NumberInput, Select, SimpleGrid, Table, Text, TextInput } from "@mantine/core";
import { formattaEuro } from "../../core/formati";
import type { ComposizioneConsigliato, ComposizioneTotale, MontaggioMedio, TipoFonte } from "./api";

const TIPI: Record<TipoFonte, { nome: string; colore: string }> = {
  listino_fornitore: { nome: "Listino o fattura fornitore", colore: "green.8" },
  internet: { nome: "Prezzario o sito internet", colore: "blue.7" },
  stima_ia: { nome: "Stima IA", colore: "orange.8" },
};

const euro = (v: string | null) => formattaEuro(Number(v ?? 0));
const ore = (v: string | null) => `${Number(v ?? 0).toLocaleString("it-IT", { maximumFractionDigits: 2 })} h`;
const TARIFFA = 30; // €/h, come prezzi.py (Allegato P.14)
const costoOre = (v: string | null) => formattaEuro(Number(v ?? 0) * TARIFFA);

function testoFonte(c: ComposizioneConsigliato): string {
  if (!c.tipo_fonte) return c.fonte_breve ?? "Fonte non indicata";
  const nome = TIPI[c.tipo_fonte].nome;
  if (!c.fonte_breve) return nome;
  return c.tipo_fonte === "stima_ia" ? `Stima IA: ${c.fonte_breve[0].toLowerCase()}${c.fonte_breve.slice(1)}` : c.fonte_breve;
}

/** Riga sotto il prezzo consigliato: verde listino fornitore, blu internet, arancione stima IA. */
export function FonteBreve({ consigliato, fonte }: { consigliato: ComposizioneConsigliato; fonte?: string | null }) {
  return (
    <Text fz={11} lh={1.25} fw={600} c={consigliato.tipo_fonte ? TIPI[consigliato.tipo_fonte].colore : "dimmed"}
      title={fonte ?? undefined} style={{ whiteSpace: "normal" }}>
      {testoFonte(consigliato)}
    </Text>
  );
}

/** Materiale, ore, generali e utile su una riga; le ore a zero non si scrivono. */
export function RigaComposizione({ consigliato: c, allinea = "left" }: { consigliato: ComposizioneConsigliato; allinea?: "left" | "right" }) {
  if (c.costo_materiale === null || c.costo_materiale === undefined) return null;
  const parti = [
    `Materiale ${euro(c.costo_materiale)}`,
    Number(c.ore_officina) > 0 ? `Officina ${ore(c.ore_officina)} ${costoOre(c.ore_officina)}` : null,
    Number(c.ore_montaggio) > 0 ? `Posa ${ore(c.ore_montaggio)} ${costoOre(c.ore_montaggio)}` : null,
    `Generali 10% ${euro(c.costi_generali)}`,
    `Utile 20% ${euro(c.utile)}`,
  ].filter(Boolean);
  return (
    <Text fz={11} lh={1.3} c="gray.7" ta={allinea} style={{ whiteSpace: "normal" }}>
      {parti.join(" · ")}
      {c.composizione_stimata && (
        <Text span inherit c="orange.8">
          {" "}
          (stima)
        </Text>
      )}
    </Text>
  );
}

/** Totale consigliato con il montaggio in cantiere medio (Allegato P.17). */
export const totaleConMontaggio = (totale: string | null | undefined, montaggio: MontaggioMedio | null | undefined) =>
  Number(totale ?? 0) + Number(montaggio?.prezzo ?? 0);

/** Somma per tutto l'articolo, sotto la tabella dei prezzi. */
export function RiepilogoComposizione({ composizione: c, montaggio, totale }: {
  composizione: ComposizioneTotale;
  montaggio?: MontaggioMedio | null;
  totale: string | null | undefined;
}) {
  // Generali e utile del montaggio si sommano a quelli delle voci.
  const generaliMontaggio = Math.round(Number(montaggio?.costo ?? 0) * 10) / 100;
  const utileMontaggio = montaggio ? Number(montaggio.prezzo) - Number(montaggio.costo) - generaliMontaggio : 0;
  const righe: [string, string][] = [
    ["Costo materiale", c.costo_materiale],
    [`Ore officina: ${ore(c.ore_officina)} × ${TARIFFA} €`, c.costo_officina],
  ];
  if (Number(c.ore_montaggio) > 0) righe.push([`Ore posa accessori: ${ore(c.ore_montaggio)} × ${TARIFFA} €`, c.costo_montaggio]);
  if (montaggio) righe.push([`Ore cantiere (media): ${ore(montaggio.ore_lavoro)} × ${TARIFFA} €`, montaggio.costo]);
  righe.push(
    ["Costi generali 10%", String(Number(c.costi_generali) + generaliMontaggio)],
    ["Utile 20%", String(Number(c.utile) + utileMontaggio)],
  );
  if (Number(c.senza_composizione) !== 0) righe.push(["Voci senza stima o in percentuale", c.senza_composizione]);
  return (
    <Table fz="xs" verticalSpacing={2} bg="gray.0" mt="xs" ml="auto" w="fit-content" miw={300}>
      <Table.Tbody>
        {righe.map(([nome, importo]) => (
          <Table.Tr key={nome}>
            <Table.Td>{nome}</Table.Td>
            <Table.Td ta="right" style={{ whiteSpace: "nowrap" }}>
              {euro(importo)}
            </Table.Td>
          </Table.Tr>
        ))}
        <Table.Tr>
          <Table.Td>
            <Text span fz="xs" fw={700} c="blue.7">
              Totale consigliato{" "}
            </Text>
            {c.stimata && (
              <Text span fz={11} c="orange.8">
                (in parte stima)
              </Text>
            )}
          </Table.Td>
          <Table.Td ta="right" fw={700} c="blue.7" style={{ whiteSpace: "nowrap" }}>
            {formattaEuro(totaleConMontaggio(totale, montaggio))}
          </Table.Td>
        </Table.Tr>
      </Table.Tbody>
    </Table>
  );
}

export interface DatiFonte {
  tipo_fonte: TipoFonte | null;
  fonte_breve: string;
  ore_officina: string | number;
  ore_montaggio: string | number;
}

export const FONTE_VUOTA: DatiFonte = { tipo_fonte: null, fonte_breve: "", ore_officina: "", ore_montaggio: "" };

export const fonteDaRiga = (c: ComposizioneConsigliato): DatiFonte => ({
  tipo_fonte: c.tipo_fonte ?? null,
  fonte_breve: c.fonte_breve ?? "",
  ore_officina: c.ore_officina ? Number(c.ore_officina) : "",
  ore_montaggio: c.ore_montaggio ? Number(c.ore_montaggio) : "",
});

export const fonteDaInviare = (d: DatiFonte) => ({
  tipo_fonte: d.tipo_fonte,
  fonte_breve: d.fonte_breve.trim() || null,
  ore_officina: d.ore_officina === "" ? null : String(d.ore_officina),
  ore_montaggio: d.ore_montaggio === "" ? null : String(d.ore_montaggio),
});

/** Campi per dire da dove viene un prezzo consigliato scritto a mano e quante ore contiene. */
export function CampiFonte({ dati, setDati }: { dati: DatiFonte; setDati: (d: DatiFonte) => void }) {
  return (
    <SimpleGrid cols={4} mt="xs">
      <Select label="Da dove viene" clearable value={dati.tipo_fonte}
        data={Object.entries(TIPI).map(([value, t]) => ({ value, label: t.nome }))}
        onChange={(v) => setDati({ ...dati, tipo_fonte: v as TipoFonte | null })} />
      <TextInput label="Fonte breve" placeholder="Listino AluK 06/2026" value={dati.fonte_breve}
        onChange={(e) => setDati({ ...dati, fonte_breve: e.currentTarget.value })} />
      <NumberInput label="Ore officina" min={0} decimalScale={2} decimalSeparator="," value={dati.ore_officina}
        onChange={(v) => setDati({ ...dati, ore_officina: v })} />
      <NumberInput label="Ore posa" min={0} decimalScale={2} decimalSeparator="," value={dati.ore_montaggio}
        onChange={(v) => setDati({ ...dati, ore_montaggio: v })} />
    </SimpleGrid>
  );
}
