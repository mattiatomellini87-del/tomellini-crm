// Date in ora italiana e importi in euro (specifica 09, §4.5).
// Tutto il gestionale ragiona in ora italiana, qualunque sia il fuso del computer.
import dayjs, { type Dayjs } from "dayjs";
import timezone from "dayjs/plugin/timezone";
import utc from "dayjs/plugin/utc";

dayjs.extend(utc);
dayjs.extend(timezone);

const FUSO = "Europe/Rome";

const data = new Intl.DateTimeFormat("it-IT", { timeZone: FUSO, day: "2-digit", month: "2-digit", year: "numeric" });
const ora = new Intl.DateTimeFormat("it-IT", { timeZone: FUSO, hour: "2-digit", minute: "2-digit" });
const euro = new Intl.NumberFormat("it-IT", { style: "currency", currency: "EUR" });

export const formattaData = (d: string | Date) => data.format(new Date(d));
export const formattaOra = (d: string | Date) => ora.format(new Date(d));
export const formattaDataOra = (d: string | Date) => `${formattaData(d)} ${formattaOra(d)}`;
export const formattaEuro = (n: number) => euro.format(n);

/** "+390451234567" -> "+39 045 1234567" (solo per la lettura; si salva sempre in E.164). */
export function formattaTelefono(t: string | null | undefined): string {
  if (!t) return "";
  const m = /^\+39(\d{3})(\d+)$/.exec(t);
  return m ? `+39 ${m[1]} ${m[2]}` : t;
}

/** Chiave del giorno (aaaa-mm-gg) in ora italiana, per raggruppare gli appuntamenti. */
export function giornoItaliano(d: string | Date): string {
  return new Intl.DateTimeFormat("sv-SE", { timeZone: FUSO }).format(new Date(d));
}

/** Adesso, in ora italiana. */
export const adessoInItalia = (): Dayjs => dayjs().tz(FUSO);

/** Istante del backend (UTC) letto in ora italiana. */
export const inOraItaliana = (d: string | Date): Dayjs => dayjs(d).tz(FUSO);

/** "aaaa-mm-gg hh:mm:ss" scritto in ora italiana -> istante ISO da mandare al backend. */
export const daOraItaliana = (testo: string): string => dayjs.tz(testo, FUSO).toISOString();
