# Backend Kanzen — imagem de DESENVOLVIMENTO (reload automático).
# Tag fixa (não utilizar `latest`).
FROM python:3.12.16-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Dependências primeiro (cache de camadas); o código vem no bind mount.
COPY pyproject.toml ./
COPY app ./app
COPY migrations ./migrations
COPY alembic.ini ./
COPY entrypoint.sh ./

RUN pip install --upgrade pip \
    && pip install -e ".[dev]" \
    && chmod +x entrypoint.sh

EXPOSE 8000

# Executa as migrations de forma controlada antes de subir a aplicação.
ENTRYPOINT ["./entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
