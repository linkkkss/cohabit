# syntax=docker/dockerfile:1

FROM node:22-bookworm-slim AS frontend-build
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
# Do not bake local preview switches or API origins into the production bundle.
RUN VITE_API_BASE_URL= VITE_ALLOW_PREVIEW=false npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=config.settings.prod \
    PORT=8000
WORKDIR /app/backend

COPY backend/requirements ./requirements
RUN pip install --no-cache-dir -r requirements/prod.txt

COPY backend/ ./
COPY --from=frontend-build /build/frontend/dist ./frontend_dist
RUN python manage.py collectstatic --noinput

RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin appuser && \
    chown -R 10001:10001 /app
USER 10001
EXPOSE 8000

CMD ["sh", "-c", "exec gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers ${WEB_CONCURRENCY:-1} --threads ${GUNICORN_THREADS:-2} --timeout 60 --access-logfile - --error-logfile -"]
