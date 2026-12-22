FROM python:3.12-slim
WORKDIR /srv/shanhe
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ATLAS_HTTPS=1 ATLAS_DATA=/data
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py support.py recovery.py codes.py index.html folders.json course_types.json ./
COPY site.js support.js recovery-ui.js site.css atlas.png mark.svg ./static/
CMD ["sh","-c","exec gunicorn --bind 0.0.0.0:${PORT:-8080} -w 1 --threads 4 --timeout 240 app:app"]
