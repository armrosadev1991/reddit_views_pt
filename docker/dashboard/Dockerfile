FROM python:3.11-slim

RUN pip install --no-cache-dir \
    streamlit==1.35.0 \
    deltalake==0.18.0 \
    pandas==2.2.2 \
    pyarrow==16.1.0 \
    altair==5.3.0 \
    requests==2.31.0

WORKDIR /app
COPY src/ /app/src/

ENV PYTHONPATH=/app
EXPOSE 8501

CMD ["streamlit", "run", "/app/src/dashboard/app.py", \
     "--server.port=8501", \
     "--server.address=0.0.0.0", \
     "--server.headless=true", \
     "--browser.gatherUsageStats=false"]
