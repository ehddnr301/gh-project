FROM apache/airflow:3.0.2

# Install build tools (root)
USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        git \
        libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Back to airflow user
USER airflow

# Install astronomer-cosmos in base environment
RUN pip install --no-cache-dir \
    "astronomer-cosmos==1.10.2" \
    "dbt-trino==1.9.3" \
    "dbt-core==1.10.7"



