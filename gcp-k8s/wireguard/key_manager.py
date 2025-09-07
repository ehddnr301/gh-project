"""WireGuard 키 관리"""
import subprocess
import os
from pathlib import Path
from typing import Tuple


KEY_DIR = Path.home() / '.config/wireguard'


def ensure_key_dir():
    """키 디렉토리 생성"""
    KEY_DIR.mkdir(parents=True, exist_ok=True)


def generate_keypair() -> Tuple[str, str]:
    """키페어 생성"""
    private_key = subprocess.run(
        ['wg', 'genkey'], 
        capture_output=True, text=True
    ).stdout.strip()
    
    public_key = subprocess.run(
        ['wg', 'pubkey'], 
        input=private_key,
        capture_output=True, text=True
    ).stdout.strip()
    
    return private_key, public_key


def get_or_create_local_keys() -> Tuple[str, str]:
    """로컬 키 가져오기 또는 생성"""
    ensure_key_dir()
    
    private_path = KEY_DIR / 'private_key'
    public_path = KEY_DIR / 'public_key'
    
    if private_path.exists() and public_path.exists():
        private_key = private_path.read_text().strip()
        public_key = public_path.read_text().strip()
    else:
        private_key, public_key = generate_keypair()
        
        private_path.write_text(private_key)
        private_path.chmod(0o600)
        
        public_path.write_text(public_key)
        public_path.chmod(0o644)
    
    return private_key, public_key


def get_vm_keys(vm_name: str, zone: str, project: str) -> Tuple[str, str]:
    """VM 키 조회"""
    # 공개키 조회
    public_key = subprocess.run([
        'gcloud', 'compute', 'ssh', vm_name,
        f'--zone={zone}', f'--project={project}',
        '--command=sudo cat /etc/wireguard/public.key',
        '--quiet'
    ], capture_output=True, text=True).stdout.strip()
    
    # 개인키 조회
    private_key = subprocess.run([
        'gcloud', 'compute', 'ssh', vm_name,
        f'--zone={zone}', f'--project={project}',
        '--command=sudo cat /etc/wireguard/private.key',
        '--quiet'
    ], capture_output=True, text=True).stdout.strip()
    
    return private_key, public_key


def get_vm_keys_with_retry(vm_name: str, zone: str, project: str,
                           timeout_sec: int = 60, poll_interval_sec: int = 5) -> Tuple[str, str]:
    """VM 키 조회(재시도): 키 파일이 생성/기록되기 전에 빈 값이 반환되는 상황 방지"""
    import time

    deadline = time.time() + timeout_sec
    last_public = ""
    last_private = ""
    while time.time() < deadline:
        private_key, public_key = get_vm_keys(vm_name, zone, project)
        last_private, last_public = private_key.strip(), public_key.strip()
        if last_private and last_public:
            return last_private, last_public
        time.sleep(poll_interval_sec)
    raise RuntimeError(f"VM {vm_name} 키 조회 시간 초과 (public='{last_public[:8]}...', private set={bool(last_private)})")