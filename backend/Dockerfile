FROM python:3.12-slim

WORKDIR /app
ENV AIRWATCH_ROOT=/app
ENV PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libpq-dev libgomp1 curl \
    && rm -rf /var/lib/apt/lists/*

COPY data_platform /app/data_platform
COPY warehouse_dbt /app/warehouse_dbt
COPY backend /app/backend

RUN pip install --no-cache-dir -e /app/data_platform fastapi "uvicorn[standard]" slowapi

WORKDIR /app/backend
EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
