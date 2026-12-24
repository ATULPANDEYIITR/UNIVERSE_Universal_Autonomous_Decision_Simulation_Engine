FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app

RUN groupadd --system --gid 10001 universe \
    && useradd --system --uid 10001 --gid universe \
       --home-dir /nonexistent --shell /usr/sbin/nologin universe

COPY --chown=10001:10001 src/ /app/src/

USER 10001:10001
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=2).read()"]

CMD ["python", "-m", "universe_engine", "serve", "--host", "0.0.0.0", "--port", "8000"]
