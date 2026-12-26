FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["sh", "-c", "python -m app.database.init_db && python -m app.database.migrate_cycles && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
