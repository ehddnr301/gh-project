"""GCP Compute 리소스 관리"""
from .utils import log
from .auth import get_auth_instance
from google.cloud import compute_v1
from config.settings import PROJECT_ID, ZONE, REGION, VM_SPEC, TAGS
from config.constants import INSTANCE_TEMPLATE_NAME, MIG_NAME, STARTUP_SCRIPT
import time
import subprocess
import shlex
from typing import List, Optional


def check_template_exists() -> bool:
    """인스턴스 템플릿 존재 여부 확인 (Compute API 사용)"""
    try:
        auth = get_auth_instance()
        client = compute_v1.InstanceTemplatesClient(credentials=auth.get_credentials())
        
        request = compute_v1.GetInstanceTemplateRequest(
            project=PROJECT_ID,
            instance_template=INSTANCE_TEMPLATE_NAME
        )
        
        template = client.get(request=request)
        return True
        
    except Exception:
        return False


def create_instance_template():
    """인스턴스 템플릿 생성 (Compute API 사용)"""
    if check_template_exists():
        log("인스턴스 템플릿이 이미 존재합니다")
        return
    
    log("인스턴스 템플릿 생성 중...")
    
    try:
        auth = get_auth_instance()
        client = compute_v1.InstanceTemplatesClient(credentials=auth.get_credentials())
        
        # 디스크 크기에서 'GB' 제거하고 숫자만 추출
        disk_size = VM_SPEC["disk_size"].replace('GB', '')
        
        # 인스턴스 템플릿 설정
        template_resource = compute_v1.InstanceTemplate(
            name=INSTANCE_TEMPLATE_NAME,
            properties=compute_v1.InstanceProperties(
                machine_type=VM_SPEC["machine_type"],
                disks=[
                    compute_v1.AttachedDisk(
                        boot=True,
                        auto_delete=True,
                        initialize_params=compute_v1.AttachedDiskInitializeParams(
                            source_image=f"projects/{VM_SPEC['image_project']}/global/images/family/{VM_SPEC['image_family']}",
                            disk_size_gb=int(disk_size),
                            disk_type="pd-standard"
                        )
                    )
                ],
                network_interfaces=[
                    compute_v1.NetworkInterface(
                        network=f"projects/{PROJECT_ID}/global/networks/default",
                        access_configs=[
                            compute_v1.AccessConfig(
                                name="External NAT",
                                type_="ONE_TO_ONE_NAT"
                            )
                        ]
                    )
                ],
                tags=compute_v1.Tags(items=[TAGS["wireguard"]]),
                can_ip_forward=True,
                metadata=compute_v1.Metadata(
                    items=[
                        compute_v1.Items(
                            key="startup-script",
                            value=STARTUP_SCRIPT
                        )
                    ]
                )
            )
        )
        
        request = compute_v1.InsertInstanceTemplateRequest(
            project=PROJECT_ID,
            instance_template_resource=template_resource
        )
        
        operation = client.insert(request=request)
        log(f"인스턴스 템플릿 생성 요청 완료: {operation.name}")
        
        log("✅ 인스턴스 템플릿 생성 완료")
        
    except Exception as e:
        log(f"인스턴스 템플릿 생성 실패: {e}", level='ERROR')
        raise


def check_mig_exists() -> bool:
    """MIG 존재 여부 확인 (Compute API 사용)"""
    try:
        auth = get_auth_instance()
        client = compute_v1.InstanceGroupManagersClient(credentials=auth.get_credentials())
        
        request = compute_v1.GetInstanceGroupManagerRequest(
            project=PROJECT_ID,
            zone=ZONE,
            instance_group_manager=MIG_NAME
        )
        
        igm = client.get(request=request)
        return True
        
    except Exception:
        return False


def create_mig(size: int = 1):
    """Managed Instance Group 생성 (Compute API 사용)"""
    if check_mig_exists():
        log("MIG가 이미 존재합니다")
        return
    
    log("Managed Instance Group 생성 중...")
    
    try:
        auth = get_auth_instance()
        client = compute_v1.InstanceGroupManagersClient(credentials=auth.get_credentials())
        
        # MIG 리소스 설정
        igm_resource = compute_v1.InstanceGroupManager(
            name=MIG_NAME,
            instance_template=f"projects/{PROJECT_ID}/global/instanceTemplates/{INSTANCE_TEMPLATE_NAME}",
            target_size=size,
            base_instance_name=MIG_NAME.replace('-', '')[:58]  # 58자 제한
        )
        
        request = compute_v1.InsertInstanceGroupManagerRequest(
            project=PROJECT_ID,
            zone=ZONE,
            instance_group_manager_resource=igm_resource
        )
        
        operation = client.insert(request=request)
        log(f"MIG 생성 요청 완료: {operation.name}")
        
        # MIG 인스턴스들이 RUNNING 상태가 될 때까지 대기
        wait_for_mig_instances_ready(size)
        
        log("✅ MIG 생성 완료")
        
    except Exception as e:
        log(f"MIG 생성 실패: {e}", level='ERROR')
        raise


def wait_for_mig_instances_ready(expected_count: int, timeout_sec: int = 600, poll_interval_sec: int = 15):
    """MIG 인스턴스들이 RUNNING 상태가 될 때까지 대기"""
    log(f"MIG 인스턴스들이 RUNNING 상태가 될 때까지 대기 중... (예상 {expected_count}개)")
    deadline = time.time() + timeout_sec
    
    while time.time() < deadline:
        try:
            instances = get_mig_instances()
            running_count = 0
            total_count = len(instances)
            
            for instance in instances:
                status = instance.get('instanceStatus', 'UNKNOWN')
                if status == 'RUNNING':
                    running_count += 1
            
            log(f"인스턴스 상태: {running_count}/{total_count} RUNNING")
            
            if running_count >= expected_count and total_count >= expected_count:
                log("✅ 모든 MIG 인스턴스가 RUNNING 상태입니다")
                return
                
        except Exception as e:
            log(f"MIG 인스턴스 상태 확인 실패: {e}")
        
        remaining = int(deadline - time.time())
        log(f"인스턴스 시작 대기 중... (남은 시간: {remaining}초)")
        time.sleep(poll_interval_sec)
    
    raise RuntimeError(f"MIG 인스턴스 시작 시간 초과 (예상: {expected_count}개)")


def get_mig_instances():
    """MIG 인스턴스 목록 조회 (gcloud 명령 사용, 원본과 동일한 방식)"""
    try:
        from wireguard.setup import run_gcloud_with_service_account
        import json
        
        result = run_gcloud_with_service_account([
            'gcloud', 'compute', 'instance-groups', 'managed', 
            'list-instances', MIG_NAME,
            f'--zone={ZONE}', f'--project={PROJECT_ID}',
            '--format=json'
        ])
        
        if result.stdout:
            return json.loads(result.stdout)
        else:
            return []
        
    except Exception as e:
        log(f"MIG 인스턴스 목록 조회 실패: {e}", level='ERROR')
        return []


def resize_mig(target_size: int):
    """Managed Instance Group 크기 조정 (Compute API 사용)"""
    log(f"Managed Instance Group 크기 조정 중... (target={target_size})")
    
    try:
        auth = get_auth_instance()
        client = compute_v1.InstanceGroupManagersClient(credentials=auth.get_credentials())
        
        request = compute_v1.ResizeInstanceGroupManagerRequest(
            project=PROJECT_ID,
            zone=ZONE,
            instance_group_manager=MIG_NAME,
            size=target_size
        )
        
        operation = client.resize(request=request)
        log(f"MIG 크기 조정 요청 완료: {operation.name}")
        
        log("✅ MIG 크기 조정 완료")
        
    except Exception as e:
        log(f"MIG 크기 조정 실패: {e}", level='ERROR')
        raise


def _extract_instance_name(instance_ref: str) -> str:
    """인스턴스 URL 또는 이름에서 이름만 추출"""
    if '/' in instance_ref:
        return instance_ref.rstrip('/').split('/')[-1]
    return instance_ref


def list_mig_instance_names() -> List[str]:
    """MIG 인스턴스 이름 목록 반환"""
    instances = get_mig_instances()
    names: List[str] = []
    for item in instances or []:
        name = _extract_instance_name(item.get('instance', ''))
        if name:
            names.append(name)
    return names


def run_k8s_join(join_command: str, target_names: Optional[List[str]] = None):
    """지정 대상(없으면 전체)에서 kubeadm join 명령 실행"""
    if target_names is None:
        log("MIG 인스턴스 조회 중...")
        target_names = list_mig_instance_names()

    if not target_names:
        log("조인할 인스턴스가 없습니다", level='ERROR')
        return

    # Service Account 인증을 위한 환경변수 설정
    import os
    import subprocess
    from config.settings import SERVICE_ACCOUNT_FILE
    
    env = os.environ.copy()
    env.update({
        'GOOGLE_APPLICATION_CREDENTIALS': os.path.abspath(SERVICE_ACCOUNT_FILE),
        'GCLOUD_PROJECT': PROJECT_ID,
        'CLOUDSDK_CORE_PROJECT': PROJECT_ID
    })

    remote_cmd = f"sudo bash -lc {shlex.quote(join_command)}"

    for name in target_names:
        log(f"인스턴스 '{name}'에 조인 명령 실행...")
        # SSH 준비될 때까지 간단 재시도
        last_err: Optional[Exception] = None
        for attempt in range(1, 6):
            try:
                cmd = [
                    'gcloud', 'compute', 'ssh', name,
                    f'--zone={ZONE}', f'--project={PROJECT_ID}',
                    '--command', remote_cmd,
                    '-q'
                ]
                
                result = subprocess.run(cmd, capture_output=True, text=True, env=env)
                
                if result.returncode != 0:
                    raise Exception(f"gcloud ssh 실행 실패: {result.stderr}")
                
                last_err = None
                break
            except Exception as e:
                last_err = e
                log(f"SSH/조인 실패, 재시도 {attempt}/5: {e}", level='ERROR')
                time.sleep(10)
        if last_err:
            raise last_err
        log(f"✅ '{name}' 조인 명령 실행 완료")


def generate_k8s_join_command() -> str:
    """로컬에서 kubeadm 토큰 생성 후 join 명령문 반환"""
    # 비대화형 sudo를 위해 -n 사용. 실패 시 명확한 에러 메시지 제공
    cmd = ['sudo', '-n', 'kubeadm', 'token', 'create', '--print-join-command']
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        join_cmd = result.stdout.strip()
        if not join_cmd:
            raise RuntimeError('빈 join 명령이 반환되었습니다')
        return join_cmd
    except subprocess.CalledProcessError as e:
        stderr = e.stderr.strip()
        raise RuntimeError(
            f"join 명령 생성 실패. sudo 비밀번호 무비번 설정 또는 root 권한으로 실행 필요. 상세: {stderr}"
        )


def label_nodes_worker(target_names: Optional[List[str]] = None):
    """노드에 worker 역할 라벨 적용 (node-role.kubernetes.io/worker=)"""
    if target_names is None:
        log("MIG 인스턴스 조회 중...")
        target_names = list_mig_instance_names()

    if not target_names:
        log("라벨링할 노드가 없습니다", level='ERROR')
        return

    for name in target_names:
        log(f"노드 '{name}'에 worker 라벨 적용...")
        try:
            result = subprocess.run(
                ['kubectl', 'label', 'node', name, 'node-role.kubernetes.io/worker=', '--overwrite'],
                capture_output=True,
                text=True,
                check=True,
            )
            _ = result.stdout.strip()
            log(f"✅ '{name}' worker 라벨 적용 완료")
        except subprocess.CalledProcessError as e:
            stderr = (e.stderr or '').strip()
            log(f"노드 '{name}' 라벨 적용 실패: {stderr}", level='ERROR')