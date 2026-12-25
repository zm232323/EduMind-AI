FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TF_CPP_MIN_LOG_LEVEL=2 \
    PORT=7860

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
        libgomp1 \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Non-root user recommended by Hugging Face Spaces
RUN useradd -m -u 1000 user

COPY requirements-prod.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements-prod.txt

COPY --chown=user:user . .
RUN chmod +x /app/docker_entrypoint.sh \
    && mkdir -p /app/staticfiles \
    && chown -R user:user /app

USER user

RUN DJANGO_DEBUG=False python manage.py collectstatic --noinput

EXPOSE 7860

ENTRYPOINT ["/app/docker_entrypoint.sh"]
