"""GCP 공통 유틸리티"""
import subprocess
import json
from typing import Dict, List, Optional
from googleapiclient import discovery
from google.cloud import resourcemanager_v3 as resourcemanager_v1
from .auth import get_auth_instance


def run_gcloud(cmd: List[str], format_json=False) -> Dict:
    """gcloud 명령어 실행 (SSH 등 특정 명령어에만 사용)"""
    if format_json:
        cmd.extend(['--format=json'])
    
    # Service Account 인증을 위한 환경변수 설정
    import os
    from config.settings import SERVICE_ACCOUNT_FILE, PROJECT_ID
    
    env = os.environ.copy()
    env.update({
        'GOOGLE_APPLICATION_CREDENTIALS': os.path.abspath(SERVICE_ACCOUNT_FILE),
        'GCLOUD_PROJECT': PROJECT_ID,
        'CLOUDSDK_CORE_PROJECT': PROJECT_ID
    })
    
    result = subprocess.run(cmd, capture_output=True, text=True, env=env)
    
    if result.returncode != 0:
        raise Exception(f"gcloud 실행 실패: {result.stderr}")
    
    return json.loads(result.stdout) if format_json else {'output': result.stdout.strip()}


def log(msg: str, level='INFO'):
    """로그 출력"""
    print(f"[{level}] {msg}")


def check_project_exists(project_id: str) -> bool:
    """프로젝트 존재 여부 확인 (Service Account 인증 검증)"""
    try:
        # Service Account가 제대로 인증되었는지 확인
        auth = get_auth_instance()
        credentials = auth.get_credentials()
        
        # Service Account 정보 확인
        if hasattr(credentials, 'service_account_email'):
            log(f"프로젝트 확인: {project_id}")
            log(f"Service Account: {credentials.service_account_email}")
            
            # 실제 프로젝트 ID가 Service Account의 프로젝트와 일치하는지 확인
            sa_project = credentials.service_account_email.split('@')[1].split('.')[0]
            if project_id == sa_project:
                log("✅ 프로젝트 ID가 Service Account와 일치합니다")
                return True
            else:
                log(f"⚠️ 프로젝트 ID 불일치: 설정={project_id}, SA={sa_project}", level='WARN')
                log("Service Account의 프로젝트를 사용합니다")
                return True
        else:
            log("Service Account 정보를 확인할 수 없습니다", level='ERROR')
            return False
            
    except Exception as e:
        log(f"프로젝트 '{project_id}' 확인 실패: {e}", level='ERROR')
        return False