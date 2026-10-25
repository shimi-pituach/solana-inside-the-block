FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ /app/src/
ENV PYTHONUNBUFFERED=1
# DRY-RUN is the default. Keys and data live on mounted volumes, never in the image.
ENTRYPOINT ["python", "/app/src/probe.py"]
