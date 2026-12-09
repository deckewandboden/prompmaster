FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN --mount=type=secret,id=pf_staging_ca,required=false \
    if [ -s /run/secrets/pf_staging_ca ]; then \
      cat /etc/ssl/certs/ca-certificates.crt /run/secrets/pf_staging_ca > /tmp/pf-staging-ca-combined.pem; \
      printf 'Acquire::https::CaInfo "/tmp/pf-staging-ca-combined.pem";\n' > /tmp/pf-staging-apt.conf; \
      export APT_CONFIG=/tmp/pf-staging-apt.conf; \
      export PIP_CERT=/tmp/pf-staging-ca-combined.pem; \
      export SSL_CERT_FILE=/tmp/pf-staging-ca-combined.pem; \
      trap 'rm -f /tmp/pf-staging-ca-combined.pem /tmp/pf-staging-apt.conf' EXIT; \
    fi; \
    apt-get update && apt-get install -y --no-install-recommends curl postgresql-client gettext zlib1g libzstd1 libc6 libc-bin libssl3t64 openssl openssl-provider-legacy \
    && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' zlib1g)" ge '1:1.3.dfsg+really1.3.1-1+deb13u1' \
    && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' libzstd1)" ge '1.5.7+dfsg-1+deb13u1' \
    && for package in libc6 libc-bin; do dpkg --compare-versions "$(dpkg-query -W -f='${Version}' "$package")" ge '2.41-12+deb13u6' || exit 1; done \
    && for package in libssl3t64 openssl openssl-provider-legacy; do dpkg --compare-versions "$(dpkg-query -W -f='${Version}' "$package")" ge '3.5.10-1~deb13u1' || exit 1; done \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /tmp/requirements.txt
RUN --mount=type=secret,id=pf_staging_ca,required=false \
    if [ -s /run/secrets/pf_staging_ca ]; then \
      cat /etc/ssl/certs/ca-certificates.crt /run/secrets/pf_staging_ca > /tmp/pf-staging-ca-combined.pem; \
      printf 'Acquire::https::CaInfo "/tmp/pf-staging-ca-combined.pem";\n' > /tmp/pf-staging-apt.conf; \
      export APT_CONFIG=/tmp/pf-staging-apt.conf; \
      export PIP_CERT=/tmp/pf-staging-ca-combined.pem; \
      export SSL_CERT_FILE=/tmp/pf-staging-ca-combined.pem; \
      trap 'rm -f /tmp/pf-staging-ca-combined.pem /tmp/pf-staging-apt.conf' EXIT; \
    fi; \
    python -m pip install --no-cache-dir --upgrade "setuptools>=78.1.1" \
    && pip install --no-cache-dir -r /tmp/requirements.txt
# Fail during image build rather than allowing Celery worker/beat to crash after deployment.
RUN python -c "import packaging; import celery"
COPY backend /app
RUN python manage.py compilemessages --verbosity 0
RUN python -m compileall -q /app
RUN addgroup --system app && adduser --system --ingroup app app && mkdir -p /app/staticfiles /app/exports && chown -R app:app /app
USER app
CMD ["gunicorn","config.wsgi:application","--bind","0.0.0.0:8000","--workers","3","--threads","2","--timeout","60","--no-control-socket","--access-logfile","-","--error-logfile","-"]