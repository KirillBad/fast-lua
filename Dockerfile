FROM ghcr.io/astral-sh/uv:bookworm-slim AS builder

ARG NO_DEV="0"

ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
ENV UV_NO_DEV=${NO_DEV}
ENV UV_PYTHON_INSTALL_DIR=/python
ENV UV_PYTHON_PREFERENCE=only-managed

RUN uv python install 3.14

WORKDIR /app
RUN --mount=type=cache,target=/root/.cache/uv \
  --mount=type=bind,source=uv.lock,target=uv.lock \
  --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
  uv sync --locked --no-install-project

COPY . /app

RUN --mount=type=cache,target=/root/.cache/uv \
  uv sync --locked

RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates && \
  mkdir -p /opt/luals && \
  curl -sSL "https://github.com/LuaLS/lua-language-server/releases/download/3.18.1/lua-language-server-3.18.1-linux-x64.tar.gz" | tar -xz -C /opt/luals && \ 
  curl -sSL -o ./embedding_model/model.onnx "https://huggingface.co/Qdrant/paraphrase-multilingual-MiniLM-L12-v2-onnx-Q/resolve/main/model_optimized.onnx?download=true"

FROM debian:forky-slim

RUN groupadd --system --gid 1000 nonroot \
  && useradd --system --gid 1000 --uid 1000 --create-home nonroot

RUN apt-get update && apt-get install -y --no-install-recommends \
  lua5.5 \
  && rm -rf /var/lib/apt/lists/* \
  && apt-get clean

COPY --from=builder --chown=nonroot:nonroot /opt/luals /opt/luals
RUN ln -s /opt/luals/bin/lua-language-server /usr/local/bin/lua-language-server

COPY --from=builder /python /python

COPY --from=builder --chown=nonroot:nonroot /app /app

ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONUNBUFFERED=1

USER nonroot

WORKDIR /app

CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0"]
