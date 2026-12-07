// Piezas visuales de cada respuesta: traza de agentes/tools, tarjetas y comparación.
// Todo el contenido llega del API, así que se escribe con textContent (nunca innerHTML).

const TYPE_LABELS = {
  audifonos: "Audífonos",
  teclado: "Teclado",
  mouse: "Mouse",
  monitor: "Monitor",
  webcam: "Webcam",
  microfono: "Micrófono",
  control: "Control",
  bocina: "Bocina",
};

const SENTIMENT_LABELS = {
  positivo: "Reseñas positivas",
  neutral: "Reseñas mixtas",
  negativo: "Reseñas negativas",
};

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

function safeUrl(value) {
  try {
    const url = new URL(value, window.location.href);
    return url.protocol === "http:" || url.protocol === "https:" ? url.href : null;
  } catch {
    return null;
  }
}

export function formatPrice(value, currency = "MXN") {
  if (value === null || value === undefined) return null;
  try {
    return new Intl.NumberFormat("es-MX", {
      style: "currency",
      currency,
      maximumFractionDigits: 0,
    }).format(value);
  } catch {
    return `$${value} ${currency}`;
  }
}

function productImage(imageUrl, label, className) {
  const frame = el("div", className);
  const placeholder = el("span", "product-placeholder", (label || "?").slice(0, 2).toUpperCase());
  const src = imageUrl ? safeUrl(imageUrl) : null;
  if (!src) {
    frame.append(placeholder);
    return frame;
  }
  const img = document.createElement("img");
  img.src = src;
  img.alt = label || "Producto";
  img.loading = "lazy";
  img.addEventListener("error", () => img.replaceWith(placeholder), { once: true });
  frame.append(img);
  return frame;
}

const INTENT_LABELS = { buscar: "Buscar y recomendar", comparar: "Comparar" };

// Paso del plan "agente.accion" → chip con el agente en pequeño y la acción legible.
function planStep(step) {
  const [agent, action = ""] = step.includes(".") ? step.split(".", 2) : ["", step];
  if (action === "replanificar") {
    const chip = el("span", "chip chip-replan", "Replanificó");
    chip.title = "Un paso falló y el coordinador buscó un plan nuevo";
    return chip;
  }
  const chip = el("span", "chip chip-step");
  if (agent) chip.append(el("span", "chip-step-agent", agent));
  chip.append(action.replaceAll("_", " "));
  return chip;
}

export function renderTrace(agents = [], tools = [], plan = [], intent = null, planner = "") {
  if (!agents.length && !tools.length && !plan.length) return null;
  const trace = el("div", "trace");
  trace.setAttribute("aria-label", "Agentes y herramientas que participaron");

  if (intent) {
    const row = el("div", "trace-row");
    row.append(el("span", "trace-label", "Intención"));
    row.append(el("span", "chip chip-intent", INTENT_LABELS[intent] || intent));
    trace.append(row);
  }
  if (plan.length) {
    const row = el("div", "trace-row");
    row.append(el("span", "trace-label", planner ? `Plan ${planner.toUpperCase()}` : "Plan"));
    plan.forEach((step, index) => {
      if (index) row.append(el("span", "trace-arrow", "→"));
      row.append(planStep(step));
    });
    trace.append(row);
  }
  if (agents.length) {
    const row = el("div", "trace-row");
    row.append(el("span", "trace-label", "Agentes"));
    agents.forEach((name, index) => {
      if (index) row.append(el("span", "trace-arrow", "→"));
      row.append(el("span", "chip chip-agent", name));
    });
    trace.append(row);
  }
  if (tools.length) {
    const row = el("div", "trace-row");
    row.append(el("span", "trace-label", "Tools"));
    tools.forEach((name) => row.append(el("span", "chip chip-tool", name)));
    trace.append(row);
  }
  return trace;
}

function renderCard(card) {
  const article = el("article", "product-card");
  const typeLabel = TYPE_LABELS[card.tipo] || card.tipo || "Periférico";
  const media = productImage(card.imagen_url, typeLabel, "product-media");
  if (card.es_ejemplo) media.append(el("span", "badge badge-sample", "Ejemplo"));
  article.append(media);

  const body = el("div", "product-body");
  body.append(el("span", "product-meta", [typeLabel, card.marca].filter(Boolean).join(" · ")));
  body.append(el("h4", "product-name", card.nombre));

  const price = formatPrice(card.precio, card.moneda);
  const priceRow = el("div", "product-price-row");
  priceRow.append(el("strong", "product-price", price || "Precio no disponible"));
  if (card.es_ejemplo) {
    priceRow.append(el("span", "product-price-note", "precio de ejemplo"));
  } else if (card.fecha_precio) {
    priceRow.append(el("span", "product-price-note", `consultado ${card.fecha_precio}`));
  }
  body.append(priceRow);

  const why = el("div", "product-why");
  why.append(el("span", "product-why-label", "Por qué te lo recomiendo"));
  why.append(el("p", null, card.motivo));
  body.append(why);

  if (card.caracteristicas?.length) {
    const features = el("ul", "product-features");
    card.caracteristicas.slice(0, 4).forEach((item) => features.append(el("li", null, item)));
    body.append(features);
  }

  const footer = el("div", "product-footer");
  if (typeof card.puntuacion === "number") {
    const score = Math.round(card.puntuacion * 100);
    const meter = el("div", "score");
    meter.title = `Coincidencia con tu petición: ${score}%`;
    const bar = el("span", "score-bar");
    const fill = el("span", "score-fill");
    fill.style.width = `${score}%`;
    bar.append(fill);
    meter.append(bar, el("span", "score-value", `${score}%`));
    footer.append(meter);
  }
  if (card.sentimiento) {
    footer.append(el("span", `sentiment sentiment-${card.sentimiento}`, SENTIMENT_LABELS[card.sentimiento]));
  }
  const link = card.url ? safeUrl(card.url) : null;
  if (link) {
    const anchor = el("a", "product-link", "Ver ficha ↗");
    anchor.href = link;
    anchor.target = "_blank";
    anchor.rel = "noopener noreferrer";
    footer.append(anchor);
  }
  if (footer.childElementCount) body.append(footer);

  article.append(body);
  return article;
}

export function renderCards(cards = []) {
  if (!cards.length) return null;
  const grid = el("div", "product-grid");
  grid.setAttribute("aria-label", "Productos recomendados");
  cards.forEach((card) => grid.append(renderCard(card)));
  return grid;
}

export function renderComparison(comparison) {
  if (!comparison?.productos?.length) return null;
  const section = el("section", "comparison");
  const heading = el("div", "comparison-heading");
  heading.append(el("span", "product-why-label", "Comparación lado a lado"));
  if (comparison.es_ejemplo) heading.append(el("span", "badge badge-sample", "Ejemplo"));
  section.append(heading);

  const scroller = el("div", "comparison-scroll");
  const table = el("table", "comparison-table");
  const thead = el("thead");
  const headRow = el("tr");
  headRow.append(el("th", "comparison-corner", "Criterio"));
  comparison.productos.forEach((product) => {
    const isWinner = product.id && product.id === comparison.ganador_id;
    const th = el("th", isWinner ? "is-winner" : null);
    th.scope = "col";
    if (isWinner) th.append(el("span", "badge badge-winner", "Recomendado"));
    th.append(productImage(product.imagen_url, product.nombre, "comparison-media"));
    th.append(el("span", "comparison-name", product.nombre));
    const price = formatPrice(product.precio, product.moneda);
    if (price) th.append(el("span", "comparison-price", price));
    headRow.append(th);
  });
  thead.append(headRow);

  const tbody = el("tbody");
  comparison.criterios.forEach((criterion) => {
    const row = el("tr");
    const th = el("th", null, criterion);
    th.scope = "row";
    row.append(th);
    comparison.productos.forEach((product) => {
      const isWinner = product.id && product.id === comparison.ganador_id;
      row.append(el("td", isWinner ? "is-winner" : null, product.valores?.[criterion] ?? "—"));
    });
    tbody.append(row);
  });
  table.append(thead, tbody);
  scroller.append(table);
  section.append(scroller);

  if (comparison.resumen) section.append(el("p", "comparison-summary", comparison.resumen));
  return section;
}

// Devuelve los bloques extra de una respuesta del asistente (en orden de lectura).
export function renderAssistantExtras(payload = {}, { planner = "" } = {}) {
  return [
    renderComparison(payload.comparison),
    renderCards(payload.recommendations),
    renderTrace(payload.agents_used, payload.tools_used, payload.plan, payload.intent, planner),
  ].filter(Boolean);
}
