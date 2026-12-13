# Image du composant legi-spider. Contexte de construction : racine du dépôt.
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY spider/ ./spider/
RUN pip install ./spider

RUN useradd --create-home legi
USER legi
WORKDIR /data
ENTRYPOINT ["legi-spider"]
