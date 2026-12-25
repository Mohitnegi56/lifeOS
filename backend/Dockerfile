FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/home/lifeos \
    FASTEMBED_CACHE_PATH=/home/lifeos/.cache/fastembed_cache

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --create-home --uid 10001 lifeos \
    && mkdir -p /home/lifeos/.cache/fastembed_cache \
    && chown -R lifeos:lifeos /home/lifeos

COPY --chown=lifeos:lifeos alembic.ini .
COPY --chown=lifeos:lifeos migrations ./migrations
COPY --chown=lifeos:lifeos app ./app

USER lifeos
EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
