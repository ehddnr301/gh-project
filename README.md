## 프로젝트 개요

- GitHub 공개 데이터(활동/팔로워)를 수집·적재·모델링하여 대시보드와 리포트를 제공하는 데이터 플랫폼.
- Airflow로 수집/변환 스케줄링, dbt로 모델링, Trino+MinIO로 쿼리, Superset으로 시각화, LLM으로 주간 리포트 자동화.

## 아키텍처

- 수집: GitHub Archive/Followers → DL/RAW
- 저장: MinIO(오브젝트 저장소)
- 쿼리: Trino(Delta Lake 카탈로그)
- 모델링: dbt(dim/dl/dm/dw)
- 오케스트레이션: Airflow(K8s)
- 시각화: Superset
- 운영: GCP VM·MIG·WireGuard 자동화 스크립트

## 주요 디렉터리

- `airflow/`: K8s 매니페스트, Airflow+PostgreSQL 배포
- `dags/`: 수집 스크립트, dbt DAG, LLM 리포트
- `dags/dbt_gh_archive/`: dbt 프로젝트(models, macros, profiles 등)
- `gcp-k8s/`: GCP 리소스/워커 자동화, WireGuard 설정
- `minio/`: MinIO PV/PVC 및 배포 가이드
- `trino/`: Trino 배포 및 인증, Superset 연동 가이드
- `superset/`: Superset 배포 매니페스트
- `secrets/`: K8s 시크릿 생성 스크립트

## 데이터 파이프라인

- 수집: `gh_archive_daily_collect.py`, `gh_follower_daily_collect.py`
- 적재: Delta 포맷으로 MinIO에 저장
- 모델링: dbt로 `stg`→`dl`→`dim/dm/dw` 빌드
- 제공: Trino 카탈로그(`delta`)를 통해 BI/애드혹 쿼리
- 리포트: `llm_weekly_reports.py`로 주간 요약 생성

## 빠른 시작

- MinIO/Trino/Superset 배포: 각 디렉터리 README 참고 후 `kubectl apply -f *.yaml`
- Airflow 배포: `airflow/`의 매니페스트 적용 후 스케줄러/웹서버 확인
- dbt 실행: `cd dags/dbt_gh_archive && ./run_full_refresh.sh` 또는 `dbt run`
- DAG 구동: Airflow에서 수집 DAG 활성화 → dbt DAG 실행
- 쿼리 테스트: Trino에 접속 후 `SHOW CATALOGS; SHOW SCHEMAS FROM delta;`
- 대시보드: Superset에서 Trino 커넥션 설정 후 차트/대시보드 구성

## 요구사항

- Kubernetes 클러스터, `kubectl` 권한
- Python 3.9+, Docker/컨테이너 레지스트리
- GCP 프로젝트(선택) 및 Service Account(JSON)로 자동화 사용 가능

## 참고

- 각 하위 폴더의 README에 배포/운영 상세 가이드가 포함되어 있습니다.


