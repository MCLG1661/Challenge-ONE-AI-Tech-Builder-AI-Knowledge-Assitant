# Portable self-host recipe; choose an authorized host before any deployment.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 HF_HOME=/home/ka/.cache/huggingface
WORKDIR /app
COPY saas/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt && useradd --create-home --uid 10001 ka
COPY knowledge_search.py /app/knowledge_search.py
# Only source modules (never copy private secrets or .env).
COPY saas/*.py /app/saas/
USER ka
EXPOSE 8501
CMD ["streamlit","run","saas/app.py","--server.address=0.0.0.0","--server.port=8501","--server.headless=true","--browser.gatherUsageStats=false","--server.maxUploadSize=5"]
