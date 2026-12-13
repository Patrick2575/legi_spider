# Image du composant legi-index (embarque legi-spider). Contexte de construction : racine du dépôt.
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY spider/ ./spider/
COPY indexer/ ./indexer/
RUN pip install ./spider ./indexer

RUN useradd --create-home legi && mkdir -p /data && chown legi /data
USER legi
ENV LEGI_DATA_DIR=/data/legi
ENTRYPOINT ["legi-index"]
