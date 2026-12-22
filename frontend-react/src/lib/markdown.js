// Minimal, safe parsing of the analysis text: pipe tables become real tables, the rest stays text.
// Output is rendered by React as plain text, so nothing from the model is ever injected as HTML.

const clean = (text) => String(text).replace(/\*\*|__|`/g, "").replace(/^#+\s*/, "").trim();
const cells = (line) => line.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => clean(c));
const isRow = (line) => /^\s*\|.*\|\s*$/.test(line);
const isSeparator = (line) => isRow(line) && /^[\s|:-]+$/.test(line) && line.includes("-");

export function parseAnalysis(text) {
  const lines = String(text || "").split(/\r?\n/);
  const tables = [];
  const prose = [];
  for (let i = 0; i < lines.length; i += 1) {
    if (isRow(lines[i]) && i + 1 < lines.length && isSeparator(lines[i + 1])) {
      const head = cells(lines[i]);
      const rows = [];
      i += 2;
      while (i < lines.length && isRow(lines[i])) {
        const row = cells(lines[i]);
        rows.push(head.map((_, c) => row[c] ?? ""));
        i += 1;
      }
      i -= 1;
      tables.push({ head, rows });
    } else if (lines[i].trim()) {
      prose.push(clean(lines[i]));
    }
  }
  return { tables, prose: prose.join(" ") };
}
