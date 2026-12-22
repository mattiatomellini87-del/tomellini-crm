import montserrat from "@fontsource-variable/montserrat/files/montserrat-latin-wght-normal.woff2?inline";

const STILE = `<style>@font-face{font-family:"M";src:url("${montserrat}") format("woff2");font-weight:100 900}text{font-family:"M",sans-serif}</style>`;

/** Disegno SVG del backend come immagine (niente HTML iniettato nella pagina). Le quote sono in Montserrat: il
 *  carattere si mette dentro l'SVG, perché un'immagine non vede i caratteri della pagina. */
export const immagineSvg = (svg: string) => `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg.replace(/<svg[^>]*>/, (apertura) => apertura + STILE))}`;
