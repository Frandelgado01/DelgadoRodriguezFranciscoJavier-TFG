# Imagen común de los servicios api y worker (plan, R2 y R10).
FROM ghcr.io/astral-sh/uv:0.13.6-python3.14-trixie-slim

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Modelo de embeddings de la 002 (research R22): intfloat/multilingual-e5-base en ONNX, de una revisión
# fija y con su SHA-256 comprobado por Docker al descargarlo; la API lo vuelve a comprobar al abrirlo
# (consultas/codificador.py). No se ejecuta código del repositorio del modelo. Va antes de las
# dependencias para que la capa (1,1 GB) no se descargue de nuevo al cambiar el código.
ARG MODELO_URL=https://huggingface.co/intfloat/multilingual-e5-base/resolve/d128750597153bb5987e10b1c3493a34e5a4502a/onnx
ADD --checksum=sha256:84a4d426f7e87a6bf5bf195f0bae2c4a7d15f675b23ca96f42fab8326d7a77aa --chmod=644 \
    ${MODELO_URL}/model.onnx /app/modelo/model.onnx
ADD --checksum=sha256:62c24cdc13d4c9952d63718d6c9fa4c287974249e16b7ade6d5a85e7bbb75626 --chmod=644 \
    ${MODELO_URL}/tokenizer.json /app/modelo/tokenizer.json
# --chmod también se aplica a la carpeta que crea ADD: sin el permiso x el usuario cuaderno no entra.
RUN chmod 755 /app/modelo
ENV CUADERNO_MODELO=/app/modelo

# Dependencias primero, desde el fichero de bloqueo, para aprovechar la caché de capas.
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-dev --no-install-project

COPY src ./src
COPY alembic.ini ./
COPY alembic ./alembic
RUN uv sync --locked --no-dev

ENV PATH="/app/.venv/bin:$PATH"

RUN useradd --system --uid 10001 cuaderno
USER cuaderno

EXPOSE 8000
# Aplica las migraciones pendientes y arranca la API. Caddy (servicio web) es el único que la expone.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn cuaderno.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"]
