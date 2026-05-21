FROM python:3.11-slim

RUN pip install --no-cache-dir \
    fastapi==0.115.0 \
    "uvicorn[standard]==0.30.6" \
    deltalake==0.18.0 \
    pandas==2.2.2 \
    pyarrow==16.1.0 \
    requests==2.31.0 \
    pydantic==2.7.1 \
    websockets==13.0

WORKDIR /app
COPY src/ /app/src/

ENV PYTHONPATH=/app
EXPOSE 8000

CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
