# EVTX Lab — image tự chứa code + dataset (dataset clone + parse lúc BUILD).
# Dùng được cho Render / Railway / Fly.io / VPS. Tôn trọng biến $PORT của PaaS.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends \
        git bash ca-certificates procps \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
RUN pip install -r requirements.txt

COPY . .
RUN chmod +x start.sh deploy/fetch_dataset.sh bin/* \
    && bash deploy/fetch_dataset.sh

EXPOSE 8099
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s \
    CMD python3 -c "import os,urllib.request,sys; p=os.environ.get('PORT','8099'); sys.exit(0 if urllib.request.urlopen(f'http://127.0.0.1:{p}/api/health').status==200 else 1)"

CMD ["sh", "-c", "exec python3 -m uvicorn server.app:app --host 0.0.0.0 --port ${PORT:-8099}"]
