# Development image for the FastAPI backend and the Celery worker and beat.
FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    PATH="/opt/venv/bin:$PATH"

RUN pip install --no-cache-dir uv==0.11.32

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project

COPY . .

EXPOSE 8000

# Uvicorn reads FORWARDED_ALLOW_IPS itself: only those peers may name the client in X-Forwarded-For
# (rate limits key on it). Empty trusts no proxy instead of uvicorn's loopback default.
ENV FORWARDED_ALLOW_IPS=""

CMD ["uvicorn", "--factory", "config.app:create_app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--no-access-log"]
