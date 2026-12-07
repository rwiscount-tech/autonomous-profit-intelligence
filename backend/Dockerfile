FROM python:3.12-slim AS base

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
RUN apt-get update -qq \
    && apt-get install -y --no-install-recommends --only-upgrade openssl libssl3t64 \
    && rm -rf /var/lib/apt/lists/*
COPY backend/requirements*.txt ./
RUN pip install --no-cache-dir -r requirements-test.txt && useradd --system app
COPY backend/app/ ./app/
COPY backend/tests/test_system.py ./tests/test_system.py

FROM base AS evaluation-code
COPY backend/evaluation/ ./evaluation/

FROM evaluation-code AS evaluator
USER app
ENTRYPOINT ["python", "-m", "evaluation.score"]

FROM evaluation-code AS tools
COPY backend/alembic.ini ./
COPY backend/alembic/ ./alembic/
COPY backend/synthetic/ ./synthetic/
COPY backend/tests/ ./tests/
RUN install -d -m 0700 -o app /evaluation
USER app
ENTRYPOINT ["python", "-m", "synthetic.cli"]

FROM base AS runtime
USER app
EXPOSE 8080
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080", "--no-access-log"]
