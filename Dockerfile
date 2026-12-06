# Un solo servizio Railway: backend FastAPI + gestionale React già compilato.

# 1. Compila il gestionale (frontend/dist)
FROM node:22-slim AS gestionale
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# 2. Backend Python con i file del gestionale
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CRM_CARTELLA_GESTIONALE=/app/gestionale
WORKDIR /app/backend
COPY backend/ ./
RUN pip install --no-cache-dir .
COPY --from=gestionale /frontend/dist /app/gestionale

# All'avvio: migrazioni di tutti i moduli, poi il server sulla porta data da Railway.
CMD ["sh", "-c", "python -m app.core.migrazioni aggiorna && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
