FROM python:3.12-slim

WORKDIR /app

COPY services/analysis_service/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY services/__init__.py /app/services/__init__.py
COPY services/analysis_service /app/services/analysis_service

ENV PYTHONPATH=/app
EXPOSE 8003

CMD ["uvicorn", "services.analysis_service.app.main:app", "--host", "0.0.0.0", "--port", "8003"]
