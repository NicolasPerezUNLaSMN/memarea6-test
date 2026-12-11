# Imagen de meMareaVI. Python 3.12: la misma versión que pyproject.toml, el CI y el README.
FROM python:3.12-slim

# Versión de la app (la del tag de git, p. ej. v0.10.0): la pasa el CI o docker compose (VERSION)
ARG VERSION=dev
LABEL org.opencontainers.image.title="memareavi" \
      org.opencontainers.image.description="Boletín meteorológico para navegantes METAREA VI" \
      org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.vendor="Servicio Meteorológico Nacional"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATA_DIR=/data \
    TZ=UTC

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ .
COPY .streamlit/ .streamlit/
COPY CHANGELOG.md .

# Última actualización que muestra la app: el commit si se pasa al construir
# (ver README, «Docker»); si no, la fecha en que se construyó la imagen.
ARG APP_COMMIT=""
ENV APP_COMMIT=$APP_COMMIT
RUN date -u +"%d/%m/%Y %H:%M UTC" > .construida

RUN useradd --create-home --uid 1000 boletin \
    && mkdir -p /data \
    && chown -R boletin /data
USER boletin

EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health', timeout=4)" || exit 1

CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0", "--server.headless=true"]
