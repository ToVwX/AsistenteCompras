import { renderAssistantExtras } from "./render.js";
import { createAuth } from "./auth.js";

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

const GREETING = "¡Hola! Puedo ayudarte a elegir audífonos, teclados, ratones, monitores, micrófonos y otros periféricos. ¿Qué estás buscando y cuál es tu presupuesto?";

let sessionId = localStorage.getItem("compratech-session") || crypto.randomUUID();
let voiceEnabled = localStorage.getItem("compratech-voice") !== "off";
let busy = false;
let auth = { enabled: false, user: null, async getToken() { return null; } };

function setBotState(state) {
  const labels = {
    idle: "Listo para ayudarte",
    thinking: "Analizando tu compra...",
    speaking: "Hablando contigo...",
  };
  botStage.dataset.state = state;
  botStatus.textContent = labels[state] || labels.idle;
}

function updateVoiceButton() {
  voiceButton.classList.toggle("active", voiceEnabled);
  voiceButton.setAttribute("aria-label", voiceEnabled ? "Desactivar voz" : "Activar voz");
}

// Limpia el texto para que la voz no lea símbolos de Markdown ni emojis.
function limpiarParaVoz(texto) {
  return texto
    // títulos tipo ### Título
    .replace(/^\s*#{1,6}\s*/gm, "")
    // viñetas al inicio de línea
    .replace(/^\s*[*\-•∗＊✱]\s+/gm, "")
    // listas numeradas 1. 2. 3.
    .replace(/^\s*\d+\.\s+/gm, "")
    // saltos de línea a pausa natural
    .replace(/\n{2,}/g, ". ")
    .replace(/\n/g, ", ")
    // deja solo letras, números, espacios y puntuación normal
    .replace(/[^\p{L}\p{N}\p{M}\s.,;:¿?¡!()%$\/'"-]/gu, "")
    // evita pausas dobles
    .replace(/\.\s*\./g, ".")
    .replace(/:\s*\./g, ":")
    .replace(/\s+/g, " ")
    .trim();
}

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

function appendMessage(role, text, payload = null) {
  const article = document.createElement("article");
  article.className = `message ${role === "user" ? "user-message" : "assistant-message"}`;

  const avatar = document.createElement("div");
  avatar.className = "avatar";
  avatar.textContent = role === "user" ? "TÚ" : "CT";

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  const author = document.createElement("span");
  author.className = "message-author";
  author.textContent = role === "user" ? "Tú" : "CompraTech";
  const paragraph = document.createElement("p");
  paragraph.textContent = text;

  bubble.append(author, paragraph);
  if (role !== "user") {
    if (payload) {
      const extras = renderAssistantExtras(payload);
      bubble.append(...extras);
      if (payload.recommendations?.length || payload.comparison) {
        article.classList.add("message-wide");
      }
    }
    const actions = document.createElement("div");
    actions.className = "message-actions";
    const listenButton = document.createElement("button");
    listenButton.type = "button";
    listenButton.className = "speak-message";
    listenButton.textContent = "◖)) Escuchar";
    listenButton.setAttribute("aria-label", "Escuchar respuesta de CompraTech");
    listenButton.addEventListener("click", () => {
      voiceEnabled = true;
      localStorage.setItem("compratech-voice", "on");
      updateVoiceButton();
      speak(text, true);
    });
    actions.append(listenButton);
    bubble.append(actions);
  }
  article.append(avatar, bubble);
  messages.append(article);
  window.requestAnimationFrame(() => {
    messages.scrollTo({ top: messages.scrollHeight, behavior: "smooth" });
  });
  return article;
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

async function preferredSpanishVoice() {
  if (!("speechSynthesis" in window)) return null;
  let voices = window.speechSynthesis.getVoices();
  if (!voices.length) {
    await new Promise((resolve) => {
      const timer = window.setTimeout(resolve, 900);
      window.speechSynthesis.addEventListener("voiceschanged", () => {
        window.clearTimeout(timer);
        resolve();
      }, { once: true });
    });
    voices = window.speechSynthesis.getVoices();
  }
  const normalizeLanguage = (voice) => voice.lang.toLowerCase().replace("_", "-");
  const mexicanVoices = voices.filter((voice) => {
    const name = voice.name.toLowerCase();
    return normalizeLanguage(voice) === "es-mx"
      || name.includes("mexico")
      || name.includes("méxico");
  });

  return mexicanVoices.find((voice) => voice.name.toLowerCase().includes("dalia"))
    || mexicanVoices.find((voice) => voice.name.toLowerCase().includes("jorge"))
    || mexicanVoices[0]
    || null;
}

async function speak(text, force = false) {
  // Texto limpio: sin asteriscos, almohadillas, viñetas ni emojis.
  const textoVoz = limpiarParaVoz(text);
  console.log("TEXTO QUE SE LEE:", textoVoz);

  if (!voiceEnabled && !force) {
    const duration = Math.min(7000, Math.max(1800, textoVoz.length * 22));
    setBotState("speaking");
    window.setTimeout(() => setBotState("idle"), duration);
    return;
  }

  if (!("speechSynthesis" in window)) {
    botStatus.textContent = "La voz no está disponible en este navegador";
    return;
  }

  window.speechSynthesis.cancel();
  const selectedVoice = await preferredSpanishVoice();

  const utterance = new SpeechSynthesisUtterance(textoVoz);
  // Fuerza el motor de voz a pronunciar con la configuración regional de México.
  utterance.lang = "es-MX";
  if (selectedVoice) {
    utterance.voice = selectedVoice;
  }
  utterance.rate = 0.98;
  utterance.pitch = 1;
  utterance.volume = 1;
  utterance.onstart = () => setBotState("speaking");
  utterance.onend = () => setBotState("idle");
  utterance.onerror = () => {
    setBotState("idle");
    botStatus.textContent = "Pulsa Escuchar para reproducir la respuesta";
  };
  window.speechSynthesis.speak(utterance);
  window.setTimeout(() => window.speechSynthesis.resume(), 200);
}

async function sendMessage(text) {
  if (busy || !text.trim()) return;
  if (config.authRequired && !auth.user) {
    openLogin("Inicia sesión para usar el asistente.");
    return;
  }
  busy = true;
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
    appendMessage("assistant", payload.response, payload);
    speak(payload.response);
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

async function startNewConversation(greeting = "Empecemos de nuevo. ¿Qué periférico necesitas y cuál es tu presupuesto?") {
  window.speechSynthesis?.cancel();
  apiFetch(`/sessions/${encodeURIComponent(sessionId)}`, { method: "DELETE" }).catch(() => null);
  setSession(crypto.randomUUID());
  messages.innerHTML = "";
  appendMessage("assistant", greeting);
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
    window.speechSynthesis?.cancel();
    setSession(id);
    messages.innerHTML = "";
    if (!stored.length) appendMessage("assistant", GREETING);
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
    await startNewConversation(user ? `Hola, ${user.email}. ¿Qué periférico buscas hoy?` : GREETING);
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

document.querySelectorAll("[data-prompt]").forEach((button) => {
  button.addEventListener("click", () => sendMessage(button.dataset.prompt));
});

voiceButton.addEventListener("click", () => {
  voiceEnabled = !voiceEnabled;
  localStorage.setItem("compratech-voice", voiceEnabled ? "on" : "off");
  if (!voiceEnabled) {
    window.speechSynthesis?.cancel();
    setBotState("idle");
  }
  updateVoiceButton();
});

clearButton.addEventListener("click", () => startNewConversation());

localStorage.setItem("compratech-session", sessionId);
updateVoiceButton();
resizeInput();
input.focus();
initAuth();
