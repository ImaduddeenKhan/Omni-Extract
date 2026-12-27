FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install minimal system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml requirements.txt README.md ./
COPY core/ ./core/
COPY extractors/ ./extractors/
COPY app.py cli.py ./

# Install core + document extraction by default (override build arg to add browser/ai/ocr)
ARG EXTRAS="docs"
RUN pip install --upgrade pip && pip install ".[${EXTRAS}]"

RUN mkdir -p /app/output /app/.omniextract_cache

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl --fail http://localhost:8501/_stcore/health || exit 1

CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
