# SpecProduce as a container. gmsh and lib3mf are only available for Linux as x86_64, see platform in compose.yaml.
FROM ubuntu:24.04

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      python3 python3-venv ca-certificates tini \
      libgl1 libglu1-mesa libgomp1 libxcursor1 libxft2 libxinerama1 libxrender1 libxext6 libsm6 libfontconfig1 \
 && rm -rf /var/lib/apt/lists/*

ENV PATH=/opt/venv/bin:$PATH \
    PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    HOME=/tmp MPLCONFIGDIR=/tmp/matplotlib \
    SPECPRODUCE_DATA=/data SPECPRODUCE_ENV_LOCATION=".env next to compose.yaml"

COPY requirements.txt /tmp/requirements.txt
RUN python3 -m venv /opt/venv && pip install --no-cache-dir -r /tmp/requirements.txt

WORKDIR /app
COPY . .
# The user ubuntu (1000) comes with the base image
RUN install -d -o ubuntu -g ubuntu /data

USER ubuntu
VOLUME /data
EXPOSE 8000
# The first start builds the examples, which takes a few minutes
HEALTHCHECK --interval=30s --timeout=5s --start-period=20m --start-interval=5s \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=4)"]
ENTRYPOINT ["tini", "-g", "--"]
CMD ["python", "manage.py", "start", "--in-container"]
