FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
COPY apps/engine/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY apps/engine /app/apps/engine
COPY apps/studio-web /app/apps/studio-web
RUN useradd --uid 10001 --create-home semar && mkdir -p /app/.semar-data && chown -R semar:semar /app/.semar-data
USER semar
ENV PYTHONPATH=/app/apps/engine SEMAR_DATA_DIR=/app/.semar-data
EXPOSE 8080
CMD ["uvicorn","semar_engine.api:create_app","--factory","--host","0.0.0.0","--port","8080"]
