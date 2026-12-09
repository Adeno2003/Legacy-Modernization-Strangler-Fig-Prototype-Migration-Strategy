FROM python:3.12-slim
WORKDIR /app
COPY legacy.py inventory.py gateway.py ./
COPY static/ ./static/
USER 65534:65534
