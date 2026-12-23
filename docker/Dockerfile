ARG PYTHON_VERSION=3.14.10
FROM python:${PYTHON_VERSION}-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libc6-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

COPY requirements.txt requirements-dev.txt requirements.test.txt /requirements/
RUN --mount=type=cache,target=/root/.cache/pip python -m pip install \
    -r /requirements/requirements-dev.txt \
    -r /requirements/requirements.test.txt

ENV PYTHONDONTWRITEBYTECODE=1 \
    RUFF_NO_CACHE=true \
    COVERAGE_FILE=/tmp/.coverage
