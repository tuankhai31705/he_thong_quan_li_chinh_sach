# Application image (web + scheduler). Built and smoke-tested in CI (job docker-smoke);
# not built locally (no Docker on the development machine, ADR-020).
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN groupadd --system isplm && useradd --system --gid isplm --home-dir /app --shell /usr/sbin/nologin isplm

# DejaVu Sans: Unicode font so the audit PDF export keeps Vietnamese diacritics (AUDIT_PDF_FONT overrides).
RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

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
