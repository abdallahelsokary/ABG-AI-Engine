FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ABG_MODEL_DIR=/app/artifacts
WORKDIR /app

COPY pyproject.toml README.md ./
COPY abg_ai ./abg_ai
COPY training ./training
COPY api ./api
RUN pip install --no-cache-dir -e ".[ml,api]" \
 && useradd --create-home appuser && mkdir -p /app/artifacts && chown -R appuser /app
COPY --chown=appuser artifacts/README.md ./artifacts/README.md
USER appuser

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/health')"
# Mount a trained model folder at /app/artifacts to enable ML; otherwise the API runs rule-based only.
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
