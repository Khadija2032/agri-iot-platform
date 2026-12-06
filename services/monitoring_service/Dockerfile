FROM python:3.12-slim

WORKDIR /app

COPY services/monitoring_service/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY services/__init__.py /app/services/__init__.py
COPY services/monitoring_service /app/services/monitoring_service

ENV PYTHONPATH=/app
EXPOSE 8005

CMD ["uvicorn", "services.monitoring_service.app.main:app", "--host", "0.0.0.0", "--port", "8005"]
