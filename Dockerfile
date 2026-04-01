# Door/window schedule web app — production image
FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

COPY web/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY web/ .

EXPOSE 8080

# Cloud platforms inject PORT; default 8080 for local docker run
CMD sh -c "exec gunicorn --bind 0.0.0.0:${PORT} --workers 2 --threads 4 --timeout 180 app:app"
