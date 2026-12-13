# One image for the API and for the one-off data load (see docker-compose.yml).
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONUTF8=1
WORKDIR /app

COPY requirements.lock.txt .
RUN pip install --no-cache-dir -r requirements.lock.txt

COPY alembic.ini ./
COPY config ./config
COPY etl ./etl
COPY database ./database
COPY semantic ./semantic
COPY ai ./ai
COPY backend ./backend
COPY scripts ./scripts

# Runs as an ordinary user. It may write only the data, log and report folders.
RUN useradd --create-home --uid 10001 app \
    && mkdir -p data/raw data/processed data/quarantine data/metadata logs docs \
    && chown -R app:app data logs docs
USER app

EXPOSE 8000
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
