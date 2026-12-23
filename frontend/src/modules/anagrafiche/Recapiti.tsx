import { type ReactNode, useState } from "react";
import { ActionIcon, Badge, Button, Checkbox, Group, Modal, SegmentedControl, Select, SimpleGrid, Stack, Table, Text, TextInput, Title } from "@mantine/core";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { formattaTelefono } from "../../core/formati";
import { avvisaErrore, avvisaOk } from "../../core/notifiche";
import {
  creaIndirizzo,
  creaRecapito,
  creaReferente,
  modificaIndirizzo,
  modificaRecapito,
  modificaReferente,
  type DatiIndirizzo,
  type DatiRecapito,
  type DatiReferente,
  type SoggettoDettaglio,
  type TipoIndirizzo,
  type TipoRecapito,
} from "./api";
import { TIPI_INDIRIZZO, TIPI_RECAPITO, opzioni, vuotoANull } from "./etichette";
import { InAlto } from "./InAlto";
import classi from "./anagrafiche.module.css";

type Modifica<T> = { id: string | null; dati: T } | null;

/** Finestra "Nuovo recapito": email e telefono insieme, se ne può compilare uno solo. */
interface NuoviRecapiti {
  email: string;
  telefono: string;
  tipoTelefono: "cellulare" | "telefono";
  whatsapp: boolean;
  referente_id: string | null;
  principale: boolean;
}

const NUOVI_VUOTI: NuoviRecapiti = { email: "", telefono: "", tipoTelefono: "cellulare", whatsapp: false, referente_id: null, principale: false };

/** Un riquadro della scheda: i pulsanti "+ …" stanno nella barra in alto. */
function Sezione(props: { titolo: string; children: ReactNode }) {
  return (
    <div className={classi.riquadro}>
      <Title order={4}>{props.titolo}</Title>
      {props.children}
    </div>
  );
}

function useSalva<T>(salva: (id: string | null, dati: T) => Promise<unknown>, chiudi: () => void) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, dati }: { id: string | null; dati: T }) => salva(id, dati),
    onSuccess: () => {
      avvisaOk("Salvato");
      chiudi();
      qc.invalidateQueries({ queryKey: ["anagrafiche"] });
    },
    onError: avvisaErrore,
  });
}

function PulsanteModifica({ onClick, visibile }: { onClick: () => void; visibile: boolean }) {
  if (!visibile) return null;
  return (
    <ActionIcon size="xs" variant="subtle" color="gray" aria-label="Modifica" onClick={onClick}>
      ✎
    </ActionIcon>
  );
}

/** Referenti, indirizzi e recapiti del soggetto, ognuno con aggiungi e modifica (spec 01 §3). */
export function Recapiti({ s, modificabile, barra }: { s: SoggettoDettaglio; modificabile: boolean; barra: HTMLElement | null }) {
  const [ref, setRef] = useState<Modifica<DatiReferente>>(null);
  const [ind, setInd] = useState<Modifica<DatiIndirizzo>>(null);
  const [rec, setRec] = useState<Modifica<DatiRecapito>>(null);
  const [nuovi, setNuovi] = useState<NuoviRecapiti | null>(null);

  const salvaRef = useSalva<DatiReferente>((id, d) => (id ? modificaReferente(id, d) : creaReferente(s.id, d)), () => setRef(null));
  const salvaInd = useSalva<DatiIndirizzo>((id, d) => (id ? modificaIndirizzo(id, d) : creaIndirizzo(s.id, d)), () => setInd(null));
  const salvaRec = useSalva<DatiRecapito>((id, d) => (id ? modificaRecapito(id, d) : creaRecapito(s.id, d)), () => setRec(null));
  const qc = useQueryClient();
  const salvaNuovi = useMutation({
    mutationFn: async (n: NuoviRecapiti) => {
      const comuni = { referente_id: n.referente_id, principale: n.principale };
      if (n.email.trim()) await creaRecapito(s.id, { ...comuni, tipo: "email", valore: n.email.trim(), whatsapp: false });
      if (n.telefono.trim()) await creaRecapito(s.id, { ...comuni, tipo: n.tipoTelefono, valore: n.telefono.trim(), whatsapp: n.whatsapp });
    },
    onSuccess: () => {
      avvisaOk("Salvato");
      setNuovi(null);
    },
    onError: avvisaErrore,
    // Anche se il secondo recapito non si salva, il primo è già nella scheda: si aggiorna comunque.
    onSettled: () => qc.invalidateQueries({ queryKey: ["anagrafiche"] }),
  });

  const nomeReferente = (id: string | null) => {
    const r = s.referenti.find((x) => x.id === id);
    return r ? `${r.nome ?? ""} ${r.cognome ?? ""}`.trim() : "";
  };
  const opzioniReferenti = s.referenti.map((r) => ({ value: r.id, label: `${r.nome ?? ""} ${r.cognome ?? ""}`.trim() || "(senza nome)" }));

  const conReferenti = s.tipo === "azienda" || s.referenti.length > 0;

  return (
    <>
      {modificabile && (
        <InAlto barra={barra}>
          <Button variant="default" onClick={() => setNuovi({ ...NUOVI_VUOTI })}>
            + Recapito
          </Button>
          <Button
            variant="default"
            onClick={() =>
              setInd({
                id: null,
                dati: { tipo: s.tipo === "azienda" ? "sede legale" : "residenza", via: null, cap: null, comune: null, provincia: null, nazione: "IT" },
              })
            }
          >
            + Indirizzo
          </Button>
          {conReferenti && (
            <Button variant="default" onClick={() => setRef({ id: null, dati: { nome: null, cognome: null, ruolo: null, note: null } })}>
              + Referente
            </Button>
          )}
        </InAlto>
      )}
      <Sezione titolo="Recapiti">
        {!s.recapiti.length && <Text c="dimmed" size="sm">Nessun recapito.</Text>}
        <Table>
          <Table.Tbody>
            {s.recapiti.map((r) => (
              <Table.Tr key={r.id}>
                <Table.Td w={100}>{TIPI_RECAPITO[r.tipo]}</Table.Td>
                <Table.Td>
                  {r.tipo === "email" ? r.valore : formattaTelefono(r.valore)}{" "}
                  {r.principale && <Badge size="xs" variant="light">principale</Badge>}{" "}
                  {r.whatsapp && <Badge size="xs" variant="light" color="green">WhatsApp</Badge>}
                </Table.Td>
                <Table.Td c="dimmed">{nomeReferente(r.referente_id)}</Table.Td>
                <Table.Td w={40}>
                  <PulsanteModifica visibile={modificabile} onClick={() => setRec({ id: r.id, dati: r })} />
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </Sezione>

      <Sezione titolo="Indirizzi">
        {!s.indirizzi.length && <Text c="dimmed" size="sm">Nessun indirizzo.</Text>}
        <Table>
          <Table.Tbody>
            {s.indirizzi.map((i) => (
              <Table.Tr key={i.id}>
                <Table.Td w={140}>{TIPI_INDIRIZZO[i.tipo]}</Table.Td>
                <Table.Td>
                  {[i.via, [i.cap, i.comune].filter(Boolean).join(" "), i.provincia && `(${i.provincia})`].filter(Boolean).join(", ")}
                </Table.Td>
                <Table.Td w={40}>
                  <PulsanteModifica visibile={modificabile} onClick={() => setInd({ id: i.id, dati: i })} />
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </Sezione>

      {conReferenti && (
        <Sezione titolo="Referenti">
          {!s.referenti.length && <Text c="dimmed" size="sm">Nessun referente.</Text>}
          <Table>
            <Table.Tbody>
              {s.referenti.map((r) => (
                <Table.Tr key={r.id}>
                  <Table.Td fw={500}>{`${r.nome ?? ""} ${r.cognome ?? ""}`.trim() || "(senza nome)"}</Table.Td>
                  <Table.Td c="dimmed">{r.ruolo}</Table.Td>
                  <Table.Td>
                    {s.recapiti
                      .filter((x) => x.referente_id === r.id)
                      .map((x) => (x.tipo === "email" ? x.valore : formattaTelefono(x.valore)))
                      .join(" · ")}
                  </Table.Td>
                  <Table.Td w={40}>
                    <PulsanteModifica visibile={modificabile} onClick={() => setRef({ id: r.id, dati: r })} />
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Sezione>
      )}

      <Modal opened={nuovi !== null} onClose={() => setNuovi(null)} title="Nuovo recapito">
        {nuovi && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (!nuovi.email.trim() && !nuovi.telefono.trim()) {
                avvisaErrore(new Error("Inserisci almeno l'email o il telefono"));
                return;
              }
              salvaNuovi.mutate(nuovi);
            }}
          >
            <Stack>
              <TextInput
                label="Email"
                type="email"
                placeholder="nome@esempio.it"
                value={nuovi.email}
                onChange={(e) => setNuovi({ ...nuovi, email: e.currentTarget.value })}
              />
              <TextInput
                label="Telefono"
                description="Si salva in formato internazionale, es. +393331234567"
                value={nuovi.telefono}
                onChange={(e) => setNuovi({ ...nuovi, telefono: e.currentTarget.value })}
              />
              <Group>
                <SegmentedControl
                  size="xs"
                  data={[
                    { value: "cellulare", label: "Cellulare" },
                    { value: "telefono", label: "Fisso" },
                  ]}
                  value={nuovi.tipoTelefono}
                  onChange={(v) => setNuovi({ ...nuovi, tipoTelefono: v as NuoviRecapiti["tipoTelefono"] })}
                />
                <Checkbox
                  label="Usa WhatsApp"
                  checked={nuovi.whatsapp}
                  onChange={(e) => setNuovi({ ...nuovi, whatsapp: e.currentTarget.checked })}
                />
              </Group>
              {opzioniReferenti.length > 0 && (
                <Select
                  label="Referente"
                  clearable
                  placeholder="Del soggetto"
                  data={opzioniReferenti}
                  value={nuovi.referente_id}
                  onChange={(v) => setNuovi({ ...nuovi, referente_id: v })}
                />
              )}
              <Checkbox
                label="Principale"
                checked={nuovi.principale}
                onChange={(e) => setNuovi({ ...nuovi, principale: e.currentTarget.checked })}
              />
              <Text size="xs" c="dimmed">
                Basta compilare uno dei due campi.
              </Text>
              <Group justify="flex-end">
                <Button type="submit" loading={salvaNuovi.isPending}>
                  Salva
                </Button>
              </Group>
            </Stack>
          </form>
        )}
      </Modal>

      <Modal opened={rec !== null} onClose={() => setRec(null)} title="Modifica recapito">
        {rec && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              salvaRec.mutate({ id: rec.id, dati: { ...rec.dati, valore: rec.dati.valore.trim() } });
            }}
          >
            <Stack>
              <Select
                label="Tipo"
                allowDeselect={false}
                data={opzioni(TIPI_RECAPITO)}
                value={rec.dati.tipo}
                onChange={(v) => v && setRec({ ...rec, dati: { ...rec.dati, tipo: v as TipoRecapito } })}
              />
              <TextInput
                label={rec.dati.tipo === "email" ? "Email" : "Numero"}
                description={rec.dati.tipo === "email" ? undefined : "Si salva in formato internazionale, es. +393331234567"}
                required
                value={rec.dati.valore}
                onChange={(e) => setRec({ ...rec, dati: { ...rec.dati, valore: e.currentTarget.value } })}
              />
              {opzioniReferenti.length > 0 && (
                <Select
                  label="Referente"
                  clearable
                  placeholder="Del soggetto"
                  data={opzioniReferenti}
                  value={rec.dati.referente_id}
                  onChange={(v) => setRec({ ...rec, dati: { ...rec.dati, referente_id: v } })}
                />
              )}
              <Group>
                <Checkbox
                  label="Principale"
                  checked={rec.dati.principale}
                  onChange={(e) => setRec({ ...rec, dati: { ...rec.dati, principale: e.currentTarget.checked } })}
                />
                {rec.dati.tipo !== "email" && (
                  <Checkbox
                    label="Usa WhatsApp"
                    checked={rec.dati.whatsapp}
                    onChange={(e) => setRec({ ...rec, dati: { ...rec.dati, whatsapp: e.currentTarget.checked } })}
                  />
                )}
              </Group>
              <Group justify="flex-end">
                <Button type="submit" loading={salvaRec.isPending}>
                  Salva
                </Button>
              </Group>
            </Stack>
          </form>
        )}
      </Modal>

      <Modal opened={ind !== null} onClose={() => setInd(null)} title={ind?.id ? "Modifica indirizzo" : "Nuovo indirizzo"}>
        {ind && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const d = ind.dati;
              salvaInd.mutate({
                id: ind.id,
                dati: { tipo: d.tipo, via: vuotoANull(d.via), cap: vuotoANull(d.cap), comune: vuotoANull(d.comune), provincia: vuotoANull(d.provincia), nazione: vuotoANull(d.nazione) },
              });
            }}
          >
            <Stack>
              <Select
                label="Tipo"
                allowDeselect={false}
                data={opzioni(TIPI_INDIRIZZO)}
                value={ind.dati.tipo}
                onChange={(v) => v && setInd({ ...ind, dati: { ...ind.dati, tipo: v as TipoIndirizzo } })}
              />
              <TextInput label="Via e numero" value={ind.dati.via ?? ""} onChange={(e) => setInd({ ...ind, dati: { ...ind.dati, via: e.currentTarget.value } })} />
              <SimpleGrid cols={3}>
                <TextInput label="CAP" value={ind.dati.cap ?? ""} onChange={(e) => setInd({ ...ind, dati: { ...ind.dati, cap: e.currentTarget.value } })} />
                <TextInput label="Comune" value={ind.dati.comune ?? ""} onChange={(e) => setInd({ ...ind, dati: { ...ind.dati, comune: e.currentTarget.value } })} />
                <TextInput
                  label="Provincia"
                  maxLength={2}
                  value={ind.dati.provincia ?? ""}
                  onChange={(e) => setInd({ ...ind, dati: { ...ind.dati, provincia: e.currentTarget.value.toUpperCase() } })}
                />
              </SimpleGrid>
              <TextInput label="Nazione" value={ind.dati.nazione ?? ""} onChange={(e) => setInd({ ...ind, dati: { ...ind.dati, nazione: e.currentTarget.value } })} />
              <Group justify="flex-end">
                <Button type="submit" loading={salvaInd.isPending}>
                  Salva
                </Button>
              </Group>
            </Stack>
          </form>
        )}
      </Modal>

      <Modal opened={ref !== null} onClose={() => setRef(null)} title={ref?.id ? "Modifica referente" : "Nuovo referente"}>
        {ref && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const d = ref.dati;
              salvaRef.mutate({ id: ref.id, dati: { nome: vuotoANull(d.nome), cognome: vuotoANull(d.cognome), ruolo: vuotoANull(d.ruolo), note: vuotoANull(d.note) } });
            }}
          >
            <Stack>
              <SimpleGrid cols={2}>
                <TextInput label="Nome" value={ref.dati.nome ?? ""} onChange={(e) => setRef({ ...ref, dati: { ...ref.dati, nome: e.currentTarget.value } })} />
                <TextInput label="Cognome" value={ref.dati.cognome ?? ""} onChange={(e) => setRef({ ...ref, dati: { ...ref.dati, cognome: e.currentTarget.value } })} />
              </SimpleGrid>
              <TextInput
                label="Ruolo in azienda"
                placeholder="es. titolare, ufficio acquisti"
                value={ref.dati.ruolo ?? ""}
                onChange={(e) => setRef({ ...ref, dati: { ...ref.dati, ruolo: e.currentTarget.value } })}
              />
              <TextInput label="Note" value={ref.dati.note ?? ""} onChange={(e) => setRef({ ...ref, dati: { ...ref.dati, note: e.currentTarget.value } })} />
              <Text size="xs" c="dimmed">
                Telefono ed email del referente si aggiungono nei Recapiti, scegliendo il referente.
              </Text>
              <Group justify="flex-end">
                <Button type="submit" loading={salvaRef.isPending}>
                  Salva
                </Button>
              </Group>
            </Stack>
          </form>
        )}
      </Modal>
    </>
  );
}
