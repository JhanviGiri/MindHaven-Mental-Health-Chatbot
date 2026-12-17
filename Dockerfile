FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 FLASK_ENV=production
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt PyMySQL psycopg2-binary
COPY . .
RUN useradd -m app && mkdir -p instance && chown -R app /app
USER app
EXPOSE 5000
CMD ["sh", "-c", "gunicorn wsgi:app --workers 2 --threads 4 --timeout 60 --bind 0.0.0.0:${PORT:-5000}"]
