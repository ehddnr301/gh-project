"""설정 파일"""
import os

# GCP 설정
PROJECT_ID = os.getenv('PROJECT_ID', 'fine-scene-469301-k6')
ZONE = os.getenv('ZONE', 'asia-northeast3-a')
REGION = ZONE.rsplit('-', 1)[0]

# Service Account 설정
SERVICE_ACCOUNT_FILE = os.getenv('GOOGLE_APPLICATION_CREDENTIALS', 
                                'fine-scene-469301-k6-cd9fae61ce70.json')

# VM 스펙
VM_SPEC = {
    'disk_size': '50GB',
    'machine_type': 'e2-standard-2',  # 2vCPU, 8GB RAM
    'image_family': 'ubuntu-2204-lts',
    'image_project': 'ubuntu-os-cloud'
}

# WireGuard 설정
WIREGUARD = {
    'port': 51820,
    'local_ip': '10.0.0.1/24',
    'vm_ip_base': '10.0.0.10',  # VM들은 .10부터 시작
    'keepalive': 25
}

# 필요한 API들
REQUIRED_APIS = [
    'compute.googleapis.com',
    'servicemanagement.googleapis.com',
    'servicecontrol.googleapis.com',
    'cloudresourcemanager.googleapis.com',
    'serviceusage.googleapis.com'
]

# 태그
TAGS = {
    'wireguard': 'wireguard-server',
    'http': 'http-server',
    'https': 'https-server'
}