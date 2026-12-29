import { type ReactNode, useState } from "react";
import { ActionIcon, Badge, Button, Checkbox, FileButton, Group, Menu, Modal, SegmentedControl, Select, SimpleGrid, Stack, Text, TextInput, Title } from "@mantine/core";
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
  type Indirizzo,
  type DatiRecapito,
  type DatiReferente,
  type Recapito,
  type SoggettoDettaglio,
  type TipoIndirizzo,
  type TipoRecapito,
} from "./api";
import { TIPI_INDIRIZZO, TIPI_RECAPITO, opzioni, vuotoANull } from "./etichette";
import { useCaricaFile } from "./Documenti";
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

function Sezione(props: { titolo: string; numero: number; children: ReactNode }) {
  return (
    <div className={classi.riquadro}>
      <Group justify="space-between">
        <Title order={4}>{props.titolo}</Title>
        <Text size="xs" c="dimmed">
          {props.numero || ""}
        </Text>
      </Group>
      {props.children}
    </div>
  );
}

export function Matita({ nome, onClick }: { nome: string; onClick: () => void }) {
  return (
    <ActionIcon size="xs" variant="subtle" color="gray" aria-label={nome} title={nome} onClick={onClick}>
      ✎
    </ActionIcon>
  );
}

/** Riquadro senza valori: la matita apre l'inserimento. */
export function Vuoto({ testo, nome, onInserisci }: { testo: string; nome: string; onInserisci: (() => void) | null }) {
  return (
    <div className={classi.riga}>
      <Text c="dimmed" size="sm" flex={1}>
        {testo}
      </Text>
      {onInserisci && <Matita nome={nome} onClick={onInserisci} />}
    </div>
  );
}

/** Etichetta, valore e matita: una riga stretta per la colonna di destra. */
export function Riga({ etichetta, children, onModifica }: { etichetta: string; children: ReactNode; onModifica: (() => void) | null }) {
  return (
    <div className={classi.riga}>
      <span className={classi.etichetta}>{etichetta}</span>
      <span className={classi.valore}>{children}</span>
      {onModifica && <Matita nome={etichetta ? `Modifica ${etichetta}` : "Modifica"} onClick={onModifica} />}
    </div>
  );
}

function Valore({ r }: { r: Recapito }) {
  return (
    <>
      {r.tipo === "email" ? r.valore : formattaTelefono(r.valore)}{" "}
      {r.principale && <Badge size="xs" variant="light" color="gray">principale</Badge>}{" "}
      {r.whatsapp && <Badge size="xs" variant="light" color="green">WhatsApp</Badge>}
    </>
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

/** Se l'indirizzo ha un punto sulla mappa (spec 01 §5.7). */
function Posizione({ i }: { i: Indirizzo }) {
  const testo =
    i.lat && i.lng
      ? i.posizione_origine === "automatica"
        ? "Posizione trovata"
        : "Posizione inserita a mano"
      : i.posizione_cercata_il
        ? "Posizione non trovata"
        : null;
  if (!testo) return null;
  return (
    <Text size="xs" c="dimmed">
      {testo}
    </Text>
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

  const carica = useCaricaFile(s.id);
  const delSoggetto = s.recapiti.filter((r) => !r.referente_id || !s.referenti.some((x) => x.id === r.referente_id));
  const conReferenti = s.tipo === "azienda" || s.referenti.length > 0;

  const nuovoRecapito = () => setNuovi({ ...NUOVI_VUOTI });
  const nuovoReferente = () => setRef({ id: null, dati: { nome: null, cognome: null, ruolo: null, note: null } });
  const nuovoIndirizzo = () =>
    setInd({
      id: null,
      dati: { tipo: s.tipo === "azienda" ? "sede legale" : "residenza", via: null, cap: null, comune: null, provincia: null, nazione: "IT" },
    });

  return (
    <>
      {modificabile && (
        <InAlto barra={barra}>
          {/* keepMounted: la scelta del file deve restare viva quando il menu si chiude. */}
          <Menu keepMounted position="bottom-start">
            <Menu.Target>
              <Button variant="default" loading={carica.isPending}>
                + Aggiungi ▾
              </Button>
            </Menu.Target>
            <Menu.Dropdown>
              <Menu.Item onClick={nuovoRecapito}>Recapito</Menu.Item>
              <Menu.Item onClick={nuovoIndirizzo}>Indirizzo</Menu.Item>
              {conReferenti && <Menu.Item onClick={nuovoReferente}>Referente</Menu.Item>}
              <FileButton onChange={(f) => f && carica.mutate(f)}>{(props) => <Menu.Item {...props}>File</Menu.Item>}</FileButton>
            </Menu.Dropdown>
          </Menu>
        </InAlto>
      )}
      <Sezione titolo="Recapiti" numero={delSoggetto.length}>
        {!delSoggetto.length && <Vuoto testo="Nessun recapito." nome="Inserisci recapito" onInserisci={modificabile ? nuovoRecapito : null} />}
        {delSoggetto.map((r) => (
          <Riga key={r.id} etichetta={TIPI_RECAPITO[r.tipo]} onModifica={modificabile ? () => setRec({ id: r.id, dati: r }) : null}>
            <Valore r={r} />
          </Riga>
        ))}
      </Sezione>

      {conReferenti && (
        <Sezione titolo="Referenti" numero={s.referenti.length}>
          {!s.referenti.length && <Vuoto testo="Nessun referente." nome="Inserisci referente" onInserisci={modificabile ? nuovoReferente : null} />}
          {s.referenti.map((r) => (
            <div key={r.id}>
              <Riga etichetta={nomeReferente(r.id) || "(senza nome)"} onModifica={modificabile ? () => setRef({ id: r.id, dati: r }) : null}>
                {[r.ruolo, r.note].filter(Boolean).join(" · ")}
              </Riga>
              {s.recapiti
                .filter((x) => x.referente_id === r.id)
                .map((x) => (
                  <Riga key={x.id} etichetta="" onModifica={modificabile ? () => setRec({ id: x.id, dati: x }) : null}>
                    <Valore r={x} />
                  </Riga>
                ))}
            </div>
          ))}
        </Sezione>
      )}

      <Sezione titolo="Indirizzi" numero={s.indirizzi.length}>
        {!s.indirizzi.length && <Vuoto testo="Nessun indirizzo." nome="Inserisci indirizzo" onInserisci={modificabile ? nuovoIndirizzo : null} />}
        {s.indirizzi.map((i) => (
          <Riga key={i.id} etichetta={TIPI_INDIRIZZO[i.tipo]} onModifica={modificabile ? () => setInd({ id: i.id, dati: i }) : null}>
            {[i.via, [i.cap, i.comune, i.provincia && `(${i.provincia})`].filter(Boolean).join(" ")].filter(Boolean).join(", ")}
            <Posizione i={i} />
          </Riga>
        ))}
        {s.indirizzi.some((i) => i.posizione_origine === "automatica") && (
          // Scritta richiesta dal piano gratuito di Geoapify (spec 01 §5.7).
          <Text size="xs" c="dimmed">
            Powered by Geoapify · © OpenStreetMap
          </Text>
        )}
      </Sezione>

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
