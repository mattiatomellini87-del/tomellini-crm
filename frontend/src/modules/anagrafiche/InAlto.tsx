import type { ReactNode } from "react";
import { createPortal } from "react-dom";

/** Mette i pulsanti di un riquadro nella barra fissa in alto della scheda (spec 09 §4.5). */
export function InAlto({ barra, children }: { barra: HTMLElement | null; children: ReactNode }) {
  return barra ? createPortal(children, barra) : null;
}
