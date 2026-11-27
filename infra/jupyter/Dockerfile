FROM python:3.11.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HOME=/home/jovyan \
    WORKDIR=/home/jovyan/work

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -m -s /bin/bash jovyan \
    && mkdir -p /home/jovyan/work \
    && chown -R jovyan:jovyan /home/jovyan

WORKDIR /home/jovyan/work

COPY infra/jupyter/requirements.txt /tmp/requirements.txt
RUN pip install --upgrade "pip==25.0.1" \
    && pip install -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt

EXPOSE 8888

USER jovyan

CMD ["sh", "-c", "exec jupyter lab --ip=0.0.0.0 --port=8888 --no-browser --ServerApp.token=\"${JUPYTER_TOKEN:?JUPYTER_TOKEN is required}\" --ServerApp.password='' --ServerApp.allow_remote_access=true"]
