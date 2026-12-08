FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

RUN pip install --no-cache-dir -r requirements.txt

# Playwright's bundled Node runtime requires libatomic on Debian slim.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 \
    && rm -rf /var/lib/apt/lists/*

# Install the Chromium runtime used by the isolated Playwright browser tools.
RUN python -m playwright install --with-deps chromium

RUN python -c "from huggingface_hub import snapshot_download; snapshot_download('sentence-transformers/all-MiniLM-L6-v2', local_dir='/models/all-MiniLM-L6-v2'); snapshot_download('BAAI/bge-reranker-base', local_dir='/models/bge-reranker-base')"

COPY . .

EXPOSE 8000

CMD ["uvicorn","main:app","--host","0.0.0.0","--port","8000"]