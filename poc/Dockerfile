# syntax=docker/dockerfile:1
ARG BASE_IMAGE
FROM ${BASE_IMAGE}
ARG VCSTOOL_VERSION
ARG VCS2L_VERSION
ARG ANSIBLE_VERSION
ARG MISE_VERSION
ARG MISE_SHA256
RUN test -n "$VCSTOOL_VERSION" && test -n "$VCS2L_VERSION" && test -n "$ANSIBLE_VERSION" && test -n "$MISE_VERSION" && test -n "$MISE_SHA256" \
 && apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends git make ca-certificates curl python3 python3-venv python3-pytest \
 && python3 -m venv /opt/vcstool && /opt/vcstool/bin/pip install "vcstool==$VCSTOOL_VERSION" \
 && python3 -m venv /opt/vcs2l && /opt/vcs2l/bin/pip install "vcs2l==$VCS2L_VERSION" \
 && python3 -m venv /opt/ansible && /opt/ansible/bin/pip install "ansible-core==$ANSIBLE_VERSION" \
 && curl -fSL --retry 2 "https://github.com/jdx/mise/releases/download/v$MISE_VERSION/mise-v$MISE_VERSION-linux-x64.tar.gz" -o /tmp/mise.tar.gz \
 && printf '%s  %s\n' "$MISE_SHA256" /tmp/mise.tar.gz | sha256sum -c - \
 && mkdir /tmp/mise-extract && tar -xzf /tmp/mise.tar.gz -C /tmp/mise-extract \
 && install -m 0755 /tmp/mise-extract/mise/bin/mise /usr/local/bin/mise \
 && rm -rf /tmp/mise-extract /tmp/mise.tar.gz /var/lib/apt/lists/* \
 && useradd --create-home --shell /bin/bash poc
COPY --chown=poc:poc . /opt/poc
USER poc
WORKDIR /opt/poc
ENV HOME=/home/poc PYTHONDONTWRITEBYTECODE=1 PYTEST_ADDOPTS="" GIT_TERMINAL_PROMPT=0
CMD ["python3", "-m", "pytest", "-p", "no:cacheprovider", "-v", "tests"]
