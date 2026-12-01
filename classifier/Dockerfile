FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt /app/requirements.txt

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r /app/requirements.txt

COPY classifier /app/classifier
COPY common /app/common

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "classifier.main:app", "--host", "0.0.0.0", "--port", "8000"]