-- Historial de conversaciones por usuario (Persona C).
-- El catalogo, pgvector y el log de tools (Persona B) van en migraciones aparte.
-- Ejecutar en Supabase: SQL Editor -> pegar este archivo -> Run,
-- o con la CLI: supabase db push

create table if not exists public.conversations (
  id uuid primary key,
  user_id uuid not null default auth.uid() references auth.users (id) on delete cascade,
  title text not null default 'Nueva conversacion',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.messages (
  id bigint generated always as identity primary key,
  conversation_id uuid not null references public.conversations (id) on delete cascade,
  user_id uuid not null default auth.uid() references auth.users (id) on delete cascade,
  role text not null check (role in ('user', 'assistant')),
  content text not null,
  -- Tarjetas, comparacion, agentes y tools de la respuesta, para volver a dibujarla.
  payload jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create index if not exists conversations_user_updated_idx
  on public.conversations (user_id, updated_at desc);
create index if not exists messages_conversation_created_idx
  on public.messages (conversation_id, created_at);

alter table public.conversations enable row level security;
alter table public.messages enable row level security;

-- Cada usuario solo ve y modifica sus propias conversaciones.
drop policy if exists "conversations_owner_select" on public.conversations;
create policy "conversations_owner_select" on public.conversations
  for select to authenticated using (user_id = (select auth.uid()));

drop policy if exists "conversations_owner_insert" on public.conversations;
create policy "conversations_owner_insert" on public.conversations
  for insert to authenticated with check (user_id = (select auth.uid()));

drop policy if exists "conversations_owner_update" on public.conversations;
create policy "conversations_owner_update" on public.conversations
  for update to authenticated
  using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid()));

drop policy if exists "conversations_owner_delete" on public.conversations;
create policy "conversations_owner_delete" on public.conversations
  for delete to authenticated using (user_id = (select auth.uid()));

drop policy if exists "messages_owner_select" on public.messages;
create policy "messages_owner_select" on public.messages
  for select to authenticated using (user_id = (select auth.uid()));

drop policy if exists "messages_owner_insert" on public.messages;
create policy "messages_owner_insert" on public.messages
  for insert to authenticated with check (
    user_id = (select auth.uid())
    and exists (
      select 1 from public.conversations c
      where c.id = conversation_id and c.user_id = (select auth.uid())
    )
  );

drop policy if exists "messages_owner_delete" on public.messages;
create policy "messages_owner_delete" on public.messages
  for delete to authenticated using (user_id = (select auth.uid()));

revoke all on public.conversations, public.messages from anon;
grant select, insert, update, delete on public.conversations to authenticated;
grant select, insert, delete on public.messages to authenticated;
