FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 APP_ENV=production PORT=8000
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && pip check && useradd -m robot
COPY --chown=robot:robot robot_builds_api/ robot_builds_api/
COPY --chown=robot:robot migrations/ migrations/
USER robot
EXPOSE 8000
CMD ["sh", "-ec", "flask --app robot_builds_api db upgrade && exec gunicorn --bind 0.0.0.0:${PORT} 'robot_builds_api:create_app()'"]
