FROM ghcr.io/astral-sh/uv:0.14.0-python3.14-trixie-slim AS build
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY src ./src
RUN uv sync --locked --no-dev --no-editable

FROM python:3.14-slim-trixie
RUN useradd --system --no-create-home chargeweave && install -d -o chargeweave /data
COPY --from=build /app/.venv /app/.venv
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1
USER chargeweave
EXPOSE 8400
CMD ["uvicorn", "--factory", "chargeweave.app:create_app", "--host", "0.0.0.0", "--port", "8400", \
     "--timeout-graceful-shutdown", "3"]
