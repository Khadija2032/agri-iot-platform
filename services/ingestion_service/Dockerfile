FROM python:3.12-slim

WORKDIR /app

COPY services/ingestion_service/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY contracts /app/contracts
COPY services/__init__.py /app/services/__init__.py
COPY services/ingestion_service /app/services/ingestion_service

ENV PYTHONPATH=/app
EXPOSE 8002

CMD ["uvicorn", "services.ingestion_service.app.main:app", "--host", "0.0.0.0", "--port", "8002"]
