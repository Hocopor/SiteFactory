FROM python:3.12-slim
WORKDIR /app
COPY services/orchestrator/requirements.txt /tmp/requirements.txt
RUN apt-get update && apt-get install -y git && rm -rf /var/lib/apt/lists/* && pip install --no-cache-dir -r /tmp/requirements.txt
COPY . /app
ENV PYTHONPATH=/app/packages/core:/app
CMD ["python", "-m", "services.orchestrator.main"]
