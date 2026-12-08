# Servidor MCP (Persona B): tools de catalogo, RAG y PLN.
# Build context = raiz del repo (ver docker-compose.yml), para reusar app/nlp y
# app/multiagente/contratos.py sin duplicar codigo entre el API y este servicio.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8080

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app/ app/
COPY mcp_server/ mcp_server/

RUN useradd --create-home --uid 10001 appuser
USER appuser

EXPOSE 8080
# $PORT la fija Cloud Run o docker-compose; el servidor escucha streamable-http en /mcp.
CMD ["python", "-m", "mcp_server.server"]
