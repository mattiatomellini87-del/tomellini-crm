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
