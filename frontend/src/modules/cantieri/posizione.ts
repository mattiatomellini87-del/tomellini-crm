export interface Punto {
  lat: number;
  lng: number;
}

/** Distanza in metri tra due punti (formula dell'emisenoverso). */
export function distanza(a: Punto, b: Punto): number {
  const r = (g: number) => (g * Math.PI) / 180;
  const h = Math.sin(r(b.lat - a.lat) / 2) ** 2 + Math.cos(r(a.lat)) * Math.cos(r(b.lat)) * Math.sin(r(b.lng - a.lng) / 2) ** 2;
  return 2 * 6371000 * Math.asin(Math.sqrt(h));
}

/** Posizione del telefono letta una volta sola, al tocco. Resta sul telefono (decisione del 04/12/2026). */
export function posizioneAdesso(): Promise<Punto | null> {
  return new Promise((risolvi) => {
    if (!navigator.geolocation) return risolvi(null);
    navigator.geolocation.getCurrentPosition(
      (p) => risolvi({ lat: p.coords.latitude, lng: p.coords.longitude }),
      () => risolvi(null),
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 60000 },
    );
  });
}

/** Posizione GPS scritta in una foto JPEG (EXIF), se il telefono non l'ha tolta. */
export async function posizioneNellaFoto(file: File): Promise<Punto | null> {
  if (!/jpe?g$/i.test(file.type) && !/\.jpe?g$/i.test(file.name)) return null;
  const v = new DataView(await file.slice(0, 256 * 1024).arrayBuffer());
  if (v.byteLength < 4 || v.getUint16(0) !== 0xffd8) return null;
  let o = 2;
  while (o + 4 < v.byteLength) {
    const marcatore = v.getUint16(o);
    const lunghezza = v.getUint16(o + 2);
    if (marcatore === 0xffe1 && v.getUint32(o + 4) === 0x45786966) return leggiGps(v, o + 10);
    if ((marcatore & 0xff00) !== 0xff00) return null;
    o += 2 + lunghezza;
  }
  return null;
}

function leggiGps(v: DataView, t: number): Punto | null {
  if (t + 8 > v.byteLength) return null;
  const le = v.getUint16(t) === 0x4949;
  const u16 = (o: number) => v.getUint16(t + o, le);
  const u32 = (o: number) => v.getUint32(t + o, le);
  const voci = (ifd: number) => {
    const n = u16(ifd);
    return Array.from({ length: n }, (_, i) => ifd + 2 + i * 12).filter((e) => t + e + 12 <= v.byteLength);
  };
  const gpsIfd = voci(u32(4)).find((e) => u16(e) === 0x8825);
  if (gpsIfd === undefined) return null;
  const campi: Record<number, number> = {};
  for (const e of voci(u32(gpsIfd + 8))) campi[u16(e)] = e;
  const gradi = (tag: number) => {
    const e = campi[tag];
    if (e === undefined) return null;
    const base = u32(e + 8);
    const raz = (k: number) => u32(base + k * 8) / (u32(base + k * 8 + 4) || 1);
    return raz(0) + raz(1) / 60 + raz(2) / 3600;
  };
  const verso = (tag: number) => (campi[tag] !== undefined ? String.fromCharCode(v.getUint8(t + campi[tag] + 8)) : "");
  const lat = gradi(2);
  const lng = gradi(4);
  if (lat === null || lng === null || (lat === 0 && lng === 0)) return null;
  return { lat: verso(1) === "S" ? -lat : lat, lng: verso(3) === "W" ? -lng : lng };
}
