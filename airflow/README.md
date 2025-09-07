### Airflow 배포 매니페스트

- 목적: Kubernetes에서 Apache Airflow(+PostgreSQL) 배포용 리소스 모음.
- 파일:
  - airflow.yaml(메인), airflow-pod-template.yaml(Pod 템플릿), airflow-db-migrate-job.yaml(DB 마이그레이션)
  - airflow-service-account.yaml(RBAC), airflow-storage.yaml(PVC)
  - postgresql.yaml/postgresql-storage.yaml(PostgreSQL, PVC), Dockerfile(커스텀 이미지)

- 기본 가정: 네임스페이스 `airflow`, 내부 PostgreSQL 사용.
- 권장: 스토리지클래스/이미지 태그/리소스/비밀값(Secrets)을 환경에 맞게 수정.
- 운영 환경에서는 외부 DB와 비밀관리(KMS/SealedSecret 등) 사용을 권장.


