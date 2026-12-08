"""Servidor MCP (Persona B): tools de catalogo, RAG y PLN con Supabase + pgvector.

Corre como microservicio aparte del API (ver docker-compose.yml, perfil "mcp"). Si Supabase
no esta configurado, todas las tools siguen funcionando sobre el catalogo local de ejemplo
(`app/multiagente/catalogo.json`), igual que `ServidorToolsLocal`.
"""
