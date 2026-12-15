FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# dependintele intai, ca Docker sa refoloseasca stratul cand se schimba doar codul
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn==23.0.0

COPY . .

# aplicatia nu ruleaza ca root; instance/ (baza SQLite) trebuie sa fie a ei
RUN useradd --create-home appuser \
    && mkdir -p instance \
    && chown appuser:appuser instance
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"

# un singur proces (SQLite si cache-ul hartii sunt per proces), cu mai multe fire
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "4", "--access-logfile", "-", "app:create_app()"]
