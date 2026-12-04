FROM python:3.12-slim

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
HEALTHCHECK --interval=30s --timeout=5s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')" || exit 1

CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
