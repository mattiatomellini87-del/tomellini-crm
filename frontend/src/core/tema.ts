import { createTheme, type MantineColorsTuple } from "@mantine/core";

// Rosso del logo Tomellini (#E30613), al centro della scala.
const rossoTomellini: MantineColorsTuple = [
  "#ffe9ea",
  "#ffd1d3",
  "#fba1a5",
  "#f76d74",
  "#f3424b",
  "#f12731",
  "#e30613",
  "#c9000f",
  "#b4000c",
  "#9d0007",
];

export const tema = createTheme({
  primaryColor: "tomellini",
  primaryShade: 6,
  colors: { tomellini: rossoTomellini },
  black: "#000000",
  fontFamily: "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
  defaultRadius: "sm",
});
