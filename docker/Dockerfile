# Python 3.13 on Debian 13
FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
ARG REVISION
RUN test -n "$REVISION" && useradd --uid 1000 --no-create-home mdspark
WORKDIR /opt/mdspark-predictor
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY service service
USER mdspark
EXPOSE 8000
LABEL org.opencontainers.image.revision=$REVISION \
      org.opencontainers.image.source=https://github.com/Ravindu56/mdspark-predictor \
      org.opencontainers.image.licenses=Apache-2.0
HEALTHCHECK --interval=5s --timeout=2s --start-period=20s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz')"]
CMD ["uvicorn", "service.app:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
