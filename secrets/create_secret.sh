#!/bin/bash

set -e

if [ ! -f ".env" ]; then
  echo ".env file not found"
  exit 1
fi

# 환경 변수 읽어오기
export $(grep -v '^#' .env | xargs)

kubectl create secret generic pseudo-secret \
    --from-literal=MINIO_ROOT_USER=$MINIO_ROOT_USER \
    --from-literal=MINIO_ROOT_PASSWORD=$MINIO_ROOT_PASSWORD \
    --from-literal=POSTGRES_DB=$POSTGRES_DB \
    --from-literal=POSTGRES_USER=$POSTGRES_USER \
    --from-literal=POSTGRES_PASSWORD=$POSTGRES_PASSWORD \
    --from-literal=AIRFLOW__API_AUTH__JWT_SECRET=$AIRFLOW__API_AUTH__JWT_SECRET \
    --from-literal=DELTA_BUCKET=$DELTA_BUCKET \
    --from-literal=DELTA_TABLE_NAME=$DELTA_TABLE_NAME \
    --from-literal=AWS_ENDPOINT_URL=$AWS_ENDPOINT_URL \
    --from-literal=AWS_ACCESS_KEY_ID=$AWS_ACCESS_KEY_ID \
    --from-literal=AWS_SECRET_ACCESS_KEY=$AWS_SECRET_ACCESS_KEY \
    --from-literal=MINIO_SECURE=$MINIO_SECURE \
    --from-literal=TRINO_HOST=$TRINO_HOST \
    --from-literal=TRINO_PORT=$TRINO_PORT \
    --from-literal=TRINO_USER=$TRINO_USER \
    --from-literal=TRINO_PASSWORD=$TRINO_PASSWORD \
    --from-literal=TRINO_CATALOG=$TRINO_CATALOG \
    --from-literal=TRINO_SCHEMA=$TRINO_SCHEMA \
    --from-literal=GITHUB_TOKEN=$GITHUB_TOKEN \
    --from-literal=OPENAI_API_KEY=$OPENAI_API_KEY