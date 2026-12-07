// Convierte el texto del agente (Markdown sencillo) en bloques limpios: secciones con título,
// listas, tablas y negritas, sin mostrar los símbolos (#, *, |, emojis).
// Todo se construye con textContent, así que el texto del modelo nunca se interpreta como HTML.

const EMOJI = /[\p{Extended_Pictographic}\u{FE0F}\u{200D}\u{20E3}]/gu;
const HIGHLIGHT_HEADINGS = /recomend|conclusi|veredicto|mi elecci|en resumen/i;

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function cleanLine(line) {
  return line.replace(EMOJI, "").replace(/\s+$/, "");
}

// Negritas, cursivas y código en línea → <strong>/<em>; enlaces → solo el texto.
function appendInline(parent, text) {
  const pattern = /(\*\*|__)(.+?)\1|`([^`]+)`|\[([^\]]+)\]\([^)]+\)|(?<![\w*])\*(?!\s)([^*]+?)\*(?!\w)|(?<![\w_])_(?!\s)([^_]+?)_(?!\w)/g;
  let last = 0;
  for (const match of text.matchAll(pattern)) {
    if (match.index > last) parent.append(text.slice(last, match.index));
    if (match[2] !== undefined) parent.append(el("strong", null, match[2]));
    else if (match[3] !== undefined) parent.append(el("span", "rt-code", match[3]));
    else if (match[4] !== undefined) parent.append(match[4]);
    else parent.append(el("em", null, match[5] ?? match[6]));
    last = match.index + match[0].length;
  }
  if (last < text.length) parent.append(text.slice(last));
  // Símbolos sueltos que quedaron sin pareja.
  parent.childNodes.forEach((node) => {
    if (node.nodeType === Node.TEXT_NODE) node.textContent = node.textContent.replace(/\*\*|__|(^|\s)[#*](?=\s)/g, "$1");
  });
  return parent;
}

function parseTableRow(line) {
  return line.replace(/^\s*\|/, "").replace(/\|\s*$/, "").split("|").map((cell) => cell.trim());
}

function buildTable(rows) {
  const wrap = el("div", "rt-table-wrap");
  const table = el("table", "rt-table");
  const [head, ...body] = rows;
  const thead = el("thead");
  const headRow = el("tr");
  head.forEach((cell) => headRow.append(appendInline(el("th"), cell)));
  thead.append(headRow);
  const tbody = el("tbody");
  body.forEach((cells) => {
    const tr = el("tr");
    cells.forEach((cell) => tr.append(appendInline(el("td"), cell)));
    tbody.append(tr);
  });
  table.append(thead, tbody);
  wrap.append(table);
  return wrap;
}

// Una línea en negritas sola ("**Opciones**" o "**Opciones:**") también es un título.
function headingText(line) {
  const markdown = line.match(/^\s*#{1,6}\s+(.+?)\s*#*\s*$/);
  if (markdown) return markdown[1].replace(/\*\*|__/g, "").replace(/:$/, "");
  const bold = line.match(/^\s*(\*\*|__)([^*_]{2,70}?)\1\s*:?\s*$/);
  if (bold) return bold[2].replace(/:$/, "");
  return null;
}

export function renderRichText(text = "") {
  const root = el("div", "rich-text");
  const lines = String(text).replace(/\r\n?/g, "\n").split("\n").map(cleanLine);

  let section = el("section", "rt-section");
  root.append(section);
  let list = null;
  let paragraph = null;
  let tableRows = null;

  const closeBlocks = () => {
    list = null;
    paragraph = null;
    if (tableRows) {
      if (tableRows.length > 1) section.append(buildTable(tableRows));
      tableRows = null;
    }
  };

  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line || /^(-{3,}|\*{3,}|_{3,})$/.test(line)) {
      closeBlocks();
      continue;
    }

    if (line.startsWith("|") && line.indexOf("|", 1) > 0) {
      if (/^\|?\s*:?-{2,}/.test(line)) continue; // fila separadora |---|---|
      if (!tableRows) {
        closeBlocks();
        tableRows = [];
      }
      tableRows.push(parseTableRow(line));
      continue;
    }
    if (tableRows) closeBlocks();

    const title = headingText(line);
    if (title) {
      closeBlocks();
      if (section.childElementCount === 0) section.remove();
      section = el("section", "rt-section");
      if (HIGHLIGHT_HEADINGS.test(title)) section.classList.add("rt-highlight");
      section.append(el("h4", "rt-heading", title));
      root.append(section);
      continue;
    }

    const bullet = line.match(/^[-*•∗＊✱+]\s+(.*)$/);
    const numbered = line.match(/^(\d+)[.)]\s+(.*)$/);
    if (bullet || numbered) {
      const tag = numbered ? "ol" : "ul";
      if (!list || list.tagName.toLowerCase() !== tag) {
        paragraph = null;
        list = el(tag, `rt-list rt-${tag}`);
        if (numbered && numbered[1] !== "1") list.start = Number(numbered[1]);
        section.append(list);
      }
      list.append(appendInline(el("li"), (bullet ? bullet[1] : numbered[2]).trim()));
      continue;
    }

    const quote = line.match(/^>\s?(.*)$/);
    const content = quote ? quote[1] : line;
    // Una línea suelta justo después de una lista continúa el último punto.
    if (list && rawLine.startsWith(" ")) {
      appendInline(list.lastElementChild, ` ${content}`);
      continue;
    }
    // Los modelos usan un salto de línea simple para separar ideas: cada línea es un párrafo.
    list = null;
    paragraph = el("p", quote ? "rt-note" : "rt-paragraph");
    section.append(appendInline(paragraph, content));
  }
  closeBlocks();
  if (section.childElementCount === 0) section.remove();
  return root;
}
