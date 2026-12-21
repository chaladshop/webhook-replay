FROM python:3.12-slim
WORKDIR /app
COPY webhook_replay.py /app/
ENTRYPOINT ["python3", "/app/webhook_replay.py", "mcp"]
