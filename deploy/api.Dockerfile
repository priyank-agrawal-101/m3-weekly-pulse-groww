FROM python:3.13-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1 M3_API_HOST=0.0.0.0
COPY pyproject.toml requirements.lock ./
COPY src ./src
RUN pip install --no-cache-dir -c requirements.lock ".[api]"
RUN useradd --uid 10001 --create-home m3
USER m3
CMD ["groww-pulse-api"]
