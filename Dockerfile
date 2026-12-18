FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY scraper.py change_detector.py vector_store.py assistant.py main.py ./

ENTRYPOINT ["python"]
CMD ["main.py"]
