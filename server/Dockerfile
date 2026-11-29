FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY server/requirements.txt .
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.15.0 \
    && pip install --no-cache-dir -r requirements.txt
COPY server/ ./server/
ENV PYTHONDONTWRITEBYTECODE=1 SIGNCONNECT_MODEL_DIR=/models
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "server.app:app", "--host", "0.0.0.0", "--limit-concurrency", "12", "--timeout-keep-alive", "5", "--no-access-log"]
