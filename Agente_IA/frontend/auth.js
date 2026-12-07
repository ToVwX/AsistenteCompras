// Supabase Auth en el navegador. Solo usa la clave pública (anon key); el API valida
// el token en cada petición y Supabase aplica RLS a las tablas del historial.

const SUPABASE_CDN = "https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2/+esm";

const disabledAuth = {
  enabled: false,
  user: null,
  async getToken() { return null; },
  onChange() {},
  async signIn() { throw new Error("El inicio de sesión no está configurado."); },
  async signUp() { throw new Error("El inicio de sesión no está configurado."); },
  async signOut() {},
};

const ERROR_MESSAGES = {
  "Invalid login credentials": "Correo o contraseña incorrectos.",
  "Email not confirmed": "Confirma tu correo antes de iniciar sesión.",
  "User already registered": "Ya existe una cuenta con ese correo.",
};

function friendlyError(error) {
  return new Error(ERROR_MESSAGES[error?.message] || error?.message || "No se pudo completar la acción.");
}

export async function createAuth(config) {
  if (!config.supabaseUrl || !config.supabaseAnonKey) return disabledAuth;

  let client;
  try {
    const { createClient } = await import(SUPABASE_CDN);
    client = createClient(config.supabaseUrl, config.supabaseAnonKey);
  } catch (error) {
    console.error("No se pudo cargar Supabase", error);
    return disabledAuth;
  }

  const listeners = new Set();
  const { data } = await client.auth.getSession();
  const auth = {
    enabled: true,
    user: data.session?.user ?? null,
    async getToken() {
      const { data: current } = await client.auth.getSession();
      return current.session?.access_token ?? null;
    },
    onChange(callback) { listeners.add(callback); },
    async signIn(email, password) {
      const { error } = await client.auth.signInWithPassword({ email, password });
      if (error) throw friendlyError(error);
    },
    async signUp(email, password) {
      const { data: result, error } = await client.auth.signUp({ email, password });
      if (error) throw friendlyError(error);
      // Si el proyecto pide confirmar el correo, todavía no hay sesión.
      return { needsConfirmation: !result.session };
    },
    async signOut() {
      await client.auth.signOut();
    },
  };

  client.auth.onAuthStateChange((event, session) => {
    const previousId = auth.user?.id ?? null;
    auth.user = session?.user ?? null;
    // TOKEN_REFRESHED no cambia de usuario; solo avisamos cuando entra o sale alguien.
    if ((auth.user?.id ?? null) !== previousId) {
      listeners.forEach((callback) => callback(auth.user, event));
    }
  });

  return auth;
}
