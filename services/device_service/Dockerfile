FROM python:3.12-slim

WORKDIR /app

COPY services/device_service/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY services/__init__.py /app/services/__init__.py
COPY services/device_service /app/services/device_service

ENV PYTHONPATH=/app
EXPOSE 8001

CMD ["uvicorn", "services.device_service.app.main:app", "--host", "0.0.0.0", "--port", "8001"]
