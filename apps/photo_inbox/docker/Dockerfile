# Build from the repository root. The default target is the photo inbox.
FROM python:3.15-slim-trixie@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a AS packages
WORKDIR /app
COPY apps/photo_inbox/requirements.lock apps/photo_inbox/requirements.lock
RUN pip install --no-cache-dir -r apps/photo_inbox/requirements.lock --no-compile \
 && pip check && python -m pip uninstall -y pip \
 && cd "$(python -c 'import sysconfig; print(sysconfig.get_path("stdlib"))')" \
 && rm -rf /usr/local/include /usr/local/share/man \
 && rm -rf ensurepip tkinter lib-dynload/_tkinter*.so idlelib config-* site-packages/numpy/_core/include \
 && find site-packages/numpy -type d -name tests -prune -exec rm -rf {} + \
 && find . -type d -name __pycache__ -prune -exec rm -rf {} + \
 && rm -f /usr/local/bin/idle* /usr/local/bin/*-config /usr/local/bin/f2py

FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS sync
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY apps/photo_inbox/docker/entrypoint.sh apps/photo_inbox/docker/sync.sh apps/photo_inbox/docker/sync-health.sh apps/photo_inbox/docker/
# a fixed, unprivileged user; PUID and PGID match the owner of the mounted folders on the host
ARG PUID=1000
ARG PGID=1000
# /sync is the sync service's status folder, and a new volume takes its mode from here. The service runs as
# PUID, or as another uid where a compose.override.yaml sets `user:` (1000:1000 on the Homelab, which owns
# it), so any uid may write it. It holds nothing private, and the inbox mounts it read-only.
RUN groupadd --gid "${PGID}" inbox && useradd --uid "${PUID}" --gid inbox --no-create-home inbox \
 && mkdir -p /data /checkouts /sync && chown inbox:inbox /data /checkouts \
 && chown 1000:1000 /sync && chmod 0777 /sync \
 && git config --system --add safe.directory '*'
USER inbox

ENTRYPOINT ["sh", "apps/photo_inbox/docker/entrypoint.sh"]
CMD ["sync"]

FROM sync AS inbox
USER root
# Runtime libraries for CPython's dynamically linked stdlib modules and the OCR stack.
RUN apt-get update && apt-get install -y --no-install-recommends \
      openssh-client libbz2-1.0 libdb5.3t64 libexpat1 libffi8 libgdbm6t64 libgdbm-compat4t64 liblzma5 \
      libncursesw6 libreadline8t64 libsqlite3-0 libssl3t64 libuuid1 zlib1g libstdc++6 \
      tesseract-ocr \
      tesseract-ocr-eng tesseract-ocr-jpn tesseract-ocr-deu tesseract-ocr-chi-sim tesseract-ocr-chi-tra \
      tesseract-ocr-kor tesseract-ocr-fra tesseract-ocr-ita tesseract-ocr-spa tesseract-ocr-por \
      tesseract-ocr-ind tesseract-ocr-tha tesseract-ocr-rus tesseract-ocr-pol tesseract-ocr-nld \
 && rm -rf /var/lib/apt/lists/*

COPY --from=packages /usr/local /usr/local
RUN ldconfig
COPY scripts scripts
# scripts/check.py reads its closed value lists from the schemas when it is imported
COPY data/schemas data/schemas
COPY verification verification
COPY apps apps
USER inbox
CMD ["inbox"]
# the commit and time this image was built from, shown in the inbox's version line (#666);
# docker/update.sh passes both, and without them the line says "unbekannt"
ARG GIT_COMMIT=
ARG BUILT_AT=
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8765 INBOX_COMMIT=${GIT_COMMIT} INBOX_BUILT_AT=${BUILT_AT}
EXPOSE 8765
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/health', timeout=4)"
