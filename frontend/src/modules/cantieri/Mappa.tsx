import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

const PIN = L.divIcon({
  className: "",
  html: '<div style="width:18px;height:18px;border-radius:50%;background:#1c7ed6;border:3px solid #fff;box-shadow:0 0 4px #0008"></div>',
  iconSize: [18, 18],
  iconAnchor: [9, 9],
});
const VERONA: L.LatLngTuple = [45.4384, 10.9916];

/** Mappa OpenStreetMap con il punto del cantiere: si sposta trascinando il pin o con un clic (Mattia, 26/12/2026). */
export function Mappa({
  lat,
  lng,
  raggio,
  onSposta,
  altezza = 260,
}: {
  lat: number | null;
  lng: number | null;
  raggio?: number;
  onSposta?: (lat: number, lng: number) => void;
  altezza?: number;
}) {
  const contenitore = useRef<HTMLDivElement>(null);
  const mappa = useRef<L.Map | null>(null);
  const pin = useRef<L.Marker | null>(null);
  const cerchio = useRef<L.Circle | null>(null);
  const sposta = useRef(onSposta);
  sposta.current = onSposta;

  useEffect(() => {
    if (!contenitore.current) return;
    const m = L.map(contenitore.current, { attributionControl: true }).setView(VERONA, 11);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "© OpenStreetMap" }).addTo(m);
    m.on("click", (e: L.LeafletMouseEvent) => sposta.current?.(e.latlng.lat, e.latlng.lng));
    mappa.current = m;
    return () => {
      m.remove();
      mappa.current = null;
      pin.current = null;
      cerchio.current = null;
    };
  }, []);

  useEffect(() => {
    const m = mappa.current;
    if (!m) return;
    if (lat === null || lng === null) {
      pin.current?.remove();
      cerchio.current?.remove();
      pin.current = null;
      cerchio.current = null;
      return;
    }
    const punto: L.LatLngTuple = [lat, lng];
    if (!pin.current) {
      pin.current = L.marker(punto, { icon: PIN, draggable: !!sposta.current }).addTo(m);
      pin.current.on("dragend", () => {
        const p = pin.current!.getLatLng();
        sposta.current?.(p.lat, p.lng);
      });
      m.setView(punto, 17);
    } else pin.current.setLatLng(punto);
    if (raggio) {
      if (!cerchio.current) cerchio.current = L.circle(punto, { radius: raggio, color: "#1c7ed6", weight: 1, fillOpacity: 0.08 }).addTo(m);
      else cerchio.current.setLatLng(punto).setRadius(raggio);
    }
  }, [lat, lng, raggio]);

  return <div ref={contenitore} style={{ height: altezza, borderRadius: 6, zIndex: 0 }} />;
}
