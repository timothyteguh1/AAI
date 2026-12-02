# Alur harian FX ForecastOps dalam container (proposal bagian 6.1: lingkungan Docker
# dengan antarmuka dan keluaran yang sama bila layanan AWS tertentu tidak tersedia).
#
#   docker build --build-arg KODE_COMMIT=$(git rev-parse HEAD) -t fx-harian .
#   docker run --rm -v "$PWD/data:/app/data" -v "$PWD/artifacts:/app/artifacts" fx-harian
#
# Target `uji` menjalankan seluruh tes di dalam image yang sama: docker build --target uji .

FROM python:3.11.16-slim AS dasar

COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /bin/uv

# libgomp1 dibutuhkan XGBoost di Linux. tzdata untuk zona Asia/Jakarta.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 tzdata \
    && rm -rf /var/lib/apt/lists/*

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=never \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH=/opt/venv/bin:$PATH \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Dependensi dipasang dari uv.lock yang sama dengan laptop dan CI, sebelum kode disalin
# supaya lapisan ini tetap di-cache saat hanya kode yang berubah.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY src ./src


FROM dasar AS uji

RUN uv sync --locked --no-install-project
COPY tests ./tests
COPY dashboard ./dashboard
# Tidak ada git di image; commit diberikan lewat variabel lingkungan seperti di Lambda.
RUN KODE_COMMIT=uji-container python -m pytest -q


FROM dasar AS harian

# Commit kode dicatat di setiap run dan menentukan kapan model dilatih ulang.
ARG KODE_COMMIT=tidak-diketahui
ENV KODE_COMMIT=$KODE_COMMIT

RUN useradd --create-home --uid 1000 pipeline \
    && mkdir -p data artifacts \
    && chown pipeline:pipeline data artifacts
USER pipeline

ENTRYPOINT ["python", "-m", "src.pipeline.harian"]
