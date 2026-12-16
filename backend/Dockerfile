FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Paper-2 recommender embeddings (bge-small-en-v1.5, MIT, pinned revision, SHA-256 checked). Set
# --build-arg IRA_SKIP_MODEL=1 to build without it: text-graph-ppr then runs BM25-only and says so.
ARG IRA_SKIP_MODEL=
RUN if [ -z "$IRA_SKIP_MODEL" ]; then DJANGO_SECRET_KEY=build python manage.py fetch_embedding_model; fi
RUN useradd --create-home app && mkdir -p /data/files && chown app /data/files
USER app
EXPOSE 8000
CMD ["sh", "-c", "python manage.py migrate --noinput && gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 2"]
