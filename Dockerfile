FROM python:3.12-slim
WORKDIR /app
ENV PYTHONPATH=/app PYTHONUNBUFFERED=1

# CPU-only torch first, otherwise pip pulls the huge GPU build
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt requirements-embeddings.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-embeddings.txt

COPY . .
RUN useradd -m app && mkdir -p /data/chroma /data/hf && chown -R app /data /app
ENV HF_HOME=/data/hf
USER app
EXPOSE 8000 8501
CMD ["sh", "-c", "alembic upgrade head && uvicorn backend.main:app --host 0.0.0.0 --port 8000"]
