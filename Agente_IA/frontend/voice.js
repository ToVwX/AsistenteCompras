// Lectura en voz alta con controles de reproducir, pausar, continuar y detener.
// El texto se divide en frases: así la pausa funciona en todos los navegadores y Chrome no
// corta las respuestas largas (detiene cualquier lectura de más de ~15 segundos).

// Limpia el texto para que la voz no lea símbolos de Markdown ni emojis.
export function limpiarParaVoz(texto) {
  return texto
    // títulos tipo ### Título
    .replace(/^\s*#{1,6}\s*/gm, "")
    // viñetas al inicio de línea
    .replace(/^\s*[*\-•∗＊✱]\s+/gm, "")
    // listas numeradas 1. 2. 3.
    .replace(/^\s*\d+\.\s+/gm, "")
    // filas separadoras de tablas |---|---|
    .replace(/^\s*\|?[\s:|-]+\|[\s:|-]*$/gm, "")
    // celdas de tabla: cada columna es una pausa
    .replace(/\s*\|\s*/g, ", ")
    // saltos de línea a pausa natural
    .replace(/\n{2,}/g, ". ")
    .replace(/\n/g, ". ")
    // deja solo letras, números, espacios y puntuación normal
    .replace(/[^\p{L}\p{N}\p{M}\s.,;:¿?¡!()%$\/'"-]/gu, "")
    // evita pausas dobles
    .replace(/^[\s,.]+/, "")
    .replace(/([.,;:])\s*[.,]/g, "$1")
    .replace(/\s+/g, " ")
    .trim();
}

function splitIntoChunks(text, maxLength = 220) {
  const sentences = text.match(/[^.!?;]+[.!?;]*\s*/g) || [text];
  const chunks = [];
  let current = "";
  for (const sentence of sentences) {
    if ((current + sentence).length > maxLength && current) {
      chunks.push(current.trim());
      current = "";
    }
    current += sentence;
  }
  if (current.trim()) chunks.push(current.trim());
  return chunks;
}

export async function preferredSpanishVoice() {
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

export class VoicePlayer {
  // fetchAudio(texto) -> Promise<Blob>: voz de ElevenLabs servida por el backend (/tts).
  // Si no se pasa o falla, se usa la voz del navegador.
  constructor(onChange = () => {}, { fetchAudio = null } = {}) {
    this.onChange = onChange;
    this.fetchAudio = fetchAudio;
    this.browserVoice = "speechSynthesis" in window;
    this.supported = this.browserVoice || Boolean(fetchAudio);
    this.state = "idle"; // idle | loading | playing | paused
    this.owner = null;   // id del mensaje que se está leyendo
    this.chunks = [];
    this.index = 0;
    this.generation = 0; // invalida los eventos de lecturas canceladas
    this.audio = null;
    this.audioUrls = new Map(); // owner -> URL del MP3 ya descargado (no gasta créditos otra vez)
  }

  #setState(state) {
    this.state = state;
    this.onChange(state, this.owner);
  }

  async play(text, owner) {
    if (!this.supported) return false;
    this.stop();
    this.owner = owner;
    const clean = limpiarParaVoz(text);
    if (this.fetchAudio && await this.#playAudio(clean, owner)) return true;
    if (this.owner !== owner) return false; // el usuario detuvo o cambió de mensaje mientras cargaba
    if (!this.browserVoice) {
      this.stop();
      return false;
    }
    this.chunks = splitIntoChunks(clean);
    this.index = 0;
    this.voice = await preferredSpanishVoice();
    this.#speakCurrent();
    return true;
  }

  async #playAudio(text, owner) {
    const generation = this.generation;
    let url = this.audioUrls.get(owner);
    if (!url) {
      this.#setState("loading");
      try {
        url = URL.createObjectURL(await this.fetchAudio(text));
        this.audioUrls.set(owner, url);
      } catch (error) {
        console.warn("Voz de ElevenLabs no disponible, se usa la del navegador:", error);
        this.fetchAudio = null; // evita esperar el mismo error en cada mensaje
        return false;
      }
    }
    if (generation !== this.generation) return true; // cancelado mientras descargaba
    const audio = new Audio(url);
    this.audio = audio;
    audio.onended = () => {
      if (this.audio !== audio) return;
      this.audio = null;
      this.owner = null;
      this.#setState("idle");
    };
    audio.onerror = audio.onended;
    try {
      await audio.play();
    } catch (error) {
      // El navegador puede bloquear el audio automático hasta que el usuario haga clic.
      if (this.audio === audio) {
        this.audio = null;
        this.owner = null;
        this.#setState("idle");
      }
      return true;
    }
    if (this.audio === audio) this.#setState("playing");
    return true;
  }

  #speakCurrent() {
    const generation = ++this.generation;
    window.speechSynthesis.cancel();
    if (this.index >= this.chunks.length) {
      this.owner = null;
      this.#setState("idle");
      return;
    }
    const utterance = new SpeechSynthesisUtterance(this.chunks[this.index]);
    // Fuerza el motor de voz a pronunciar con la configuración regional de México.
    utterance.lang = "es-MX";
    if (this.voice) utterance.voice = this.voice;
    utterance.rate = 0.98;
    utterance.onend = () => {
      if (generation !== this.generation) return;
      this.index += 1;
      this.#speakCurrent();
    };
    utterance.onerror = (event) => {
      if (generation !== this.generation || event.error === "interrupted" || event.error === "canceled") return;
      this.owner = null;
      this.#setState("idle");
    };
    window.speechSynthesis.speak(utterance);
    if (this.state !== "playing") this.#setState("playing");
  }

  // Pausar corta la frase actual; al continuar se repite desde el inicio de esa frase.
  pause() {
    if (this.state !== "playing") return;
    if (this.audio) {
      this.audio.pause();
    } else {
      this.generation += 1;
      window.speechSynthesis.cancel();
    }
    this.#setState("paused");
  }

  resume() {
    if (this.state !== "paused") return;
    if (this.audio) {
      this.audio.play().then(() => this.#setState("playing")).catch(() => this.stop());
      return;
    }
    this.#speakCurrent();
  }

  stop() {
    if (!this.supported) return;
    this.generation += 1;
    if (this.audio) {
      const audio = this.audio;
      this.audio = null;
      audio.pause();
    }
    if (this.browserVoice) window.speechSynthesis.cancel();
    if (this.state !== "idle") {
      this.#setState("idle");
    }
    this.owner = null;
  }

  // Botón principal de cada mensaje: reproducir, pausar o continuar según el estado.
  toggle(text, owner) {
    if (this.owner === owner && this.state === "loading") return this.stop();
    if (this.owner === owner && this.state === "playing") return this.pause();
    if (this.owner === owner && this.state === "paused") return this.resume();
    return this.play(text, owner);
  }
}
