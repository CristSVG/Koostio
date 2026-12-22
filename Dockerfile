FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY server.py .
COPY static ./static

RUN mkdir -p /app/data

EXPOSE 1024

CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "1024"]
