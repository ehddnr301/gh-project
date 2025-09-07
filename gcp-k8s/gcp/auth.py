"""GCP 인증 관리"""
import os
import json
from typing import Optional
from google.auth.transport.requests import Request
from google.oauth2 import service_account
from googleapiclient import discovery
from google.cloud import compute_v1
from config.settings import SERVICE_ACCOUNT_FILE, PROJECT_ID


class GCPAuth:
    """GCP 인증 관리 클래스"""
    
    def __init__(self):
        self.credentials = None
        self.compute_client = None
        self.service_client = None
        self.service_account_file = None
        self._initialize_auth()
    
    def _initialize_auth(self):
        """Service Account로 인증 초기화"""
        try:
            # Service Account 파일 경로 확인
            if not os.path.exists(SERVICE_ACCOUNT_FILE):
                raise FileNotFoundError(f"Service Account 파일을 찾을 수 없습니다: {SERVICE_ACCOUNT_FILE}")
            
            self.service_account_file = os.path.abspath(SERVICE_ACCOUNT_FILE)
            
            # Service Account 자격 증명 로드
            self.credentials = service_account.Credentials.from_service_account_file(
                self.service_account_file,
                scopes=[
                    'https://www.googleapis.com/auth/cloud-platform',
                    'https://www.googleapis.com/auth/compute',
                    'https://www.googleapis.com/auth/service.management'
                ]
            )
            
            # 클라이언트 초기화
            self.compute_client = compute_v1.InstancesClient(credentials=self.credentials)
            self.service_client = discovery.build('servicemanagement', 'v1', credentials=self.credentials)
            
            print(f"✅ Service Account 인증 성공: {self.credentials.service_account_email}")
            
        except Exception as e:
            raise Exception(f"❌ Service Account 인증 실패: {e}")
    
    def get_credentials(self):
        """인증 정보 반환"""
        return self.credentials
    
    def get_compute_client(self):
        """Compute Engine 클라이언트 반환"""
        return self.compute_client
    
    def get_service_client(self):
        """Service Management 클라이언트 반환"""
        return self.service_client
    
    def get_project_id(self):
        """프로젝트 ID 반환"""
        return PROJECT_ID


# 전역 인증 인스턴스
_auth_instance = None

def get_auth_instance() -> GCPAuth:
    """전역 인증 인스턴스 반환"""
    global _auth_instance
    if _auth_instance is None:
        _auth_instance = GCPAuth()
    return _auth_instance