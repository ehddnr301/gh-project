"""WireGuard 설정 관리 (런타임 구성: wg set)"""
import subprocess
import time
import os
from pathlib import Path
from gcp.utils import log
from gcp.compute import get_mig_instances
from gcp.auth import get_auth_instance
from google.cloud import compute_v1
from config.settings import PROJECT_ID, ZONE, WIREGUARD, SERVICE_ACCOUNT_FILE
from .key_manager import get_or_create_local_keys, get_vm_keys_with_retry


def run_gcloud_with_service_account(cmd):
    """Service Account 인증을 사용하여 gcloud 명령 실행"""
    env = os.environ.copy()
    env.update({
        'GOOGLE_APPLICATION_CREDENTIALS': os.path.abspath(SERVICE_ACCOUNT_FILE),
        'GCLOUD_PROJECT': PROJECT_ID,
        'CLOUDSDK_CORE_PROJECT': PROJECT_ID
    })
    
    # Service Account 키 파일에서 이메일 추출
    sa_email = None
    try:
        import json
        with open(SERVICE_ACCOUNT_FILE, 'r') as f:
            sa_data = json.load(f)
            sa_email = sa_data.get('client_email')
    except Exception as e:
        log(f"Service Account 이메일 추출 실패: {e}", level='ERROR')
        raise
    
    # Service Account 활성화 상태 확인 및 필요시 활성화
    if sa_email:
        try:
            # 현재 활성화된 계정 확인
            check_result = subprocess.run(
                ['gcloud', 'auth', 'list', '--filter=status:ACTIVE', '--format=value(account)'],
                capture_output=True, text=True, env=env
            )
            
            if sa_email not in check_result.stdout:
                log(f"Service Account {sa_email} 활성화 중...")
                # Service Account 활성화
                activate_result = subprocess.run([
                    'gcloud', 'auth', 'activate-service-account', sa_email,
                    '--key-file=' + os.path.abspath(SERVICE_ACCOUNT_FILE)
                ], capture_output=True, text=True, env=env)
                
                if activate_result.returncode != 0:
                    log(f"Service Account 활성화 실패: {activate_result.stderr}", level='ERROR')
                    raise Exception(f"Service Account 활성화 실패: {activate_result.stderr}")
                
                log(f"Service Account {sa_email} 활성화 완료")
        except Exception as e:
            log(f"Service Account 활성화 확인/처리 실패: {e}", level='WARNING')
    
    # gcloud 명령에 Service Account 인증 플래그 추가
    if 'gcloud' in cmd and 'compute' in cmd and sa_email:
        cmd = cmd[:1] + ['--account', sa_email] + cmd[1:]
    
    result = subprocess.run(cmd, capture_output=True, text=True, env=env)
    
    if result.returncode != 0:
        raise Exception(f"gcloud 실행 실패: {result.stderr}")
    
    return result


def get_public_ip() -> str:
    """PC 공인 IP 조회"""
    try:
        return subprocess.run(['curl', '-s', 'ifconfig.me'], 
                            capture_output=True, text=True).stdout.strip()
    except:
        return "UNKNOWN"


def get_vm_external_ip(vm_name: str) -> str:
    """VM의 외부 IP 주소 조회 (Compute API 사용)"""
    try:
        auth = get_auth_instance()
        client = compute_v1.InstancesClient(credentials=auth.get_credentials())
        
        request = compute_v1.GetInstanceRequest(
            project=PROJECT_ID,
            zone=ZONE,
            instance=vm_name
        )
        
        instance = client.get(request=request)
        
        # 첫 번째 네트워크 인터페이스의 첫 번째 액세스 구성에서 외부 IP 가져오기
        if (instance.network_interfaces and 
            instance.network_interfaces[0].access_configs and 
            instance.network_interfaces[0].access_configs[0].nat_i_p):
            return instance.network_interfaces[0].access_configs[0].nat_i_p
        else:
            raise Exception("외부 IP를 찾을 수 없습니다")
            
    except Exception as e:
        log(f"VM {vm_name}의 외부 IP 조회 실패: {e}", level='ERROR')
        raise


def configure_vm_runtime(vm_name: str, vm_wg_ip: str, local_public_key: str,
                         local_external_ip: str):
    """VM에서 파일 없이 런타임으로 WireGuard 구성 (wg set)"""
    # VM에는 /etc/wireguard/private.key 가 존재한다고 가정 (키 배포됨)
    vm_cmd = f"""
sudo bash -lc '
set -e
if ! wg show wg0 >/dev/null 2>&1; then
  ip link add wg0 type wireguard || true
  ip address add {vm_wg_ip}/24 dev wg0 || true
fi
wg set wg0 \
  private-key /etc/wireguard/private.key \
  listen-port {WIREGUARD['port']}
wg set wg0 peer {local_public_key} \
  endpoint {local_external_ip}:{WIREGUARD['port']} \
  allowed-ips {WIREGUARD['local_ip'].split('/')[0]}/32 \
  persistent-keepalive {WIREGUARD['keepalive']}
ip link set up dev wg0

# kubelet이 WireGuard IP를 INTERNAL-IP로 사용하도록 설정 (Ubuntu/Debian 전용)
mkdir -p /etc/default
if [ -f /etc/default/kubelet ]; then
  sed -i '/^KUBELET_EXTRA_ARGS/d' /etc/default/kubelet || true
fi
echo "KUBELET_EXTRA_ARGS=\"--node-ip={vm_wg_ip} --address=0.0.0.0\"" >> /etc/default/kubelet

systemctl daemon-reload || true
systemctl enable kubelet || true
systemctl restart kubelet || true
'
"""

    # 재시도 로직: wg 명령이 일시적으로 준비되지 않은 경우를 대비
    last_error = None
    for attempt in range(1, 4):
        try:
            run_gcloud_with_service_account([
                'gcloud', 'compute', 'ssh', vm_name,
                f'--zone={ZONE}', f'--project={PROJECT_ID}',
                f"--command={vm_cmd}", '--quiet'
            ])
            return
        except Exception as e:
            last_error = e
            log(f"{vm_name} 구성 시도 {attempt}/3 실패: {e}. 잠시 후 재시도")
            time.sleep(30 * attempt)
    raise last_error





def wait_for_vm_ready(vm_name: str, timeout_sec: int = 300, poll_interval_sec: int = 5):
    """VM 내 WireGuard 설치 및 키 생성 완료까지 대기

    - 조건: `wg` 존재, `/etc/wireguard/public.key` 와 `/etc/wireguard/private.key` 가 비어있지 않음
    - 최대 timeout_sec 동안 poll_interval_sec 간격으로 확인
    """
    log(f"{vm_name} 준비 상태 확인 중 (최대 {timeout_sec}s 대기)...")
    deadline = time.time() + timeout_sec
    last_error = None

    check_cmd = (
        "sudo bash -lc '"
        "if wg help >/dev/null 2>&1 && [ -s /etc/wireguard/public.key ] && [ -s /etc/wireguard/private.key ]; then echo READY; else echo NOTREADY; fi'"
    )

    while time.time() < deadline:
        try:
            result = run_gcloud_with_service_account([
                'gcloud', 'compute', 'ssh', vm_name,
                f'--zone={ZONE}', f'--project={PROJECT_ID}',
                f"--command={check_cmd}", '--quiet'
            ])
            output = result.stdout if hasattr(result, 'stdout') else ''
            if 'READY' in output:
                log(f"VM {vm_name} 준비 완료")
                return
        except Exception as e:
            last_error = str(e)

        time.sleep(poll_interval_sec)

    err_msg = f"VM {vm_name} 준비 시간 초과"
    if last_error:
        err_msg += f": {last_error}"
    raise RuntimeError(err_msg)




def ensure_local_interface():
    """로컬에 wg0 인터페이스를 런타임으로 구성 (idempotent)"""
    private_key_path = str(Path.home() / '.config' / 'wireguard' / 'private_key')
    # 인터페이스 존재 여부: ip link 기준으로 확인 (존재하면 0)
    wg0_exists = subprocess.run(['ip', 'link', 'show', 'wg0'], capture_output=True).returncode == 0
    if not wg0_exists:
        subprocess.run(['sudo', 'ip', 'link', 'add', 'wg0', 'type', 'wireguard'], check=True)
    # 주소는 replace로 중복 없이 설정
    subprocess.run(['sudo', 'ip', 'address', 'replace', WIREGUARD['local_ip'], 'dev', 'wg0'], check=True)
    # 키/포트 설정 (여러 번 호출해도 안전)
    subprocess.run([
        'sudo', 'wg', 'set', 'wg0',
        'private-key', private_key_path,
        'listen-port', str(WIREGUARD['port'])
    ], check=False)
    subprocess.run(['sudo', 'ip', 'link', 'set', 'up', 'dev', 'wg0'], check=True)


def add_local_peer(vm_public_key: str, vm_external_ip: str, vm_wg_ip: str):
    """로컬 wg0에 VM 피어 추가/갱신"""
    subprocess.run([
        'sudo', 'wg', 'set', 'wg0', 'peer', vm_public_key,
        'endpoint', f"{vm_external_ip}:{WIREGUARD['port']}",
        'allowed-ips', f"{vm_wg_ip}/32",
        'persistent-keepalive', str(WIREGUARD['keepalive'])
    ], check=True)


def setup_wireguard():
    """WireGuard 설정 - 원본 gcp-wireguard-setup과 동일한 방식"""
    log("WireGuard 설정 시작")
    
    # 로컬 키 준비
    _, local_public_key = get_or_create_local_keys()
    local_external_ip = get_public_ip()
    
    log(f"로컬 공인 IP: {local_external_ip}")
    # 로컬 인터페이스 준비 (wg0 한 개에 여러 VM을 peer로 추가)
    try:
        ensure_local_interface()
    except Exception as e:
        log(f"❌ 로컬 인터페이스 준비 실패: {e}", level='ERROR')
        raise
    
    # VM 인스턴스 목록
    instances = get_mig_instances()
    
    for i, instance in enumerate(instances):
        vm_name = instance['instance'].split('/')[-1]
        vm_wg_ip = f"{WIREGUARD['vm_ip_base'].rsplit('.', 1)[0]}.{10 + i}"
        
        log(f"VM {vm_name} 설정 중... (IP: {vm_wg_ip})")
        
        try:
            # VM 준비 상태 대기 (wg/키 파일 생성 완료까지)
            wait_for_vm_ready(vm_name)
            # VM 키 조회 (재시도 포함)
            _, vm_public_key = get_vm_keys_with_retry(vm_name, ZONE, PROJECT_ID)
            
            # VM 외부 IP 조회 (Service Account 인증 사용)
            vm_external_ip = get_vm_external_ip(vm_name)
            
            # VM을 런타임으로 구성
            configure_vm_runtime(vm_name, vm_wg_ip, local_public_key, local_external_ip)

            # 로컬에 VM을 peer로 추가
            add_local_peer(vm_public_key, vm_external_ip, vm_wg_ip)
                
        except Exception as e:
            log(f"❌ {vm_name} 설정 실패: {e}")
    
    log("✅ WireGuard 설정 완료")