# Application image (web + scheduler). Not yet built/run locally: no Docker on the
# development machine (ADR-020). Verified only when built in CI or on a Docker host.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN groupadd --system isplm && useradd --system --gid isplm --home-dir /app --shell /usr/sbin/nologin isplm

WORKDIR /app
COPY requirements/base.txt requirements/base.txt
RUN pip install -r requirements/base.txt

COPY src/ src/
COPY docker/entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod 0755 /usr/local/bin/entrypoint.sh \
    && mkdir -p /app/var/private_media /app/var/audit_checkpoints /app/staticfiles \
    && chown -R isplm:isplm /app/var /app/staticfiles

USER isplm
WORKDIR /app/src
EXPOSE 8000
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["web"]
