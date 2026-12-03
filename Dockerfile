FROM python:3.13-slim

WORKDIR /app

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Copy the project, including src/dockerkubnets
COPY . .

# Install dependencies and the application package
RUN uv sync --frozen --no-dev

# Use the virtual environment
ENV PATH="/app/.venv/bin:$PATH"

EXPOSE 8000

CMD ["uv", "run", "--no-sync", "uvicorn", "dockerkubnets.main:app", "--host", "0.0.0.0", "--port", "8000"]