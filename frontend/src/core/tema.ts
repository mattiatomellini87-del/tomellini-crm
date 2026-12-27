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

// Un significato per colore (specifica 09, §4.5): blu = si lavora qui, verde = a buon fine, arancione = aspetta te, rosso = elimina o errore.
const blu: MantineColorsTuple = [
  "#e8f1fd",
  "#d0e2fa",
  "#a1c4f4",
  "#6fa3ed",
  "#4687e6",
  "#2b74e0",
  "#1b62cc",
  "#1453b0",
  "#0e4594",
  "#083675",
];
const verde: MantineColorsTuple = [
  "#e6f6ec",
  "#ccebd8",
  "#9bd8b2",
  "#66c38a",
  "#3cb069",
  "#22a154",
  "#178344",
  "#106c37",
  "#0a572b",
  "#05421f",
];
const arancione: MantineColorsTuple = [
  "#fff2e2",
  "#ffe3c4",
  "#ffc88c",
  "#ffab50",
  "#fb9223",
  "#ee7d08",
  "#c65f00",
  "#a94f00",
  "#8b4000",
  "#6e3200",
];
const rosso: MantineColorsTuple = [
  "#fdecec",
  "#f9d6d6",
  "#f0abab",
  "#e67d7d",
  "#dc5656",
  "#d23c3c",
  "#c22626",
  "#a81c1c",
  "#8d1414",
  "#720d0d",
];

export const tema = createTheme({
  primaryColor: "blue",
  primaryShade: 6,
  colors: { tomellini: rossoTomellini, blue: blu, green: verde, orange: arancione, red: rosso },
  black: "#000000",
  fontFamily: "'Montserrat Variable', Montserrat, sans-serif",
  fontFamilyMonospace: "'Montserrat Variable', Montserrat, sans-serif",
  headings: {
    fontFamily: "'Montserrat Variable', Montserrat, sans-serif",
    sizes: { h2: { fontSize: "16px" }, h3: { fontSize: "14px" }, h4: { fontSize: "13px" } },
  },
  fontSizes: { xs: "11px", sm: "12px", md: "12px", lg: "14px", xl: "16px" },
  spacing: { xs: "6px", sm: "8px", md: "10px", lg: "14px", xl: "20px" },
  components: {
    Button: { defaultProps: { size: "compact-sm" } },
    Select: { defaultProps: { size: "xs" } },
    MultiSelect: { defaultProps: { size: "xs" } },
    TextInput: { defaultProps: { size: "xs" } },
    NumberInput: { defaultProps: { size: "xs" } },
    Textarea: { defaultProps: { size: "xs" } },
    DateInput: { defaultProps: { size: "xs" } },
    DateTimePicker: { defaultProps: { size: "xs" } },
    DatePickerInput: { defaultProps: { size: "xs" } },
    PasswordInput: { defaultProps: { size: "xs" } },
    FileInput: { defaultProps: { size: "xs" } },
    ColorInput: { defaultProps: { size: "xs" } },
    Checkbox: { defaultProps: { size: "xs" } },
    Badge: { defaultProps: { size: "sm" } },
    Table: { defaultProps: { fz: "xs", verticalSpacing: 3, horizontalSpacing: 6 } },
    Input: { styles: { input: { "--input-height": "24px", minHeight: 24 } } },
  },
  defaultRadius: "sm",
});
