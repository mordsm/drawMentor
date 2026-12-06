FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md alembic.ini ./
COPY alembic ./alembic
COPY drawmentor ./drawmentor

RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir . "uvicorn[standard]" psycopg2-binary redis

RUN mkdir -p /app/data/images

EXPOSE 8011

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8011/health || exit 1

CMD ["sh", "-c", "alembic upgrade head && uvicorn drawmentor.main:app --host 0.0.0.0 --port 8011 --workers 2 --proxy-headers"]
