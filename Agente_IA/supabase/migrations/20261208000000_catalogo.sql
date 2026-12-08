-- Catalogo de perifericos con pgvector para RAG (Persona B).
-- El historial de conversaciones (Persona C) va en 20261207000000_historial_conversaciones.sql.
-- Ejecutar en Supabase: SQL Editor -> pegar este archivo -> Run, o `supabase db push`.
--
-- Nota: la tabla se llama `productos_perifericos` (no `productos`) porque este proyecto de
-- Supabase ya tenia una tabla `public.productos` de otra tarea del curso (columnas `cultivo`,
-- `existencia`, sin relacion con perifericos); usar ese nombre habria chocado con ella.
--
-- Dimension de los embeddings: ver MCP_EMBEDDING_DIM en .env.example (por defecto 64).
-- Se eligio TF-IDF + SVD en vez de un modelo pesado (sentence-transformers, OpenAI) para que
-- generar embeddings no necesite GPU ni clave de API (ver mcp_server/embeddings.py). Si se
-- cambia de proveedor y de dimension, hay que recrear la columna `embedding` con la nueva
-- dimension y volver a correr scripts/generar_embeddings.py.

create extension if not exists vector;

create table if not exists public.productos_perifericos (
  id text primary key,
  nombre text not null,
  marca text not null,
  categoria text not null,
  precio numeric not null check (precio >= 0),
  moneda text not null default 'MXN',
  conexion text[] not null default '{}',
  plataformas text[] not null default '{}',
  caracteristicas text[] not null default '{}',
  usos text[] not null default '{}',
  imagen_url text,
  url text,
  embedding vector(64),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.resenas (
  id bigint generated always as identity primary key,
  producto_id text not null references public.productos_perifericos (id) on delete cascade,
  texto text not null,
  calificacion int not null check (calificacion between 1 and 5),
  created_at timestamptz not null default now()
);

create index if not exists productos_perifericos_categoria_idx on public.productos_perifericos (categoria);
create index if not exists productos_perifericos_precio_idx on public.productos_perifericos (precio);
create index if not exists resenas_producto_idx on public.resenas (producto_id);
-- Busqueda semantica (RAG) por similitud coseno. Se crea solo cuando ya hay filas, porque
-- ivfflat necesita datos para elegir las listas; con el catalogo vacio simplemente se omite.
do $$
begin
  if (select count(*) from public.productos_perifericos) > 0 then
    create index if not exists productos_perifericos_embedding_idx on public.productos_perifericos
      using ivfflat (embedding vector_cosine_ops) with (lists = 10);
  end if;
end $$;

create or replace function public.set_updated_at()
returns trigger language plpgsql as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

drop trigger if exists productos_perifericos_set_updated_at on public.productos_perifericos;
create trigger productos_perifericos_set_updated_at
  before update on public.productos_perifericos
  for each row execute function public.set_updated_at();

-- Busqueda semantica: ordena por similitud coseno (1 - distancia) y admite los mismos
-- filtros exactos que buscar_productos. match_count limita el resultado.
create or replace function public.buscar_productos_semantico(
  query_embedding vector(64),
  match_count int default 10,
  filtro_categoria text default null,
  filtro_precio_min numeric default null,
  filtro_precio_max numeric default null
)
returns setof public.productos_perifericos
language sql stable
as $$
  select p.*
  from public.productos_perifericos p
  where p.embedding is not null
    and (filtro_categoria is null or p.categoria = filtro_categoria)
    and (filtro_precio_min is null or p.precio >= filtro_precio_min)
    and (filtro_precio_max is null or p.precio <= filtro_precio_max)
  order by p.embedding <=> query_embedding
  limit match_count;
$$;

alter table public.productos_perifericos enable row level security;
alter table public.resenas enable row level security;

-- El catalogo es publico de solo lectura: lo lee anon (sin sesion) y authenticated.
-- Solo service_role (el servidor MCP) inserta/actualiza/borra.
drop policy if exists "productos_perifericos_lectura_publica" on public.productos_perifericos;
create policy "productos_perifericos_lectura_publica" on public.productos_perifericos
  for select to anon, authenticated using (true);

drop policy if exists "resenas_lectura_publica" on public.resenas;
create policy "resenas_lectura_publica" on public.resenas
  for select to anon, authenticated using (true);

revoke insert, update, delete on public.productos_perifericos, public.resenas from anon, authenticated;
grant select on public.productos_perifericos, public.resenas to anon, authenticated;
grant execute on function public.buscar_productos_semantico to anon, authenticated;
