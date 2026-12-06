import { useState } from "react";
import { Button, Group, MultiSelect, SegmentedControl, SimpleGrid, Stack, TextInput, Textarea } from "@mantine/core";
import type { DatiSoggetto, RuoloSoggetto, TipoSoggetto } from "./api";
import { RUOLI, TIPI, opzioni, vuotoANull } from "./etichette";

export const SOGGETTO_VUOTO: DatiSoggetto = {
  tipo: "azienda",
  ruoli: ["potenziale"],
  ragione_sociale: null,
  nome: null,
  cognome: null,
  partita_iva: null,
  codice_fiscale: null,
  codice_sdi: null,
  pec: null,
  note: null,
};

/** Dati principali del soggetto: i campi cambiano tra azienda e privato, nessuno è obbligatorio (spec 01 §3). */
export function FormSoggetto(props: {
  iniziale: DatiSoggetto;
  inSalvataggio: boolean;
  etichettaSalva: string;
  onSalva: (d: DatiSoggetto) => void;
  onAnnulla: () => void;
}) {
  const [d, setD] = useState<DatiSoggetto>(props.iniziale);
  const campo = (k: keyof DatiSoggetto, etichetta: string) => (
    <TextInput label={etichetta} value={(d[k] as string | null) ?? ""} onChange={(e) => setD({ ...d, [k]: e.currentTarget.value })} />
  );

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        // Solo i campi del modulo: la scheda completa ha anche referenti, indirizzi, ecc.
        props.onSalva({
          tipo: d.tipo,
          ruoli: d.ruoli,
          ragione_sociale: vuotoANull(d.ragione_sociale),
          nome: vuotoANull(d.nome),
          cognome: vuotoANull(d.cognome),
          partita_iva: vuotoANull(d.partita_iva),
          codice_fiscale: vuotoANull(d.codice_fiscale),
          codice_sdi: vuotoANull(d.codice_sdi),
          pec: vuotoANull(d.pec),
          note: vuotoANull(d.note),
        });
      }}
    >
      <Stack>
        <SegmentedControl
          value={d.tipo}
          onChange={(v) => setD({ ...d, tipo: v as TipoSoggetto })}
          data={opzioni(TIPI)}
        />
        <MultiSelect
          label="Ruoli"
          data={opzioni(RUOLI)}
          value={d.ruoli}
          onChange={(v) => setD({ ...d, ruoli: v as RuoloSoggetto[] })}
        />
        {d.tipo === "azienda" ? (
          <>
            {campo("ragione_sociale", "Ragione sociale")}
            <SimpleGrid cols={2}>
              {campo("partita_iva", "Partita IVA")}
              {campo("codice_fiscale", "Codice fiscale")}
              {campo("pec", "PEC")}
              {campo("codice_sdi", "Codice SDI")}
            </SimpleGrid>
          </>
        ) : (
          <>
            <SimpleGrid cols={2}>
              {campo("nome", "Nome")}
              {campo("cognome", "Cognome")}
            </SimpleGrid>
            {campo("codice_fiscale", "Codice fiscale")}
          </>
        )}
        <Textarea
          label="Note"
          autosize
          minRows={2}
          value={d.note ?? ""}
          onChange={(e) => setD({ ...d, note: e.currentTarget.value })}
        />
        <Group justify="flex-end">
          <Button variant="default" onClick={props.onAnnulla}>
            Annulla
          </Button>
          <Button type="submit" loading={props.inSalvataggio}>
            {props.etichettaSalva}
          </Button>
        </Group>
      </Stack>
    </form>
  );
}
