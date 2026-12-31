FROM node:26-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 npm ci
COPY frontend ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY quantverse ./quantverse
RUN pip install --no-cache-dir -e .
COPY sample ./sample
COPY --from=web /web/dist ./frontend/dist
RUN useradd --create-home app && mkdir -p data && chown app data
USER app
EXPOSE 8000
CMD ["python", "-m", "quantverse", "serve", "--host", "0.0.0.0"]
