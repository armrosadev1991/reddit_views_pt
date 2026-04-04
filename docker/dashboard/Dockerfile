FROM python:3.11-slim

RUN pip install --no-cache-dir \
    streamlit==1.35.0 \
    deltalake==0.18.0 \
    pandas==2.2.2 \
    pyarrow==16.1.0

WORKDIR /app
COPY src/dashboard/app.py /app/app.py

EXPOSE 8501

CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0", "--server.headless=true"]
