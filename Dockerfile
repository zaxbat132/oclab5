FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app

COPY app/requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt

RUN groupadd --gid 10001 notes \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin notes \
    && install -d -o 10001 -g 10001 -m 0750 /app/data

COPY app/app.py ./
USER 10001:10001
EXPOSE 8000
CMD ["python", "app.py"]
