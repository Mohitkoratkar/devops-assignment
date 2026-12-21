
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

RUN useradd --create-home appuser

COPY app/ ./app/

ENV APP_NAME="Payplex DevOps Application"
ENV PORT=5000
ENV PYTHONUNBUFFERED=1

EXPOSE 5000

USER appuser

CMD ["python", "app/app.py"]
