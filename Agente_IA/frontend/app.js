import { renderAssistantExtras } from "./render.js?v=5";
import { renderRichText } from "./format.js?v=5";
import { VoicePlayer } from "./voice.js?v=5";
import { EXAMPLES } from "./examples.js?v=5";
import { createAuth } from "./auth.js?v=5";

const config = window.COMPRATECH_CONFIG || {};
const apiBase = (config.apiBaseUrl || "").replace(/\/$/, "");

const messages = document.querySelector("#messages");
const chatForm = document.querySelector("#chatForm");
const input = document.querySelector("#messageInput");
const sendButton = document.querySelector("#sendButton");
const clearButton = document.querySelector("#clearButton");
const voiceButton = document.querySelector("#voiceButton");
const historyButton = document.querySelector("#historyButton");
const accountButton = document.querySelector("#accountButton");
const botStage = document.querySelector("#botStage");
const botStatus = document.querySelector("#botStatus");
const examplesList = document.querySelector("#examplesList");
const historyDialog = document.querySelector("#historyDialog");
const historyList = document.querySelector("#historyList");
const historyUser = document.querySelector("#historyUser");
const logoutButton = document.querySelector("#logoutButton");
const loginDialog = document.querySelector("#loginDialog");
const loginForm = document.querySelector("#loginForm");
const loginEmail = document.querySelector("#loginEmail");
const loginPassword = document.querySelector("#loginPassword");
const loginMessage = document.querySelector("#loginMessage");
const loginClose = document.querySelector("#loginClose");

const GREETING = "¡Hola! Soy CompraTech. Te ayudo a elegir audífonos, teclados, ratones, monitores, micrófonos y otros periféricos.\nCuéntame qué buscas, para qué lo usarás y cuál es tu presupuesto.";

let sessionId = localStorage.getItem("compratech-session") || crypto.randomUUID();
let voiceEnabled = localStorage.getItem("compratech-voice") !== "off";
let busy = false;
let messageCounter = 0;
let auth = { enabled: false, user: null, async getToken() { return null; } };

const STATUS_LABELS = {
  idle: "Listo para ayudarte",
  thinking: "Analizando tu compra...",
  speaking: "Hablando contigo...",
  paused: "Lectura en pausa",
};

function setBotState(state) {
  botStage.dataset.state = state === "paused" ? "idle" : state;
  botStatus.textContent = STATUS_LABELS[state] || STATUS_LABELS.idle;
}

// --- Voz -------------------------------------------------------------------

const VOICE_LABELS = { idle: "Escuchar", loading: "Cargando", playing: "Pausar", paused: "Continuar" };

// Con ElevenLabs configurado en el servidor, el audio llega de /tts; si falla, voz del navegador.
async function fetchVoiceAudio(text) {
  const headers = { "Content-Type": "application/json" };
  const token = await auth.getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(`${apiBase}/tts`, {
    method: "POST",
    headers,
    body: JSON.stringify({ text }),
  });
  if (!response.ok) throw new Error(`El servidor de voz respondió ${response.status}.`);
  return response.blob();
}

const player = new VoicePlayer((state, owner) => {
  document.querySelectorAll(".voice-control").forEach((control) => {
    setVoiceControl(control, control.dataset.owner === owner ? state : "idle");
  });
  if (!busy) setBotState(state === "playing" || state === "loading" ? "speaking" : state);
}, { fetchAudio: config.ttsEnabled ? fetchVoiceAudio : null });

function svgIcon(paths) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  svg.classList.add("icon");
  svg.innerHTML = paths;
  return svg;
}

function setVoiceControl(control, state) {
  control.dataset.state = state;
  const main = control.querySelector(".voice-main");
  main.querySelector(".voice-label").textContent = VOICE_LABELS[state];
  main.setAttribute("aria-label", `${VOICE_LABELS[state]} la respuesta en voz alta`);
  control.querySelector(".voice-stop").hidden = state === "idle";
}

function createVoiceControl(text, owner) {
  const control = document.createElement("div");
  control.className = "voice-control";
  control.dataset.owner = owner;

  const main = document.createElement("button");
  main.type = "button";
  main.className = "voice-main";
  main.append(
    svgIcon('<path class="i-play" d="M8 5.5v13l10.5-6.5z"/><path class="i-pause" d="M8 5h3v14H8zM13 5h3v14h-3z"/>'),
    Object.assign(document.createElement("span"), { className: "voice-label" }),
  );
  const bars = document.createElement("span");
  bars.className = "voice-bars";
  bars.setAttribute("aria-hidden", "true");
  bars.innerHTML = "<i></i><i></i><i></i><i></i>";
  main.append(bars);
  main.addEventListener("click", () => {
    if (!player.supported) {
      botStatus.textContent = "La voz no está disponible en este navegador";
      return;
    }
    player.toggle(text, owner);
  });

  const stop = document.createElement("button");
  stop.type = "button";
  stop.className = "voice-stop";
  stop.setAttribute("aria-label", "Detener la lectura");
  stop.title = "Detener";
  stop.append(svgIcon('<rect x="7" y="7" width="10" height="10" rx="1.5"/>'));
  stop.addEventListener("click", () => player.stop());

  control.append(main, stop);
  setVoiceControl(control, "idle");
  return control;
}

function updateVoiceButton() {
  voiceButton.classList.toggle("active", voiceEnabled);
  voiceButton.setAttribute("aria-label", voiceEnabled ? "Desactivar lectura automática" : "Activar lectura automática");
  voiceButton.title = voiceEnabled
    ? "Lectura automática activada: las respuestas nuevas se leen en voz alta"
    : "Lectura automática desactivada: usa Escuchar en cada respuesta";
}

function autoSpeak(text, owner) {
  if (voiceEnabled) player.play(text, owner);
}

// --- API -------------------------------------------------------------------

async function apiFetch(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  const token = await auth.getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(`${apiBase}${path}`, { ...options, headers });
  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }
  if (response.status === 401 && auth.enabled) openLogin(payload?.detail);
  if (!response.ok) throw new Error(payload?.detail || `El servidor respondió ${response.status}.`);
  return payload;
}

// --- Mensajes --------------------------------------------------------------

function scrollToBottom() {
  window.requestAnimationFrame(() => {
    messages.scrollTo({ top: messages.scrollHeight, behavior: "smooth" });
  });
}

function appendMessage(role, text, payload = null, { example = false } = {}) {
  const owner = `m${++messageCounter}`;
  const article = document.createElement("article");
  article.className = `message ${role === "user" ? "user-message" : "assistant-message"}`;
  article.id = owner;

  const avatar = document.createElement("div");
  avatar.className = "avatar";
  avatar.textContent = role === "user" ? "TÚ" : "CT";

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  const author = document.createElement("span");
  author.className = "message-author";
  author.textContent = role === "user" ? "Tú" : "CompraTech";
  if (example) {
    const badge = document.createElement("span");
    badge.className = "badge badge-sample";
    badge.textContent = "Ejemplo";
    author.append(badge);
  }
  bubble.append(author);

  if (role === "user") {
    const paragraph = document.createElement("p");
    paragraph.textContent = text;
    bubble.append(paragraph);
  } else {
    bubble.append(renderRichText(text));
    if (payload) {
      bubble.append(...renderAssistantExtras(payload, { planner: config.planner }));
      if (payload.recommendations?.length || payload.comparison) {
        article.classList.add("message-wide");
      }
    }
    const actions = document.createElement("div");
    actions.className = "message-actions";
    actions.append(createVoiceControl(text, owner));
    bubble.append(actions);
  }
  article.append(avatar, bubble);
  messages.append(article);
  scrollToBottom();
  return { article, owner };
}

function exampleChips() {
  const wrap = document.createElement("div");
  wrap.className = "welcome-examples";
  const label = document.createElement("span");
  label.className = "welcome-label";
  label.textContent = "Mira cómo responde:";
  wrap.append(label);
  EXAMPLES.forEach((example) => {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "example-chip";
    chip.textContent = example.titulo;
    chip.addEventListener("click", () => showExample(example.id));
    wrap.append(chip);
  });
  return wrap;
}

function renderWelcome(text = GREETING) {
  const { article } = appendMessage("assistant", text);
  article.classList.add("welcome-message");
  article.querySelector(".message-actions").before(exampleChips());
}

function showExample(id) {
  const example = EXAMPLES.find((item) => item.id === id);
  if (!example || busy) return;
  appendMessage("user", example.pregunta);
  const { owner } = appendMessage("assistant", example.respuesta, example.payload, { example: true });
  autoSpeak(example.respuesta, owner);
}

function renderExamplesPanel() {
  EXAMPLES.forEach((example, index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "example-item";
    const number = document.createElement("span");
    number.className = "example-number";
    number.textContent = String(index + 1).padStart(2, "0");
    const copy = document.createElement("span");
    copy.className = "example-copy";
    const title = document.createElement("strong");
    title.textContent = example.titulo;
    const description = document.createElement("span");
    description.textContent = example.descripcion;
    copy.append(title, description);
    button.append(number, copy);
    button.addEventListener("click", () => showExample(example.id));
    examplesList.append(button);
  });
}

function showTyping() {
  const article = document.createElement("article");
  article.id = "typingMessage";
  article.className = "message assistant-message";
  article.innerHTML = '<div class="avatar">CT</div><div class="bubble"><span class="message-author">CompraTech</span><div class="typing" aria-label="Escribiendo"><i></i><i></i><i></i></div></div>';
  messages.append(article);
  messages.scrollTop = messages.scrollHeight;
}

function removeTyping() {
  document.querySelector("#typingMessage")?.remove();
}

async function sendMessage(text) {
  if (busy || !text.trim()) return;
  if (config.authRequired && !auth.user) {
    openLogin("Inicia sesión para usar el asistente.");
    return;
  }
  busy = true;
  player.stop();
  sendButton.disabled = true;
  appendMessage("user", text.trim());
  input.value = "";
  resizeInput();
  showTyping();
  setBotState("thinking");

  try {
    const payload = await apiFetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text.trim(), session_id: sessionId }),
    });
    removeTyping();
    busy = false;
    setBotState("idle");
    const { owner } = appendMessage("assistant", payload.response, payload);
    autoSpeak(payload.response, owner);
  } catch (error) {
    removeTyping();
    setBotState("idle");
    appendMessage("assistant", `No pude conectarme con el asistente. ${error.message}`);
  } finally {
    busy = false;
    sendButton.disabled = false;
    input.focus();
  }
}

function resizeInput() {
  input.style.height = "auto";
  input.style.height = `${Math.min(input.scrollHeight, 120)}px`;
}

function setSession(id) {
  sessionId = id;
  localStorage.setItem("compratech-session", sessionId);
}

async function startNewConversation(greeting = "Empecemos de nuevo.\n¿Qué periférico necesitas, para qué lo usarás y cuál es tu presupuesto?") {
  player.stop();
  apiFetch(`/sessions/${encodeURIComponent(sessionId)}`, { method: "DELETE" }).catch(() => null);
  setSession(crypto.randomUUID());
  messages.innerHTML = "";
  renderWelcome(greeting);
  setBotState("idle");
}

// --- Historial ---------------------------------------------------------

const dateFormat = new Intl.DateTimeFormat("es-MX", { dateStyle: "medium", timeStyle: "short" });

function historyNotice(text) {
  const item = document.createElement("li");
  item.className = "history-empty";
  item.textContent = text;
  historyList.replaceChildren(item);
}

async function openHistory() {
  historyUser.textContent = auth.user?.email || "";
  historyNotice("Cargando conversaciones...");
  if (!historyDialog.open) historyDialog.showModal();
  try {
    const conversations = await apiFetch("/conversations");
    if (!conversations.length) {
      historyNotice("Todavía no tienes conversaciones guardadas.");
      return;
    }
    historyList.replaceChildren(...conversations.map(renderHistoryItem));
  } catch (error) {
    historyNotice(`No se pudo cargar el historial. ${error.message}`);
  }
}

function renderHistoryItem(conversation) {
  const item = document.createElement("li");
  item.className = "history-item";
  if (conversation.id === sessionId) item.classList.add("is-active");

  const open = document.createElement("button");
  open.type = "button";
  open.className = "history-open";
  const title = document.createElement("span");
  title.className = "history-title";
  title.textContent = conversation.title;
  const date = document.createElement("span");
  date.className = "history-date";
  date.textContent = dateFormat.format(new Date(conversation.updated_at));
  open.append(title, date);
  open.addEventListener("click", () => loadConversation(conversation.id));

  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "history-delete";
  remove.textContent = "✕";
  remove.setAttribute("aria-label", `Borrar conversación: ${conversation.title}`);
  remove.addEventListener("click", async () => {
    if (!window.confirm("¿Borrar esta conversación? No se puede deshacer.")) return;
    try {
      await apiFetch(`/conversations/${conversation.id}`, { method: "DELETE" });
      if (conversation.id === sessionId) await startNewConversation(GREETING);
      await openHistory();
    } catch (error) {
      historyNotice(`No se pudo borrar. ${error.message}`);
    }
  });

  item.append(open, remove);
  return item;
}

async function loadConversation(id, { quiet = false } = {}) {
  try {
    const stored = await apiFetch(`/conversations/${id}/messages`);
    if (quiet && !stored.length) return;
    player.stop();
    setSession(id);
    messages.innerHTML = "";
    if (!stored.length) renderWelcome();
    stored.forEach((item) => {
      appendMessage(item.role, item.content, item.role === "assistant" ? item.payload : null);
    });
    historyDialog.close();
    setBotState("idle");
  } catch (error) {
    if (!quiet) historyNotice(`No se pudo abrir la conversación. ${error.message}`);
  }
}

// --- Inicio de sesión --------------------------------------------------

function openLogin(message = "") {
  loginMessage.textContent = message;
  loginMessage.classList.remove("is-success");
  if (!loginDialog.open) loginDialog.showModal();
  loginEmail.focus();
}

function updateAccountUI() {
  accountButton.hidden = !auth.enabled;
  historyButton.hidden = !auth.user;
  if (auth.user) {
    const name = (auth.user.email || "Cuenta").split("@")[0];
    accountButton.textContent = name.length > 14 ? `${name.slice(0, 13)}…` : name;
    accountButton.title = `Sesión iniciada como ${auth.user.email}`;
    accountButton.classList.add("is-signed-in");
  } else {
    accountButton.textContent = "Entrar";
    accountButton.title = "Iniciar sesión";
    accountButton.classList.remove("is-signed-in");
  }
  loginClose.hidden = Boolean(config.authRequired);
}

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const action = event.submitter?.value || "signin";
  const buttons = loginForm.querySelectorAll("button[type=submit]");
  buttons.forEach((button) => { button.disabled = true; });
  loginMessage.classList.remove("is-success");
  loginMessage.textContent = action === "signup" ? "Creando cuenta..." : "Entrando...";
  try {
    if (action === "signup") {
      const { needsConfirmation } = await auth.signUp(loginEmail.value, loginPassword.value);
      if (needsConfirmation) {
        loginMessage.textContent = "Te enviamos un correo para confirmar tu cuenta. Después inicia sesión.";
        loginMessage.classList.add("is-success");
        return;
      }
    } else {
      await auth.signIn(loginEmail.value, loginPassword.value);
    }
    loginPassword.value = "";
    loginDialog.close();
  } catch (error) {
    loginMessage.textContent = error.message;
  } finally {
    buttons.forEach((button) => { button.disabled = false; });
  }
});

loginDialog.addEventListener("cancel", (event) => {
  if (config.authRequired && !auth.user) event.preventDefault();
});

logoutButton.addEventListener("click", async () => {
  historyDialog.close();
  await auth.signOut();
});

accountButton.addEventListener("click", () => (auth.user ? openHistory() : openLogin()));
historyButton.addEventListener("click", openHistory);
document.querySelectorAll("dialog [data-close]").forEach((button) => {
  button.addEventListener("click", () => button.closest("dialog").close());
});

async function initAuth() {
  auth = await createAuth(config);
  updateAccountUI();
  if (!auth.enabled) return;
  auth.onChange(async (user) => {
    updateAccountUI();
    // Cada cuenta tiene su propio historial: al entrar o salir empezamos limpio.
    await startNewConversation(user ? `Hola, ${user.email}.\n¿Qué periférico buscas hoy?` : GREETING);
    if (!user && config.authRequired) openLogin();
  });
  if (auth.user) {
    await loadConversation(sessionId, { quiet: true });
  } else if (config.authRequired) {
    openLogin();
  }
}

// --- Eventos del chat ---------------------------------------------------

chatForm.addEventListener("submit", (event) => {
  event.preventDefault();
  sendMessage(input.value);
});

input.addEventListener("input", resizeInput);
input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    chatForm.requestSubmit();
  }
});

voiceButton.addEventListener("click", () => {
  voiceEnabled = !voiceEnabled;
  localStorage.setItem("compratech-voice", voiceEnabled ? "on" : "off");
  if (!voiceEnabled) player.stop();
  updateVoiceButton();
});

clearButton.addEventListener("click", () => startNewConversation());

localStorage.setItem("compratech-session", sessionId);
renderExamplesPanel();
renderWelcome();
updateVoiceButton();
resizeInput();
input.focus();
initAuth();
