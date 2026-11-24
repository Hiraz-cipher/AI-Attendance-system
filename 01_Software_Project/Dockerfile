FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 TZ=Asia/Colombo PORT=8080
WORKDIR /srv/attend
COPY requirements.cloud.txt ./
RUN pip install --no-cache-dir -r requirements.cloud.txt && useradd --create-home attend
COPY cloud_app.py cloud_entry.py cloud_store.py auth.py dashboard_analytics.py students.py ./
COPY templates ./templates
COPY static ./static
USER attend
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT:-8080} --workers 1 --threads 4 --timeout 90 cloud_entry:app"]
