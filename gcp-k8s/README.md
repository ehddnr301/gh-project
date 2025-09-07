# 프로젝트 소개

- 목적: GCP 상에 WireGuard VPN 및 Kubernetes 워커 노드 자동화를 제공합니다.
- 인증: Service Account JSON으로 인증하며 `gcloud login`이 필요 없습니다.
- 주요 기능: API 활성화, 방화벽/네트워크, 인스턴스 템플릿·MIG 생성, WireGuard, kubeadm 조인/노드 라벨.
- Kubernetes: 로컬에서 `kubeadm token`으로 조인 명령 생성 → MIG 인스턴스에 실행 → `kubectl label`로 worker 라벨 적용.
- 옵션: `--k8s-join` 전체 조인 실행, `--scale N` 스케일 시 신규 노드 자동 조인·라벨.
- 구성: `main.py`(진입점), `gcp/`(GCP 리소스), `wireguard/`(WG 설정), `config/`(환경설정).

# GCP WireGuard 자동 설정 (Service Account 버전)

Service Account를 사용한 GCP WireGuard VPN 자동 설정 도구

## 🔑 인증 방식
이 버전은 `gcloud login` 대신 **Service Account JSON 파일**을 사용하여 GCP 인증을 처리합니다.

## 📁 구조
```
gcp-wireguard-setup/
├── main.py              # 진입점
├── config/              # 설정
├── gcp/                 # GCP 리소스 관리
├── wireguard/           # WireGuard 설정
└── requirements.txt
```

## ⚙️ 사전 설정

### 1. Service Account 설정
1. GCP Console → IAM & Admin → Service Accounts
2. Service Account 생성 또는 기존 것 선택
3. 다음 권한 부여:
   - `Compute Admin`
   - `Service Management Admin`
   - `Project Viewer`
4. Keys → Add Key → Create new key → JSON
5. 다운로드된 JSON 파일을 프로젝트 루트에 배치

### 2. 환경 변수 설정
```bash
export GOOGLE_APPLICATION_CREDENTIALS="fine-scene-469301-k6-cd9fae61ce70.json"
export PROJECT_ID="fine-scene-469301-k6"
export ZONE="asia-northeast3-a"
```

### 3. 의존성 설치
```bash
pip install -r requirements.txt
```

### 4. 인증 테스트
```bash
python setup_auth.py
```

## 🚀 사용법

### 기본 실행
```bash
python main.py
```

### 옵션
```bash
python main.py --dry-run              # 실행 계획 확인
python main.py --step 3               # 3단계부터 시작  
python main.py --size 2               # VM 2개 생성
```

### 실행 단계
1. 프로젝트 확인
2. API 활성화
3. 방화벽 설정  
4. 인스턴스 템플릿 생성
5. MIG 생성
6. WireGuard 설정

## ⚙️ 환경 변수
```bash
export PROJECT_ID=your-project-id
export ZONE=asia-northeast3-a
```

## 📋 요구사항
- Python 3.8+
- gcloud CLI 설치 및 인증
- WireGuard 설치 (`sudo apt install wireguard`)
- sudo 권한 (설정 파일 생성용)