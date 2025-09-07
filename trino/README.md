# Trino Setup Guide

## Overview
Trino를 Kubernetes에 배포하고 인증 설정 및 Superset 연동을 구성하는 가이드입니다.

## 배포

### 1. Trino 배포
```bash
kubectl apply -f trino.yaml
```

### 2. 서비스 확인
```bash
kubectl get pods -l app=trino
kubectl get svc trino
```

Trino는 NodePort 30819로 외부 접근 가능합니다.

## 인증 설정

### 기본 사용자 정보
- **Username**: `admin`
- **Password**: `admin123`

### 설정 파일 구성
`trino.yaml`의 ConfigMap에 다음 설정이 포함되어 있습니다:

```properties
# config.properties
http-server.authentication.type=PASSWORD
http-server.authentication.allow-insecure-over-http=true
internal-communication.shared-secret=mysecret123

# password-authenticator.properties
password-authenticator.name=file
file.password-file=/etc/trino/password.db

# password.db (bcrypt 해시)
admin:$2y$10$DuxqfuVZ8JYmjG8jKJZjde8wJN3/0zVs5/LSVFQl1FzF9f8M4n.AC
```

## Superset 연동

### 1. Database 연결 설정

**SQLAlchemy URI:**
```
trino://admin@trino:8080/delta
```

**Extra 필드:**
```json
{
  "connect_args": {
    "http_scheme": "http",
    "auth": "basic",
    "password": "admin123"
  }
}
```

### 2. 주의사항
- `http_scheme=http` 설정이 필수입니다 (SSL 에러 방지)
- 비밀번호는 Extra 필드의 connect_args에 설정해야 합니다
- URL에 직접 비밀번호를 포함하면 안 됩니다

## Delta Lake 연동

Trino는 MinIO의 Delta Lake 테이블에 접근할 수 있도록 설정되어 있습니다:

- **Catalog**: `delta`
- **MinIO Endpoint**: `http://minio:9000`
- **Credentials**: `minioadmin/minioadmin`

## 문제 해결

### 1. Pod가 시작되지 않는 경우
```bash
kubectl logs -l app=trino
kubectl describe pod -l app=trino
```

### 2. 인증 에러
- `internal-communication.shared-secret` 설정 확인
- `http-server.authentication.allow-insecure-over-http=true` 설정 확인

### 3. Superset 연결 에러
- `http_scheme=http` 설정 확인
- Extra 필드의 connect_args 형식 확인

## 테스트

### 1. CLI 접속
```bash
kubectl port-forward svc/trino 8080:8080
trino --server localhost:8080 --user admin --password --catalog delta
```

### 2. 쿼리 테스트
```sql
SHOW CATALOGS;
SHOW SCHEMAS FROM delta;
```