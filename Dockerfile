FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY requirements.txt requirements-postgres.txt ./
RUN python -m pip install -r requirements.txt -r requirements-postgres.txt

COPY . .
RUN useradd --create-home radar && chown -R radar /app
USER radar

# Default: the offline demo. Override the command for tests or the benchmark.
CMD ["python", "demo/run_demo.py"]
