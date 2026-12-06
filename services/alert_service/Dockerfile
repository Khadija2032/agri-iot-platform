FROM python:3.12-slim
WORKDIR /app
COPY services/alert_service/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY services/alert_service /app/services/alert_service
ENV PYTHONPATH=/app
EXPOSE 8004
CMD ["uvicorn", "services.alert_service.app.main:app", "--host", "0.0.0.0", "--port", "8004"]
