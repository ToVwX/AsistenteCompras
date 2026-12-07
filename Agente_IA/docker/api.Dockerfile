# Servicio API: FastAPI + agentes. Tambien sirve la interfaz en /, util para local.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8080

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app/ app/
COPY frontend/ frontend/

RUN useradd --create-home --uid 10001 appuser
USER appuser

EXPOSE 8080
# Cloud Run define PORT; las claves llegan como variables de entorno o Secret Manager.
CMD exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips="*"
