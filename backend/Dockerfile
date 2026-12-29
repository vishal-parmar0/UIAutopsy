# Tag matches pinned playwright==1.66.1 in requirements.txt
FROM mcr.microsoft.com/playwright/python:v1.66.1-noble

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# Listen on $PORT provided by Render/hosting; single worker keeps Chromium RAM low.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
