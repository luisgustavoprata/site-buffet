FROM python:3.15-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATABASE_URL=sqlite:////data/buffet.db

WORKDIR /app
# Leitura de cupom fiscal por foto (OCR em português, roda aqui mesmo).
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-por \
    && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home appuser && mkdir /data && chown appuser /data

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
USER appuser
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s \
    CMD python -c "import os, urllib.request as u; u.urlopen('http://localhost:%s/health' % os.environ.get('PORT', '8000'))"

# A porta vem da variável PORT (o Render define a sua). --proxy-headers: o IP real do
# cliente chega pelo proxy do Render, o que importa para o limite de tentativas de login.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
