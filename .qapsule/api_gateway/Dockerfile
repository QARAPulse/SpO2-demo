FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN pip install --no-cache-dir fastapi==0.115.6 uvicorn==0.34.0 httpx==0.28.1

WORKDIR /app
COPY api_gateway.py /app/api_gateway.py

EXPOSE 8080
CMD ["uvicorn", "api_gateway:app", "--host", "0.0.0.0", "--port", "8080"]
