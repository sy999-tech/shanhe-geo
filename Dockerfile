FROM python:3.12-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends libreoffice-writer-nogui fonts-noto-cjk fonts-liberation libseccomp2 tesseract-ocr tesseract-ocr-chi-sim && apt-get clean
WORKDIR /srv/shanhe
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ATLAS_HTTPS=1 ATLAS_DATA=/data
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY books.py push.py app.py points.py messages.py proofs.py members.py continuity.py preview_pdf.py support.py recovery.py codes.py index.html folders.json course_types.json ./
COPY tests/test_convert.py ./tests/
RUN PYTHONPATH=. python -B tests/test_convert.py
RUN tesseract --list-langs | grep -qx chi_sim
COPY books.js install.html app.webmanifest device.js sw.js app-192.png app-512.png app-mask.png apple-touch-icon.png format.js points.js messages.js checkout.js site.js members.js pay-reminder.js support.js recovery-ui.js site.css atlas.png mark.svg ./static/
CMD ["sh","-c","exec gunicorn --bind 0.0.0.0:${PORT:-8080} -w 1 --threads 4 --timeout 240 app:app"]
