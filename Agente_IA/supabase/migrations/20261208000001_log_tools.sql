-- Log de cada llamada a una tool del servidor MCP: entrada, salida y razon (Persona B).
-- Lo escribe mcp_server/logging_tools.py con la clave service_role. No se usa para el
-- historial de conversaciones (eso vive en conversations/messages, ver
-- 20261207000000_historial_conversaciones.sql).

create table if not exists public.tool_logs (
  id bigint generated always as identity primary key,
  tool_name text not null,
  entrada jsonb not null default '{}'::jsonb,
  salida jsonb not null default '{}'::jsonb,
  razon text,
  exito boolean not null default true,
  duracion_ms int,
  session_id text,
  created_at timestamptz not null default now()
);

create index if not exists tool_logs_tool_name_idx on public.tool_logs (tool_name, created_at desc);
create index if not exists tool_logs_exito_idx on public.tool_logs (exito) where exito = false;

alter table public.tool_logs enable row level security;

-- Solo el servidor MCP (service_role) lee y escribe el log; nadie mas, ni con sesion.
revoke all on public.tool_logs from anon, authenticated;
