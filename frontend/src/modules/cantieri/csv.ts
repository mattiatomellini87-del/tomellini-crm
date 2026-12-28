/** Scarica un CSV per Excel (separatore ";", BOM per gli accenti). */
export function scaricaCsv(nome: string, righe: (string | number | null | undefined)[][]) {
  const testo = righe
    .map((r) => r.map((v) => `"${String(v ?? "").replace(/"/g, '""')}"`).join(";"))
    .join("\r\n");
  const url = URL.createObjectURL(new Blob(["\ufeff" + testo], { type: "text/csv;charset=utf-8" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = nome;
  a.click();
  URL.revokeObjectURL(url);
}
