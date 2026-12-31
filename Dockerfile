FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY quantverse ./quantverse
RUN pip install --no-cache-dir -e .
COPY sample ./sample
RUN useradd --create-home app && mkdir -p data && chown app data
USER app
EXPOSE 8000
CMD ["python", "-m", "quantverse", "serve", "--host", "0.0.0.0"]
