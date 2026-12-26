FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py db.py games.json ./
COPY templates/ templates/
COPY static/ static/

RUN mkdir -p /app/data && touch /app/data/.keep && chown -R 10001:10001 /app/data
USER 10001:10001

EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
